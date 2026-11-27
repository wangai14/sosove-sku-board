"""The online planner and final author must share the scene-first direction."""
import json
import unittest
from sku_board import backend, jp25_creative
from sku_board.tests import test_jp25_direct_prompt as fixtures


class SceneFirstTests(unittest.TestCase):
    def test_scene_first_direction_reaches_both_online_boundaries(self):
        page = fixtures.DirectPromptTests().page()
        page['userAdjustments'] = {'scene': 'USER_EXACT_SCENE', 'headline': '毎日、使いやすく'}
        analysis = {'photographyGlobalRequirements': 'USER_EXACT_LAYOUT: equal comparison panels'}
        planner = jp25_creative.build_photography_plan_messages([page], analysis)
        author = backend.build_ai_director_page_refinement_messages(
            [page], analysis, backend.AI_IMAGE_LANDING_SUITE_KEY, 'JP', {})
        for messages in (planner, author):
            text = json.dumps(messages, ensure_ascii=False)
            self.assertIn('[SCENE-FIRST COMPOSITION]', text)
            self.assertIn('continuous photograph', text)
            self.assertIn('thumbnail', text)
            self.assertIn('natural-light', text)
            self.assertIn('lived-in location', text)
            self.assertIn('USER_EXACT_LAYOUT', text)
        self.assertIn('USER_EXACT_SCENE', json.dumps(author))
        context = json.loads(planner[1]['content'].split('\n', 1)[1])
        self.assertNotIn('Percentage-based', context['responseShape']['pages'][0]['layout'])


if __name__ == '__main__':
    unittest.main()
