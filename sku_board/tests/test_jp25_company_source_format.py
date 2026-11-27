"""The user's company-format Japanese brief must reach source-bound image prompts."""
from pathlib import Path
import unittest
from sku_board import backend
from sku_board.tests import test_jp25_prompt_contract_regressions as fixtures


BRIEF = Path(__file__).with_name('fixtures').joinpath('jp25-company-five-brief.txt').read_text(encoding='utf-8')
TITLES = ['脚長見え＆黄金比シルエット', 'ストレスフリーな履き心地', '二の腕カバー＆華奢見え',
          '透け防止＆インナー不要', '着回し自在・シーン切り替え']


class CompanySourceFormatTests(unittest.TestCase):
    def test_actual_company_brief_keeps_five_complete_source_points_through_final_compiler(self):
        points = backend.extract_ai_image_jp_source_points('', BRIEF)
        self.assertEqual([p['title'] for p in points], TITLES)
        self.assertTrue(all(p['kind'] == 'main' for p in points))
        for p in points:
            for marker in ('ターゲットの悩み', 'キャッチコピー', '商品特長', 'LPビジュアル提案'):
                self.assertIn(marker, p['sourceVerbatim'])
            self.assertNotIn('不出现价格', p['sourceVerbatim'])
        pages = backend.build_ai_image_suite_plan('[Product] 白色V领连体裤', BRIEF)
        self.assertEqual(pages[1]['focusSlot'], 'variants')
        self.assertEqual(pages[1].get('sourcePointIndex'), 0)
        expected = {3:1,4:2,5:3,6:4,7:5,12:1,20:3,24:5}
        for number, source_index in expected.items():
            page = pages[number - 1]
            self.assertEqual(page['sourcePointIndex'], source_index)
            self.assertEqual(page['focusTitle'], TITLES[source_index - 1])
        authored = fixtures.Jp25PromptContractRegressionTests.attach_remote_layers(pages)
        prompts, compiled = backend.build_ai_image_suite_prompts('[Product] 白色V领连体裤', BRIEF,
            backend.AI_IMAGE_SUITE_SIZE, suite_key=backend.AI_IMAGE_LANDING_SUITE_KEY, plan=authored, suite_count=25)
        self.assertIn('3:7', prompts[2])
        self.assertIn('10cm', prompts[3])
        self.assertIn('フレンチスリーブ', prompts[4])
        self.assertIn('透け防止', prompts[5])
        self.assertIn('出産後', prompts[11])
        self.assertIn('二の腕', prompts[19])
        self.assertIn('不出现价格', prompts[0])


if __name__ == '__main__': unittest.main()
