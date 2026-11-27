"""The five-step suite spec must reach every page prompt, not just the plan.

These tests pin the places where the implementation used to drift from the
written spec: the visual-detail threshold, the selling-point table being cut
down to two rows, the one-point-per-page ceiling, the Before/After gate, the
source-point coverage floor, and the silent brief failure.
"""
import json
import unittest
from copy import deepcopy

from sku_board import jp25_continuous, jp25_workbench as wb


def brief(**overrides):
    value = {
        "visualAnalysis": "白い琺瑯のケトル。マットな質感とアーチ型の取っ手が朝の台所に馴染む。",
        "visualDetails": ["白い琺瑯のマットな質感", "アーチ型の取っ手の太さ", "細い注ぎ口",
                          "底面の滑り止めリング", "寸胴なシルエット"],
        "sellingPoints": [
            {"source": "握りやすい持ち手", "scene": "朝6時の台所で片手で湯を注ぐ",
             "metaphor": "湯気が注ぎ口から細く立ち上る", "pages": [1], "role": "Prove"},
            {"source": "1.2Lの容量", "scene": "4人家族の朝食卓に並ぶ",
             "metaphor": "水面が注ぎ口の内側で安定する", "pages": [2], "role": "Enrich"},
            {"source": "琺瑯の保温性", "scene": "2杯目を注ぐ20分後",
             "metaphor": "注ぎ口から立ちのぼる湯気が途切れない", "pages": [3], "role": "Prove"},
        ],
        "narrative": "静かな朝の光から始まり、注ぐ動作で確信を作り、最後に選択を締める。",
        "palette": {"primary": "#F5F1E8", "secondary": "#8C8577", "accent": "#B4672F"},
        "typeRules": "明朝体の見出し、補助は太めのゴシック",
    }
    value.update(overrides)
    return value


def page(number, **overrides):
    value = {"page": number, "sourcePointIndex": number, "textPolicy": "requested",
             "headline": f"見出し{number}", "role": "Prove", "carouselPlan": {}}
    value.update(overrides)
    return value


class BriefThresholdTests(unittest.TestCase):
    def test_five_visual_details_are_required_by_the_hard_gate(self):
        self.assertEqual(len(wb.normalize_brief(brief(), [1, 2, 3])["visualDetails"]), 5)
        with self.assertRaisesRegex(ValueError, "5 条"):
            wb.normalize_brief(brief(visualDetails=["a1", "b2", "c3", "d4"]), [1, 2, 3])

    def test_the_report_and_the_gate_agree_on_the_target(self):
        report = wb.brief_report(wb.normalize_brief(brief(), [1, 2, 3]))
        self.assertEqual(report["checks"]["visualDetails"]["label"], "视觉细节 5/5")
        self.assertTrue(report["checks"]["visualDetails"]["pass"])


class SellingPointTableReachesThePromptTests(unittest.TestCase):
    def test_every_point_assigned_to_a_page_reaches_its_prompt_block(self):
        # Two rows on one page is the spec's ceiling, so both must survive.
        value = brief(sellingPoints=[
            {"source": "握りやすい持ち手", "scene": "朝6時の台所で片手で湯を注ぐ",
             "metaphor": "湯気が注ぎ口から細く立ち上る", "pages": [1, 2], "role": "Prove"},
            {"source": "1.2Lの容量", "scene": "4人家族の朝食卓に並ぶ",
             "metaphor": "水面が注ぎ口の内側で安定する", "pages": [2], "role": "Enrich"},
        ])
        block = wb.brief_prompt_block(2, wb.normalize_brief(value, [1, 2, 3]))
        self.assertIn("握りやすい持ち手", block)
        self.assertIn("1.2Lの容量", block)
        self.assertIn("narrative role: Enrich", block)

    def test_the_block_keeps_all_five_visual_details(self):
        block = wb.brief_prompt_block(1, wb.normalize_brief(brief(), [1, 2, 3]))
        for detail in brief()["visualDetails"]:
            self.assertIn(detail, block)

    def test_the_block_still_only_carries_this_page(self):
        block = wb.brief_prompt_block(1, wb.normalize_brief(brief(), [1, 2, 3]))
        self.assertNotIn("4人家族の朝食卓に並ぶ", block)


class OnePointPerPageTests(unittest.TestCase):
    def _pages(self, point):
        return [page(1, carouselPlan={"role": "Hook", "coreSellingPoint": point,
                                      "painPoint": "朝の支度が間に合わない",
                                      "visualEvidence": "袖口の stitch を寄りで見せる",
                                      "supportingInfo": "縫製は3重"})]

    def test_two_points_are_inside_the_spec(self):
        report = wb.carousel_report(self._pages("速乾・軽量"))
        self.assertTrue(report["checks"]["singlePoint"]["pass"])

    def test_three_stacked_points_fail(self):
        report = wb.carousel_report(self._pages("速乾・軽量・静音"))
        self.assertFalse(report["checks"]["singlePoint"]["pass"])
        self.assertEqual(report["multiPointPages"], [1])


class DemonstrationPageTests(unittest.TestCase):
    def test_a_physically_anchored_effect_counts_as_the_demonstration_page(self):
        pages = [page(1, carouselPlan={"role": "Hook", "coreSellingPoint": "注ぎやすさ",
                                       "visualEvidence": "注ぎ口から湯気が立つ",
                                       "supportingInfo": "片手で注げる"}),
                 page(2, carouselPlan={"coreSellingPoint": "保温",
                                       "effectType": "steam plume", "effectTarget": "spout",
                                       "physicalAnchor": "注ぎ口の内側", "effectIntensity": "moderate",
                                       "supportingInfo": "20分後も湯気"})]
        report = wb.carousel_report(pages)
        self.assertTrue(report["checks"]["beforeAfter"]["pass"])
        self.assertTrue(report["demonstrationPage"])

    def test_an_unanchored_effect_is_not_a_demonstration(self):
        pages = [page(1, carouselPlan={"role": "Hook", "coreSellingPoint": "注ぎやすさ",
                                       "visualEvidence": "注ぎ口から湯気が立つ",
                                       "supportingInfo": "片手で注げる"}),
                 page(2, carouselPlan={"coreSellingPoint": "保温", "effectType": "sparkles",
                                       "effectIntensity": "strong", "supportingInfo": "20分後も湯気"})]
        report = wb.carousel_report(pages)
        self.assertFalse(report["checks"]["beforeAfter"]["pass"])
        self.assertFalse(report["demonstrationPage"])


class SourcePointFloorTests(unittest.TestCase):
    def _pages(self, count):
        return [page(n, carouselPlan={"coreSellingPoint": f"point {n}",
                                      "visualEvidence": f"evidence {n}",
                                      "supportingInfo": "layer"}) for n in range(1, count + 1)]

    def test_a_three_point_product_is_not_failed_for_lacking_five(self):
        report = wb.carousel_report(self._pages(3), expected_source_points=3)
        self.assertEqual(report["sourcePointTarget"], 3)
        self.assertTrue(report["checks"]["sellingPoints"]["pass"])

    def test_a_rich_product_still_has_to_cover_five(self):
        report = wb.carousel_report(self._pages(3), expected_source_points=8)
        self.assertEqual(report["sourcePointTarget"], 5)
        self.assertFalse(report["checks"]["sellingPoints"]["pass"])

    def test_without_a_declared_source_count_the_floor_stays_five(self):
        report = wb.carousel_report(self._pages(3))
        self.assertEqual(report["sourcePointTarget"], 5)


class BriefFailureIsReportedTests(unittest.TestCase):
    def test_a_rejected_brief_records_its_reason_instead_of_failing_silently(self):
        by_number = {n: page(n) for n in (1, 2, 3)}
        draft = {"messages": [], "records": {}, "direction": {}}
        replies = [{"visualAnalysis": "白い琺瑯のケトル。",
                    "visualDetails": ["only", "three", "details"]} for _ in range(3)]

        def invoke(messages):
            return replies.pop(0), 1

        jp25_continuous._ensure_creative_brief(draft, by_number, invoke)
        self.assertNotIn("creativeBrief", draft)
        self.assertIn("5 条", draft["creativeBriefIssue"])

    def test_a_good_brief_clears_the_recorded_issue(self):
        by_number = {n: page(n) for n in (1, 2, 3)}
        draft = {"messages": [], "records": {}, "direction": {}, "creativeBriefIssue": "stale"}

        def invoke(messages):
            return brief(), 1

        jp25_continuous._ensure_creative_brief(draft, by_number, invoke)
        self.assertNotIn("creativeBriefIssue", draft)
        self.assertTrue(draft["creativeBriefReport"]["checks"]["visualDetails"]["pass"])


class ContractRepairTests(unittest.TestCase):
    def _record(self, n, *, layers=True, anchor=True):
        plan = {"role": "Hook" if n == 1 else "Prove", "coreSellingPoint": f"point {n}",
                "visualEvidence": f"evidence {n}"}
        if n == 1:
            plan["painPoint"] = "朝の支度が間に合わない"
        if layers:
            plan["supportingInfo"] = "third layer"
        if anchor:
            plan["effectType"] = "steam plume"
            plan["effectTarget"] = "spout"
            plan["physicalAnchor"] = "注ぎ口"
            plan["effectIntensity"] = "subtle"
        return {"page": n, "sourcePointIndex": n, "hasHuman": False, "scene": "Product on a table.",
                "approvedCopy": {"headline": f"見出し{n}", "labels": []},
                "imagePrompt": "Create a Japanese e-commerce image of the kettle.",
                "carouselPlan": plan}

    def test_only_the_failing_pages_are_requested(self):
        by_number = {n: page(n) for n in (1, 2, 3)}
        draft = {"messages": [{"role": "system", "content": "director"}], "direction": {},
                 "records": {"1": self._record(1), "2": self._record(2, layers=False), "3": self._record(3)}}
        asked = []

        def invoke(messages):
            request = json.loads(messages[-1]["content"].split("\n", 1)[1])
            asked.append(request)
            return {"pages": [self._record(n) for n in request["requestedPageNumbers"]]}, 1

        jp25_continuous._repair_contract(draft, by_number, invoke)
        self.assertEqual(asked[0]["requestedPageNumbers"], [2])
        self.assertIn("informationLayers",
                      [row["check"] for row in asked[0]["contractRepair"]])

    def test_a_round_that_changes_nothing_is_not_retried(self):
        by_number = {n: page(n) for n in (1, 2)}
        draft = {"messages": [], "direction": {},
                 "records": {"1": self._record(1, layers=False), "2": self._record(2)}}
        calls = []

        def invoke(messages):
            request = json.loads(messages[-1]["content"].split("\n", 1)[1])
            calls.append(request["requestedPageNumbers"])
            # Returns the same defective page, so the gate cannot improve.
            return {"pages": [self._record(n, layers=False) for n in request["requestedPageNumbers"]]}, 1

        jp25_continuous._repair_contract(draft, by_number, invoke)
        self.assertEqual(len(calls), 1)

    def test_a_satisfied_contract_costs_no_extra_call(self):
        by_number = {n: page(n) for n in (1, 2)}
        draft = {"messages": [], "direction": {},
                 "records": {"1": self._record(1), "2": self._record(2)}}

        def invoke(messages):
            raise AssertionError("a passing contract must not trigger a repair call")

        jp25_continuous._repair_contract(draft, by_number, invoke)

    def test_source_dependent_gates_never_drive_a_rewrite(self):
        by_number = {n: page(n) for n in (1, 2)}
        draft = {"messages": [], "direction": {},
                 "records": {"1": self._record(1), "2": self._record(2)}}

        def invoke(messages):
            raise AssertionError("source-driven gates stay advisory")

        jp25_continuous._repair_contract(draft, by_number, invoke)


class PageCountRepairTests(unittest.TestCase):
    """The panel rejects any page-count mismatch, so the backend repairs it."""

    base = "日本向けのワイドパンツ。10cm幅のゴムウエストで締め付け感がない。"
    brief = "キャッチコピー：10cm幅の極上ウエストストレッチ\n商品特長 幅広10cmのゴム。"

    def _plan(self, count):
        from sku_board import backend
        return backend.build_ai_image_suite_plan(
            self.base, self.brief, "1500x2000", suite_key="jp-landing-page-25", count=count)

    def _repair(self, pages, count):
        from sku_board import backend
        return backend.ensure_ai_image_suite_page_count(
            pages, count, "jp-landing-page-25", self.base, self.brief, "1500x2000", "JP")

    def test_a_complete_plan_is_returned_untouched(self):
        plan = self._plan(30)
        repaired, rebuilt = self._repair(plan, 30)
        self.assertEqual(rebuilt, 0)
        self.assertIs(repaired, plan)

    def test_a_plan_truncated_to_the_old_fixed_count_is_rebuilt(self):
        repaired, rebuilt = self._repair(self._plan(30)[:25], 30)
        self.assertEqual(len(repaired), 30)
        self.assertEqual(rebuilt, 5)
        self.assertEqual([page["page"] for page in repaired], list(range(1, 31)))

    def test_missing_middle_pages_are_filled_without_reordering(self):
        plan = [page for page in self._plan(30) if page["page"] not in (7, 18)]
        repaired, rebuilt = self._repair(plan, 30)
        self.assertEqual(rebuilt, 2)
        self.assertEqual([page["page"] for page in repaired], list(range(1, 31)))

    def test_a_smaller_suite_is_trimmed_to_the_request(self):
        repaired, _rebuilt = self._repair(self._plan(30), 10)
        self.assertEqual([page["page"] for page in repaired], list(range(1, 11)))


class RepairIsOptInTests(unittest.TestCase):
    def test_author_does_not_repair_without_the_analysis_flag(self):
        """Direct callers keep their existing call sequence."""
        from sku_board.tests.test_jp25_continuous_director import brief_payload, pages, record
        calls = []

        def invoke(messages):
            query = json.loads(messages[-1]["content"].split("\n", 1)[1])
            calls.append(query)
            if query.get("creativeBriefOnly"):
                return brief_payload(pages()), 1
            return {"pages": [record(n) for n in query["requestedPageNumbers"]]}, 1

        draft, _ = jp25_continuous.author(pages(), {}, invoke, batch_size=2)
        self.assertEqual(len(calls), 2)
        self.assertNotIn("contractRepairRounds", draft)


if __name__ == "__main__":
    unittest.main()
