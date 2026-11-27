"""The online page story must survive the public planning boundaries."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from sku_board import backend, jp25_creative
from sku_board.tests import test_jp25_creative_integration as fixtures


BOARD = {
    "pageType": "painSolution",
    "conversionGoal": "让买家认出穿衣时的体型困扰与解决方法",
    "customerQuestion": "普通衣服为什么让身形比例不利落？",
    "visibleProof": "上方普通衣服照镜子发愁，下方本品高腰线与垂感对比",
    "emotion": "担忧转为从容；同一人物与自然体型",
    "readingOrder": "痛点标题 → 普通穿着 → 本品效果 → 结构解释",
}


class StoryboardTests(unittest.TestCase):
    def test_page_story_reaches_authoring_and_saved_panel_plan_without_changing_facts(self):
        Fixture = fixtures.Jp25CreativeIntegrationTests
        pages = Fixture.pages()
        pages[11]["role"] = "痛点1"
        plan = Fixture.photography_plan()
        plan["pages"][11]["storyboard"] = deepcopy(BOARD)
        original = deepcopy(pages)
        messages = jp25_creative.build_photography_plan_messages(pages, {})
        context = json.loads(messages[1]["content"].split("\n", 1)[1])
        self.assertEqual(context["pages"][11]["pagePurpose"]["pageType"], "painSolution")
        self.assertIn("storyboard", context["responseShape"]["pages"][0])
        applied = jp25_creative.apply_photography_plan(pages, plan)
        saved = backend.normalize_ai_image_suite_plan(json.loads(json.dumps(applied)), 25)
        self.assertEqual(saved[11]["visualEnhancement"]["storyboard"], BOARD)
        refinement = backend.build_ai_director_page_refinement_messages(saved[11:12],
            {"_jp25PhotographyPlan": plan}, backend.AI_IMAGE_LANDING_SUITE_KEY, "JP", {})
        locked = Fixture.json_section(refinement, "[Locked pages]")
        self.assertEqual(locked[0]["storyboard"], BOARD)
        self.assertEqual(saved[11]["sourcePointVerbatim"], original[11]["sourcePointVerbatim"])
        self.assertEqual(pages, original)

    def test_incomplete_online_storyboard_stops_before_per_page_model_calls(self):
        Fixture = fixtures.Jp25CreativeIntegrationTests
        plan = Fixture.photography_plan()
        for record in plan["pages"]:
            record["storyboard"] = deepcopy(BOARD)
        plan["pages"][11]["storyboard"].pop("visibleProof")
        with patch.object(backend, "invoke_ai_director_chat", return_value=(json.dumps(plan), 1)) as model:
            with self.assertRaisesRegex(ValueError, "visibleProof"):
                backend.refine_ai_director_page_visuals(Fixture.refinement_settings(), Fixture.pages(),
                    Fixture.analysis(with_plan=False), backend.AI_IMAGE_LANDING_SUITE_KEY, "JP", {})
        self.assertEqual(model.call_count, 1)

    def test_online_plan_without_storyboards_cannot_be_reused_as_new_complete_plan(self):
        Fixture = fixtures.Jp25CreativeIntegrationTests
        analysis = Fixture.analysis()
        for page in analysis["_jp25PhotographyPlan"]["pages"]:
            page.pop("storyboard", None)
        with patch.object(backend, "invoke_ai_director_chat", side_effect=AssertionError("No paid calls")):
            with self.assertRaisesRegex(ValueError, "storyboard"):
                backend.refine_ai_director_page_visuals(Fixture.refinement_settings(), Fixture.pages(),
                    analysis, backend.AI_IMAGE_LANDING_SUITE_KEY, "JP", {})

    def test_unusable_storyboard_is_discarded_without_breaking_saved_plan_loading(self):
        for invalid in ([], {}, 42):
            value = {"shotConcept": "Product close-up", "storyboard": {**BOARD, "pageType": invalid}}
            loaded = backend.normalize_ai_director_visual_enhancement(value)
            self.assertEqual(loaded["shotConcept"], "Product close-up")
            self.assertNotIn("storyboard", loaded)

    def test_per_page_expansion_cannot_replace_the_shared_finished_frame_plan(self):
        Fixture = fixtures.Jp25CreativeIntegrationTests
        pages = Fixture.pages()
        plan = Fixture.photography_plan()
        plan["pages"][11]["storyboard"] = deepcopy(BOARD)
        expanded = backend.apply_ai_director_visual_enhancements(pages, {
            "_jp25PhotographyPlan": plan,
            "pageVisualEnhancements": {"12": {"storyboard": {**BOARD, "visibleProof": "错误的新方案"}}},
        })
        self.assertEqual(expanded[11]["visualEnhancement"]["storyboard"], BOARD)


if __name__ == "__main__": unittest.main()
