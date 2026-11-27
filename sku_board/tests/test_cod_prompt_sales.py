from __future__ import annotations

import json
import unittest
from unittest.mock import Mock, patch

from sku_board import cod_prompt_atelier as atelier
from sku_board.cod_prompt_contract import fingerprint, normalize_form
from sku_board.cod_prompt_sales import confirm_plan, confirmed_direction, normalize_plan
from sku_board.tests.test_cod_prompt_atelier import ACTOR, OTHER, form
from sku_board.tests import test_cod_prompt_atelier as fixtures


def proposal():
    def item(zh, local):
        return {"zh": zh, "local": local, "reason": "不同场景证明同一价值", "sourcePointIndexes": [1], "needsConfirmation": False}
    return {"positioning": "日本家庭的省心选择", "facts": [{"text": "整只大虾", "source": "用户卖点1", "status": "provided"}],
            "candidates": {"headlines": [item("大虾满足感", "丸ごと、満足感")],
                           "points": [item("整只体验", "一尾を楽しむ"), item("家庭餐桌", "家族の食卓に")],
                           "trust": [item("包装依据待提供", "包装情報を確認")],
                           "offers": [item("家庭两份组合", "家族用2点セット")],
                           "salesLines": [item("日常餐桌", "毎日の食卓に")],
                           "bundles": [item("餐具搭配建议", "食器との組み合わせ") ]}}


class SalesTests(unittest.TestCase):
    setUp = fixtures.AtelierTests.setUp
    tearDown = fixtures.AtelierTests.tearDown
    save = fixtures.AtelierTests.save
    generate = fixtures.AtelierTests.generate

    def planned(self):
        self.director.hook = lambda stage, context, _settings: proposal() if stage == "outline" and "expectedPageCount" not in context else None
        project = self.save({**form(market="JP", main=2, detail=2), "audience": "家庭用户", "ageRange": "35–55岁", "coreMessage": "原始大虾体验"}, image=True)
        started = atelier.plan_sales(project["id"], {"revision": project["revision"]}, ACTOR)["project"]
        return atelier.get_project(project["id"], ACTOR, started["revision"])["project"]

    def selection(self, project):
        return [{**project["salesPlan"]["candidates"][group][0], "evidence": ""} for group in ("headlines", "points")]

    def test_planning_stops_before_image_prompts_and_saves_facts(self):
        project = self.planned()
        self.assertEqual(project["status"], "sales_ready", project["error"])
        self.assertFalse(project["suitePages"])
        self.assertFalse(project["masterPrompt"])
        self.assertEqual(len(self.director.calls), 1)
        self.assertEqual(len(self.director.contact_sheets), 1)
        self.assertEqual(project["form"]["ageRange"], "35–55岁")
        self.assertTrue(project["salesPlan"]["candidates"]["trust"][0]["needsConfirmation"])
        self.assertTrue(project["salesPlan"]["candidates"]["offers"][0]["needsConfirmation"])
        with self.assertRaisesRegex(ValueError, "先选定"):
            self.generate(project)

    def test_truncated_model_envelope_is_rejected_without_partial_candidate_plan(self):
        self.director.hook = lambda *_args: '{"positioning":"商品定位","facts":[{"text":"商品事实","source":"用户卖点1","status":"provided"}],"candidates":'
        project = self.save()
        started = atelier.plan_sales(project["id"], {"revision": project["revision"]}, ACTOR)["project"]
        final = atelier.get_project(project["id"], ACTOR, started["revision"])["project"]
        self.assertEqual(final["status"], "error")
        self.assertNotIn("candidates", final["salesPlan"])
        self.assertFalse(final["suitePages"])

    def test_only_confirmed_choices_feed_outline_pages_and_execution(self):
        project = self.planned()
        selection = self.selection(project)
        selection[0]["local"] = "家族で楽しむ一尾"
        confirmed = atelier.confirm_sales(project["id"], {"revision": project["revision"], "selection": selection}, ACTOR)["project"]
        self.assertGreater(confirmed["revision"], project["revision"])
        self.assertEqual(confirmed["salesPlan"]["status"], "confirmed")
        final = self.generate(confirmed)
        self.assertEqual(final["status"], "complete", final["error"])
        self.assertEqual(final["suitePages"][0]["headline"], "家族で楽しむ一尾")
        self.assertIn("家族で楽しむ一尾", final["suitePages"][0]["executionPrompt"])
        self.assertIn("Confirmed sales direction", final["sharedExecutionRequirements"])
        for _stage, context in self.director.calls[1:]:
            direction = context["confirmedSalesDirection"]
            self.assertEqual(len(direction["selected"]), 2)
            self.assertNotIn("包装依据待提供", json.dumps(direction, ensure_ascii=False))
        old = atelier.get_project(project["id"], ACTOR, project["revision"])["project"]
        self.assertEqual(old["salesPlan"]["status"], "ready")

    def test_pending_choice_needs_evidence_and_unknown_or_stale_ids_fail(self):
        project = self.planned()
        selected = self.selection(project)
        trust = project["salesPlan"]["candidates"]["trust"][0]
        with self.assertRaisesRegex(ValueError, "依据"):
            confirm_plan(project["salesPlan"], selected + [trust], project["fingerprint"])
        with self.assertRaisesRegex(ValueError, "未知"):
            confirm_plan(project["salesPlan"], selected + [{"id": "injected"}], project["fingerprint"])
        accepted = confirm_plan(project["salesPlan"], selected + [{**trust, "evidence": "包装实拍图2"}], project["fingerprint"])
        self.assertEqual(accepted[-1]["evidence"], "包装实拍图2")
        changed = self.save({**project["form"], "coreMessage": "另一条销售主线"}, project=project)
        self.assertNotIn("salesPlan", changed)
        with self.assertRaisesRegex(ValueError, "版本已更新"):
            atelier.confirm_sales(project["id"], {"revision": project["revision"], "selection": selected}, ACTOR)
        with self.assertRaises(ValueError):
            atelier.confirm_sales(project["id"], {"revision": project["revision"], "selection": selected}, OTHER)

    def test_cancelled_model_response_cannot_overwrite_project(self):
        def cancel(_stage, _context, _settings):
            project = atelier.list_projects(ACTOR)["projects"][0]
            atelier.cancel_generation(project["id"], {"revision": project["revision"]}, ACTOR)
            return proposal()
        self.director.hook = cancel
        project = self.save()
        started = atelier.plan_sales(project["id"], {"revision": project["revision"]}, ACTOR)["project"]
        final = atelier.get_project(project["id"], ACTOR, started["revision"])["project"]
        self.assertEqual(final["status"], "cancelled")
        self.assertNotIn("candidates", final["salesPlan"])

    def test_missing_candidates_and_invalid_source_are_not_filled_with_templates(self):
        normalized = normalize_form(form())
        with self.assertRaises(ValueError):
            normalize_plan({"positioning": "无候选"}, normalized, "fp")
        invalid = proposal()
        invalid["candidates"]["points"][0]["sourcePointIndexes"] = [99]
        with self.assertRaises(ValueError):
            normalize_plan(invalid, normalized, "fp")
        self.assertEqual(confirmed_direction({"status": "ready", "candidates": proposal()}), {})

    def test_brief_changes_invalidate_fingerprint_but_legacy_form_stays_compatible(self):
        base = normalize_form(form())
        self.assertNotIn("ageRange", base)
        changed = normalize_form({**form(), "ageRange": "35–55岁", "evidenceNotes": "商品包装"})
        self.assertNotEqual(fingerprint(base, []), fingerprint(changed, []))
        self.assertEqual(fingerprint(base, []), fingerprint({**base, "ageRange": ""}, []))

    def test_sales_json_call_preserves_budget_for_content_without_changing_other_calls(self):
        from sku_board import backend
        response = Mock(ok=True)
        response.json.return_value = {"choices": [{"message": {"content": '{"ok":true}'}, "finish_reason": "stop"}]}
        session = Mock()
        session.post.return_value = response
        for disable in (True, False):
            settings = {"baseUrl": "https://director.invalid/v1", "apiKey": "fixture-key", "model": "deepseek-v4.1-flash",
                        "timeout": 30, "_disableThinking": disable, "_jsonObject": True}
            with patch("requests.Session", return_value=session):
                backend.invoke_ai_director_chat_once(settings, [{"role": "user", "content": "Return JSON"}])
            body = session.post.call_args.kwargs["json"]
            self.assertEqual("thinking" in body, disable)
            self.assertEqual(body["response_format"], {"type": "json_object"})


if __name__ == "__main__":
    unittest.main()
