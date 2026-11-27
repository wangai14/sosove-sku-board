"""Exercise JP25 authoring and final compilation without paid model calls."""
from copy import deepcopy
import unittest

from sku_board import backend, jp25_creative
from sku_board.tests import test_jp25_creative_integration as fixtures


class Jp25StoryPromptTests(unittest.TestCase):
    def test_company_example_reaches_both_authoring_stages_without_entering_product_facts(self):
        pages, analysis = fixtures.Jp25CreativeIntegrationTests.pages(), fixtures.Jp25CreativeIntegrationTests.analysis()
        before = deepcopy((pages, analysis))
        for messages in (
            jp25_creative.build_photography_plan_messages(pages, analysis),
            backend.build_ai_director_page_refinement_messages(
                pages[:3], analysis, backend.AI_IMAGE_LANDING_SUITE_KEY, "JP", {}),
        ):
            text = fixtures.Jp25CreativeIntegrationTests.message_text(messages)
            self.assertIn("COMPANY STYLE LESSON", text)
            self.assertIn("concrete cause-and-effect", text)
            self.assertNotIn("7:45 AM", text)
            self.assertNotIn("7:55 AM", text)
        self.assertEqual((pages, analysis), before)

    def story_page(self):
        page = fixtures.Jp25CreativeIntegrationTests.pages()[6]
        page.update({"hasHuman": True, "photographyPlanSource": "remote",
                     "headline": "朝のコーディネートに時間がかかる",
                     "localizedSellingPointTitle": "朝のコーディネートに時間がかかる",
                     "copyLabels": ["もう迷わない。", "1枚で完結、ジャケットでON/OFF自在"],
                     "promptGlobalConstraints": "Use the supplied model identity and cool grey palette."})
        page["visualEnhancement"] = fixtures.Jp25CreativeIntegrationTests.remote_enhancement(7)
        page["visualEnhancement"]["companyPromptLayers"].update({
            "visualNarrative": "Split composition. Left: the same Japanese woman holds two tops before an open wardrobe at 7:45 AM, visibly indecisive. Right: at 7:55 AM she walks out confidently in the exact reference jumpsuit, blazer over her arm, bag in hand.",
            "layoutAndCopy": 'Left/right equal panels. Headline: "朝のコーディネートに時間がかかる". Bridge: "もう迷わない。". Solution: "1枚で完結、ジャケットでON/OFF自在".',
        })
        return page

    def test_compiler_keeps_same_identity_in_two_panels_without_conflicting_layout_defaults(self):
        page = self.story_page()
        prompt = backend.ai_image_jp_company_remote_authored_execution_prompt(
            page, "[Product] Exact reference V-neck jumpsuit.", 25, is_fashion_product=True)
        for value in ("7:45 AM", "7:55 AM", "もう迷わない。", "1枚で完結、ジャケットでON/OFF自在",
                      "Exact reference V-neck jumpsuit", "EXACT_SOURCE_DESCRIPTION_07"):
            self.assertIn(value, prompt)
        for conflict in ("One real Japanese person maximum", "half-page slogan", "type compact",
                         "One continuous photograph/design", "COMPANY-MINIMAL"):
            self.assertNotIn(conflict, prompt)
        self.assertIn("same identity may appear in each authored panel", prompt)
        self.assertLess(len(prompt), backend.AI_IMAGE_JP_COMPANY_PROMPT_LIMIT)

    def test_text_free_override_does_not_send_obsolete_authored_overlay_to_renderer(self):
        page = self.story_page()
        page["textPolicy"] = "none"
        prompt = backend.ai_image_jp_company_remote_authored_execution_prompt(page, "[Product] jumpsuit", 25)
        self.assertNotIn('Headline: "朝のコーディネートに時間がかかる"', prompt)
        self.assertIn("No visible text", prompt)
        self.assertIn("7:45 AM", prompt)  # The narrative survives the copy override.


if __name__ == "__main__":
    unittest.main()
