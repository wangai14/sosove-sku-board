from copy import deepcopy
import json
import unittest

from sku_board import backend, jp25_creative, jp25_photography_batches, jp25_semantic
from sku_board.tests import test_jp25_creative_integration as fixtures
from sku_board.tests import test_jp25_direct_prompt as prompt_fixtures


CONSTRUCTION = 'A connected V-neck bodice, diagonal cap sleeves, smooth covered high waist band and straight wide legs.'


class ConstructionHandoffTests(unittest.TestCase):
    def analysis(self):
        analysis = fixtures.Jp25CreativeIntegrationTests.analysis()
        analysis['_jp25PhotographyPlan']['visualBible']['construction'] = CONSTRUCTION
        return analysis

    def test_shared_construction_reaches_author_review_and_persisted_page(self):
        analysis = self.analysis()
        pages = fixtures.Jp25CreativeIntegrationTests.pages()
        plan = jp25_creative.normalize_photography_plan(analysis['_jp25PhotographyPlan'], pages)
        self.assertEqual(plan['visualBible'].get('construction'), CONSTRUCTION)
        applied = jp25_creative.apply_photography_plan(pages, plan)
        self.assertEqual(applied[0].get('renderProductConstruction'), CONSTRUCTION)
        request = backend.build_ai_director_page_refinement_messages(applied[:1], analysis,
            backend.AI_IMAGE_LANDING_SUITE_KEY, 'JP')
        self.assertIn(CONSTRUCTION, json.dumps(request))
        review = jp25_semantic.messages('prompt', applied[:1], analysis, [{}])
        self.assertIn(CONSTRUCTION, json.dumps(review))
        restored = backend.normalize_ai_image_suite_plan(applied[:1], 1)[0]
        self.assertEqual(restored.get('renderProductConstruction'), CONSTRUCTION)

    def test_direct_image_submission_keeps_construction_without_overriding_variant_or_crop(self):
        page = prompt_fixtures.DirectPromptTests().page()
        page.update(renderProductConstruction=CONSTRUCTION, hasHuman=False,
                    primaryVariant='black', jp25ReferenceMode='textDesign')
        before = deepcopy(page)
        prompt = backend.ai_image_jp_company_remote_authored_execution_prompt(page, 'Jumpsuit', 25)
        self.assertIn(CONSTRUCTION, prompt)
        self.assertIn('visible target-product parts', prompt)
        self.assertIn('page-specific color', prompt)
        self.assertIn('ordinary comparison baseline', prompt)
        self.assertEqual(page, before)
        page.pop('renderProductConstruction')
        self.assertNotIn(CONSTRUCTION,
            backend.ai_image_jp_company_remote_authored_execution_prompt(page, 'Jumpsuit', 25))

    def test_new_construction_invalidates_semantic_pass_and_absent_plan_clears_stale_value(self):
        analysis = self.analysis()
        page = fixtures.Jp25CreativeIntegrationTests.pages()[0]
        prior = jp25_semantic._fingerprint('photography', page, analysis, {'scene': 'Existing scene'})
        analysis['_jp25PhotographyPlan']['visualBible']['construction'] = 'A different audited construction.'
        self.assertNotEqual(prior, jp25_semantic._fingerprint('photography', page, analysis, {'scene': 'Existing scene'}))
        plan = analysis['_jp25PhotographyPlan']
        plan['visualBible'].pop('construction')
        pages = fixtures.Jp25CreativeIntegrationTests.pages()
        pages[0]['renderProductConstruction'] = 'STALE'
        self.assertNotIn('renderProductConstruction', jp25_creative.apply_photography_plan(pages, plan)[0])

    def test_batched_planning_preserves_one_construction_and_uses_current_product_not_apparel_recipe(self):
        pages = fixtures.Jp25CreativeIntegrationTests.pages()[:6]
        analysis = self.analysis()
        analysis['_jp25ProductProfile'] = {'category': 'Kettle', 'identity': 'A kettle', 'family': 'appliance',
            'referenceMode': 'textDesign', 'features': [{'part': 'handle', 'description': 'A detachable handle.'}],
            'designChoices': [{'part': 'handle', 'appearance': 'A smooth arched handle.'}]}
        contexts = []
        routes = [{'page': p['page'], **{k: 'Source-bound choice' for k in jp25_creative.SHOT_ROUTE_FIELDS}} for p in pages]
        def invoke(messages):
            context = json.loads(messages[1]['content'].split('\n', 1)[1])
            contexts.append(context)
            self.assertIn('construction', context['responseShape']['visualBible'])
            self.assertEqual(context['sharedSubjects']['product']['category'], 'Kettle')
            if context['requestedPageNumbers']:
                self.assertEqual(context['lockedVisualBible']['construction'], CONSTRUCTION)
            payload = fixtures.Jp25CreativeIntegrationTests.photography_plan()
            payload['visualBible']['construction'] = CONSTRUCTION
            payload['shotRoutes'] = routes
            payload['pages'] = [p for p in payload['pages'] if p['page'] in context['requestedPageNumbers']]
            return json.dumps(payload), 1
        result, _ = jp25_photography_batches.plan(pages, analysis, invoke, json.loads, workers=1)
        self.assertEqual(len(contexts), 3)
        self.assertEqual(result['visualBible']['construction'], CONSTRUCTION)


if __name__ == '__main__':
    unittest.main()
