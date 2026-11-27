import json
import unittest
from copy import deepcopy

from sku_board import backend, jp25_continuous, jp25_suite_direction, jp34_slots
from sku_board import jp34_visual_rhythm as rhythm
from sku_board.tests import test_jp34_slots as fixture


class VisualRhythmTests(unittest.TestCase):
    def pages(self):
        return fixture.Apparel34Tests().plan()

    def test_layout_plan_is_product_independent_and_adjacent_frames_vary(self):
        plans = [rhythm.plan(p) for p in self.pages()]
        for a, b in zip(plans, plans[1:]):
            if a['layout'] == 'catalog' or b['layout'] == 'catalog':
                continue
            self.assertGreaterEqual(sum(a[k] != b[k] for k in rhythm.DIMENSIONS), 2)
        self.assertGreaterEqual(len({p['layout'] for p in plans}), 8)
        self.assertEqual(plans[30]['sceneCount'], 3)
        self.assertNotIn('trousers', json.dumps(plans).lower())

    def test_white_slots_never_get_copy_or_evidence_insets(self):
        for p in self.pages()[17:20]:
            plan = rhythm.plan(p)
            self.assertEqual(plan['copyLayout'], 'none')
            self.assertEqual(plan['layout'], 'catalog')
            self.assertIn('No text', rhythm.prompt_block(p, plan))
            self.assertNotIn('headline zone', rhythm.prompt_block(p, plan))

    def test_map_request_carries_concrete_blueprints_and_known_neighbors(self):
        pages = self.pages()
        request = jp25_continuous._direction_request({p['page']:p for p in pages}, [4,5,6])
        for row in request['pages']:
            self.assertEqual(row['visualPlan']['version'], rhythm.VERSION)
            self.assertTrue(row['visualPlan']['zones'])
        self.assertIn('copyLayout', request['instruction'])

    def test_map_metadata_roundtrips_but_unknown_keys_and_wrong_versions_do_not(self):
        p = self.pages()[3]
        raw = {'page':4, 'visualForm':'mechanismCloseup', 'composition':'Action on the observed product detail.',
               'headlineIdea':'構造を見せる', 'visualPlan':{**rhythm.plan(p), 'secret':'discard'}}
        out = jp25_suite_direction.normalize([raw], [4])['4']
        self.assertEqual(out['visualPlan'], rhythm.plan(p))
        raw['visualPlan']['version'] = 'unknown'
        self.assertNotIn('visualPlan', jp25_suite_direction.normalize([raw],[4])['4'])

    def test_final_backend_compilation_carries_actual_layout_not_only_metadata(self):
        pages = fixture.Apparel34Tests().authored()
        for p in pages:
            plan = rhythm.plan(p)
            p['jp25PageDirection'] = {'page':p['page'], 'visualForm':'editorial',
                'composition':f'Concrete scene {p["page"]}.', 'headlineIdea':p['headline'], 'visualPlan':plan}
            p['modelPrompt'] = jp25_continuous.compile_prompt(p, p['visualEnhancement'])
        normalized = backend.normalize_ai_image_suite_plan(json.dumps(pages), 34)
        prompts, _ = backend.build_ai_image_suite_prompts('女士阔腿裤', fixture.BRIEF, '1500x2000',
            suite_count=34, plan=normalized)
        for n in (1,3,4,7,18,31):
            self.assertIn('PAGE VISUAL BLUEPRINT', prompts[n-1])
            self.assertEqual(normalized[n-1]['jp25PageDirection']['visualPlan'], rhythm.plan(pages[n-1]))
        self.assertIn('three distinct scenes in this single image', prompts[30])
        self.assertNotIn('headline zone', prompts[17])

    def test_audit_detects_actual_repeated_map_text_without_awarding_image_pass(self):
        pages = self.pages()
        directions = {str(p['page']):{'page':p['page'], 'composition':f'Unique composition number {p["page"]}',
            'visualPlan':rhythm.plan(p)} for p in pages}
        directions['5']['composition'] = directions['4']['composition']
        report = rhythm.audit(pages, directions)
        self.assertIn([4,5], report['duplicateCompositionPairs'])
        self.assertTrue(report['requiresImageReview'])
        self.assertEqual(report['status'], 'needs-revision')
        directions['5']['composition'] = 'Different composition with observed evidence.'
        self.assertEqual(rhythm.audit(pages,directions)['status'], 'planned')

    def test_new_policy_versions_author_context_but_does_not_mutate_input(self):
        pages = self.pages()
        before = deepcopy(pages)
        ctx = jp25_continuous._context(pages,{})
        self.assertEqual(ctx['visualRhythmVersion'], rhythm.VERSION)
        self.assertEqual(pages,before)

    def test_matrix_recipe_does_not_falsely_pass_missing_or_repeated_actual_scenes(self):
        from sku_board import jp25_workbench
        pages = fixture.Apparel34Tests().authored()
        p = pages[30]
        p['jp25PageDirection'] = {'visualPlan':rhythm.plan(p)}
        p['carouselPlan']['sceneMatrix'] = 'office\noffice\noffice'
        self.assertFalse(jp25_workbench.carousel_report(pages)['checks']['sceneMatrix']['pass'])
        p['carouselPlan']['sceneMatrix'] = 'office\nweekend walk\nmeeting friends'
        self.assertTrue(jp25_workbench.carousel_report(pages)['checks']['sceneMatrix']['pass'])

    def test_repair_only_repeated_map_rows_and_keep_other_saved_work(self):
        pages = self.pages()[3:6]
        directions = {str(p['page']):{'page':p['page'], 'visualForm':'construction',
            'composition':'One identical composition.', 'headlineIdea':'構造の説明',
            'visualPlan':rhythm.plan(p)} for p in pages}
        draft = {'messages':[], 'pageDirections':directions, 'records':{'4':{'saved':True}}}
        original = deepcopy(directions['4'])
        calls=[]
        def invoke(messages):
            q=json.loads(messages[-1]['content'].split('\n',1)[1]); calls.append(q)
            return {'pageDirections':[dict(directions[str(n)],composition=f'Distinct evidence layout {n}.')
                    for n in q['requestedPageNumbers']]},1
        jp25_continuous._repair_visual_rhythm(draft,{p['page']:p for p in pages},invoke)
        self.assertEqual(calls[0]['requestedPageNumbers'],[5,6])
        self.assertEqual(draft['pageDirections']['4'],original)
        self.assertEqual(draft['records'],{'4':{'saved':True}})
        self.assertEqual(draft['visualRhythmReport']['status'],'planned')


if __name__ == '__main__':
    unittest.main()
