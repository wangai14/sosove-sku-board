import unittest
import json
from unittest.mock import patch
from sku_board import backend, jp25_storyboard, jp25_continuous, jp25_workbench

BRIEF = '主卖点\n1. 撞色双层腰头\n2. 宽松裤管\n3. 前褶结构\n次要卖点\n1. 口袋\n2. 垂感\n'


class Apparel34Tests(unittest.TestCase):
    def plan(self):
        return backend.build_ai_image_jp_product_landing_plan('女士阔腿裤', BRIEF, count=34)

    def test_exact_slots_sections_and_default(self):
        from sku_board import jp34_slots as slots
        pages = self.plan()
        self.assertEqual(len(pages), 34)
        self.assertEqual([p['role'] for p in pages], [s['name'] for s in slots.SLOTS])
        self.assertEqual([p['section'] for p in pages], ['main'] * 20 + ['detail'] * 14)
        self.assertEqual([p['sectionIndex'] for p in pages[20:]], list(range(1, 15)))
        self.assertEqual(backend.normalize_ai_image_suite_count(backend.AI_IMAGE_LANDING_SUITE_KEY), 34)
        self.assertEqual(backend.ai_image_suite_config(backend.AI_IMAGE_LANDING_SUITE_KEY)['count'], 34)

    def test_white_frames_are_product_only_and_text_free(self):
        for p in self.plan()[17:20]:
            self.assertFalse(p['hasHuman'])
            self.assertEqual(p['textPolicy'], 'none')
            self.assertEqual(jp25_storyboard.purpose(p)['pageType'], 'productOnly')
            self.assertEqual(p.get('sourcePointIndex', 0), 0)
            self.assertEqual(p['headline'], '')

    def test_source_lock_is_idempotent_and_keeps_slot_jobs(self):
        pages = self.plan()
        locked = backend.lock_ai_image_jp_source_point_coverage(pages, '女士阔腿裤', BRIEF)
        self.assertEqual([(p['role'], p['section'], p['objective']) for p in locked],
                         [(p['role'], p['section'], p['objective']) for p in pages])
        self.assertEqual({p['sourcePointIndex'] for p in locked if p.get('sourcePointIndex')}, {1, 2, 3, 4, 5})
        for n in (2, 18, 19, 20, 22, 23):
            self.assertEqual(locked[n-1].get('sourcePointIndex', 0), 0, n)

    def test_purpose_and_director_context_follow_slot_not_old_recipe(self):
        pages = self.plan()
        expected = {1:'hero', 3:'painSolution', 7:'comparison', 8:'craft', 11:'lifestyle',
                    16:'craft', 18:'productOnly', 21:'hero', 22:'trust', 23:'colorLineup',
                    25:'benefitProof', 32:'lifestyle'}
        for n, kind in expected.items():
            self.assertEqual(jp25_storyboard.purpose(pages[n-1])['pageType'], kind, n)
        ctx = jp25_continuous._context(pages, {'productSummary':'wide-leg trousers'})
        self.assertEqual(ctx['pages'][17]['textPolicy'], 'none')
        self.assertIn('jp34SlotKind', ctx['pages'][17])
        system = jp25_continuous.messages(ctx)[0]['content']
        self.assertIn('20 carousel', system)
        self.assertNotIn('Every text-bearing page needs a layered copy system', system)

    def test_profile_survives_normalization(self):
        pages = backend.normalize_ai_image_suite_plan(self.plan(), 34)
        self.assertEqual(pages[17]['jp34SlotKind'], 'white')
        self.assertFalse(pages[17]['hasHuman'])
        self.assertEqual(pages[20]['sectionIndex'], 1)

    def test_legacy_twenty_five_keeps_old_route(self):
        p = backend.build_ai_image_jp_product_landing_plan('女士阔腿裤', BRIEF, count=25)
        self.assertEqual(len(p), 25)
        self.assertNotIn('jp34SlotKind', p[0])
        self.assertEqual(p[10]['section'], 'detail')

    def test_white_contract_carries_no_copy_or_price(self):
        p = self.plan()[17]
        c = {'coreSellingPoint':'waist', 'supportingInfo':'販促文', 'promotionAllowed':True,
             'promotionBadge':'10%OFF', 'productNameVisible':True}
        block = jp25_workbench.contract_prompt_block(p, c, text_free=True)
        self.assertIn('text-free', block)
        self.assertNotIn('10%OFF', block)
        self.assertNotIn('product name is printed', block)

    def test_planning_brief_uses_the_new_order_not_legacy_carousel_rules(self):
        brief = jp25_workbench.planning_brief('阔腿裤', {}, page_count=34)
        self.assertIn('20 carousel frames', brief)
        self.assertNotIn('at least two user-provided', brief)
        self.assertNotIn('every text-bearing page needs', brief)

    def test_white_record_rejects_human_declaration(self):
        p = self.plan()[17]
        row = {'page':18, 'sourcePointIndex':0, 'hasHuman':True,
               'imagePrompt':'Create a product photograph on pure white.',
               'approvedCopy':{'headline':'','labels':[]}}
        with self.assertRaisesRegex(ValueError, 'false'):
            jp25_continuous.validate_record(p, row)

    def authored(self):
        pages = self.plan()
        records = {}
        for p in pages:
            n = p['page']
            heading = '' if p['textPolicy'] == 'none' else f'商品のデザイン {n}'
            records[str(n)] = {'page':n, 'sourcePointIndex':p.get('sourcePointIndex',0), 'hasHuman':p['hasHuman'],
                'scene':p['composition'], 'imagePrompt':'Create a Japanese product photograph. ' +
                    (f'Japanese heading "{heading}".' if heading else 'Product alone on pure white. No text or humans.'),
                'approvedCopy':{'headline':heading, 'labels':[]},
                'carouselPlan':{'coreSellingPoint':f'feature-{n}', 'visualEvidence':f'observed feature-{n}',
                                'supportingInfo':'構造の説明'}}
        return jp25_continuous.apply(pages, {'_jp25ContinuousDraft':{'direction':{'productDesign':'Wide-leg trousers.'}, 'records':records}})

    def test_authored_slots_compile_through_actual_backend_and_serialization(self):
        pages = self.authored()
        self.assertTrue(all(p['jp25AuthoringStatus'] == 'ready' for p in pages))
        encoded = json.dumps(pages, ensure_ascii=False)
        normalized = backend.normalize_ai_image_suite_plan(encoded, 34)
        prompts, compiled = backend.build_ai_image_suite_prompts('女士阔腿裤', BRIEF, '1500x2000',
            suite_count=34, plan=normalized)
        self.assertEqual(len(prompts), 34)
        self.assertEqual(compiled[20]['sectionIndex'], 1)
        self.assertIn('text-free', prompts[17])
        self.assertIn('has_human=false', prompts[17])
        self.assertNotIn('Print exactly this Japanese lettering', prompts[17])
        self.assertTrue(backend.ai_image_company_prompt_status(compiled,34,backend.AI_IMAGE_LANDING_SUITE_KEY)['ready'])

    def test_local_api_defaults_to_34_without_model_calls(self):
        with patch.object(backend,'invoke_ai_director_chat',side_effect=AssertionError('Unexpected model call')):
            result = backend.plan_ai_image_suite({'suiteKey':backend.AI_IMAGE_LANDING_SUITE_KEY,
                'prompt':'女士阔腿裤', 'suiteBrief':BRIEF, 'useDirector':False}, {'role':'admin'})
        self.assertEqual(result['suiteCount'],34)
        self.assertEqual(len(result['suitePages']),34)
        self.assertEqual(result['suitePages'][20]['role'],'详情首屏主视觉')

    def test_saved_legacy_size_is_recoverable(self):
        from sku_board import jp34_slots
        self.assertEqual(jp34_slots.saved_count(json.dumps([{'page':n} for n in range(1,26)])),25)
        self.assertIsNone(jp34_slots.saved_count([{'page':1}]*25))

    def test_real_dispatch_sends_the_white_slot_prompt_not_a_legacy_scene(self):
        from sku_board.tests.test_jp25_workbench import image, upload
        pages = self.authored()
        with patch.object(backend,'chatgpt2api_image_tasks_enabled',return_value=True), \
             patch.object(backend,'generate_images_via_chatgpt2api_tasks',return_value={
                 'outputs':[{'index':0,'image':(image(),'image/png')}],
                 'errors':[],'pending':[],'taskIds':[],'timedOut':False}) as transport, \
             patch.object(backend,'save_ai_image_outputs',return_value=([{'id':'fixture','name':'fixture.png'}],['preview'])), \
             patch.object(backend,'ai_image_programmatic_typography_enabled',return_value=False):
            backend.generate_ad_launch_ai_image_edit({'prompt':'女士阔腿裤','suiteBrief':BRIEF,
                'model':'gpt-image-2','size':'1500x2000','quality':'high','count':'1',
                'suiteKey':backend.AI_IMAGE_LANDING_SUITE_KEY,'suiteCount':'34',
                'suitePlan':json.dumps(pages,ensure_ascii=False),'suitePageIndexes':'[18]'},
                {'reference0':upload(image())},{'role':'admin'})
        sent = transport.call_args.kwargs['prompts'][0]
        self.assertIn('APPAREL 34 SLOT',sent)
        self.assertIn('text-free',sent)
        self.assertIn('has_human=false',sent)
        self.assertNotIn('Print exactly this Japanese lettering',sent)


if __name__ == '__main__':
    unittest.main()
