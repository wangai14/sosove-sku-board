"""Actual five-point input: shared garment, separate page stories, actual dispatch."""
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from sku_board import backend, jp25_creative, jp25_art_direction
from sku_board.tests import test_jp25_prompt_contract_regressions as fixtures
from sku_board.tests.test_jp25_workbench import image, upload

BRIEF = Path(__file__).with_name('fixtures').joinpath('jp25-company-five-brief.txt').read_text(encoding='utf-8')
SETTINGS = {'referenceMode': 'textDesign'}


class ContentBoundaryTests(unittest.TestCase):
    def pages(self, prompt='[Product] white V-neck jumpsuit'):
        pages = fixtures.Jp25PromptContractRegressionTests.attach_remote_layers(
            backend.build_ai_image_suite_plan(prompt, BRIEF, count=25))
        for page in pages:
            page['jp25ReferenceMode'] = 'textDesign'
            page['productTruthSummary'] = 'Grey standalone trousers from uploaded image'
        return pages

    def test_global_constraints_do_not_contain_any_selling_point_body(self):
        globals_ = backend.ai_image_prompt_global_constraints(BRIEF, 3600, include_identity=False)
        self.assertIn('#e5e8ef', globals_)
        self.assertIn('不出现价格', globals_)
        for claim in ('10cm', '出産後', 'ノースリーブ', 'ジャケット1枚', '透け防止テスト'):
            self.assertNotIn(claim, globals_)

    def test_actual_single_line_transport_keeps_boundaries_in_final_prompt(self):
        flat = ' '.join(BRIEF.split())
        points = backend.extract_ai_image_jp_source_points('', flat)
        self.assertEqual(len(points), 5)
        self.assertEqual(points[0]['title'], '脚長見え＆黄金比シルエット')
        for point in points:
            for label in ('ターゲットの悩み', 'キャッチコピー', '商品特長', 'LPビジュアル提案'):
                self.assertIn(label, point['sourceVerbatim'])
        globals_ = backend.ai_image_prompt_global_constraints(flat,3600,include_identity=False)
        self.assertIn('不出现价格', globals_)
        self.assertNotIn('売りポイント', globals_)
        self.assertNotIn('10cm', globals_)
        pages = fixtures.Jp25PromptContractRegressionTests.attach_remote_layers(
            backend.build_ai_image_suite_plan('[Product] white V-neck jumpsuit',flat))
        self.assertEqual(pages[1].get('sourcePointIndex'),0)
        self.assertEqual(pages[11].get('sourcePointIndex'),1)
        for p in pages:
            p['jp25ReferenceMode']='textDesign'
            p['promptGlobalConstraints']=flat # A browser/server saved plan may still contain the old leak.
        prompts,_=backend.build_ai_image_suite_prompts('[Product] white V-neck jumpsuit',flat,
            backend.AI_IMAGE_SUITE_SIZE,plan=pages,suite_count=25,jp25_workbench_settings=SETTINGS)
        self.assertNotIn('10cm',prompts[11])
        self.assertNotIn('出産後',prompts[1])
        self.assertIn('color-lineup only',prompts[1])
        self.assertIn('one dominant photograph',prompts[0])

    def test_page_authoring_receives_only_its_source_and_purpose_with_shared_design(self):
        pages = self.pages()
        analysis = {'productSummary': 'Grey standalone trousers', 'photographyGlobalRequirements': BRIEF,
                    'productVisualDNA': {'category': 'grey trousers'}}
        for number, own, other in [(12, '出産後', '10cm'), (20, '二の腕', '3:7'), (24, '朝は時間がない', '10cm')]:
            messages = backend.build_ai_director_page_refinement_messages([pages[number-1]], analysis,
                backend.AI_IMAGE_LANDING_SUITE_KEY, '', None)
            submitted = json.dumps(messages, ensure_ascii=False)
            self.assertIn(own, submitted)
            self.assertNotIn(other, submitted)
            self.assertNotIn('Grey standalone trousers', submitted)
            self.assertNotIn('7:45', submitted, 'The example wardrobe story must not contaminate other pains')
            self.assertIn('French', submitted)
        self.assertEqual(analysis['productSummary'], 'Grey standalone trousers')

    def test_shared_visual_plan_does_not_reintroduce_another_pages_story(self):
        pages = self.pages()
        photo_pages = [{"page":n, "hasHuman":True,
            **{field: f'{field} of page {n}' for field in jp25_creative.PHOTOGRAPHY_FIELDS}}
            for n in range(1,26)]
        photo_pages[3]['scene'] = '10cm waist elasticity demonstration'
        analysis = {'photographyGlobalRequirements': BRIEF, '_jp25PhotographyPlan': {
            'visualBible': {'mood':'calm','lighting':'natural','palette':'#e5e8ef', **jp25_art_direction.DEFAULT_BIBLE},
            'pages':photo_pages}}
        messages = backend.build_ai_director_page_refinement_messages([pages[11]], analysis,
            backend.AI_IMAGE_LANDING_SUITE_KEY, '', None)
        submitted = json.dumps(messages, ensure_ascii=False)
        self.assertNotIn('10cm', submitted)
        self.assertIn('camera of page 25', submitted)

    def test_whole_suite_design_does_not_receive_uploaded_garment_as_target(self):
        analysis = {'productSummary':'Grey standalone trousers', 'photographyGlobalRequirements':BRIEF,
                    'productVisualDNA': {'category':'Grey standalone trousers'}}
        messages = jp25_creative.build_photography_plan_messages(self.pages(), analysis)
        submitted = json.dumps(messages, ensure_ascii=False)
        self.assertNotIn('Grey standalone trousers', submitted)
        self.assertIn('French cap sleeves', submitted)
        self.assertIn('10cm', submitted, 'Whole-suite planning still knows all five source points')

    def test_serialization_keeps_complete_shared_written_construction(self):
        _, pages = backend.build_ai_image_suite_prompts('[Product] white V-neck jumpsuit', BRIEF,
            backend.AI_IMAGE_SUITE_SIZE, plan=self.pages(), suite_count=25, jp25_workbench_settings=SETTINGS)
        normalized = backend.normalize_ai_image_suite_plan(json.dumps(pages))
        identities = {p['writtenProductIdentity'] for p in normalized}
        self.assertEqual(len(identities),1)
        self.assertIn('French cap sleeves', next(iter(identities)))
        self.assertEqual(normalized[0]['writtenProductIdentity'], ' '.join(pages[0]['writtenProductIdentity'].split()))

    def test_compiler_preserves_single_point_and_same_written_design_across_pages(self):
        prompts, pages = backend.build_ai_image_suite_prompts('[Product] white V-neck jumpsuit', BRIEF,
            backend.AI_IMAGE_SUITE_SIZE, plan=self.pages(), suite_count=25, jp25_workbench_settings=SETTINGS)
        for n in (3, 6, 12, 20, 24):
            self.assertIn('French', prompts[n-1])
            self.assertNotIn('Grey standalone trousers', prompts[n-1])
        for n in (6, 12, 20, 24):
            self.assertNotIn('10cm', prompts[n-1])
        self.assertIn('same camera height', prompts[2])
        self.assertIn('baseline', prompts[11])
        self.assertIn('baseline', prompts[23])

    def test_real_dispatch_uses_text_identity_and_person_only_without_other_point(self):
        # Planning and dispatch both extend the prompt with the workbench carousel
        # contract, so the saved plan must be authored from that same prompt.
        from sku_board import jp25_workbench
        pages = self.pages(jp25_workbench.planning_brief('[Product] white V-neck jumpsuit', SETTINGS, page_count=25))
        original = deepcopy(pages)
        fields = {'prompt': '[Product] white V-neck jumpsuit', 'suiteBrief': BRIEF, 'mode': 'edit',
                  'model': 'gpt-image-2.5-sunburst', 'size': '1500x2000', 'count': '1', 'quality': 'high',
                  'suiteKey': backend.AI_IMAGE_LANDING_SUITE_KEY, 'suiteCount': '25', 'suitePlan': json.dumps(pages),
                  'suitePageIndexes': '[12]', 'referenceBindings': '[{"role":"product"},{"role":"person"}]',
                  'jp25Workbench': json.dumps(SETTINGS)}
        with patch.object(backend, 'chatgpt2api_image_tasks_enabled', return_value=True), patch.object(backend,
            'generate_images_via_chatgpt2api_tasks', return_value={'outputs':[{'index':0,'image':(image(),'image/png')}],
            'errors':[], 'pending':[], 'taskIds':[], 'timedOut':False}) as provider, patch.object(backend,
            'save_ai_image_outputs', return_value=([{'id':'fixture','name':'fixture.png'}], ['preview'])), patch.object(
            backend, 'ai_image_programmatic_typography_enabled', return_value=False):
            files = {'reference0': upload(image()), 'reference1': upload(image())}
            files['reference0'].filename = 'grey-trousers.png'
            files['reference1'].filename = 'person.png'
            backend.generate_ad_launch_ai_image_edit(fields, files, {'role':'admin'})
        submitted = provider.call_args.kwargs['prompts'][0]
        self.assertIn('出産後', submitted)
        self.assertNotIn('10cm', submitted)
        self.assertNotIn('Grey standalone trousers', submitted)
        self.assertNotIn('exact product/variant anchor', submitted)
        self.assertEqual([r[0] for r in provider.call_args.kwargs['reference_images_by_page'][0]], ['person.png', 'grey-trousers.png'])
        self.assertEqual(pages, original)

    def test_saved_scene_replaces_contradictory_positive_narrative_and_geometry(self):
        pages=self.pages()
        page=pages[11]
        page['visualEnhancement']['companyPromptLayers']['visualNarrative']='OLD_PRESSURE_STORY: the model sits at an office desk showing waist compression.'
        page['visualEnhancement']['companyPromptLayers']['layoutAndCopy']='OLD_SINGLE_PANEL: only one happy woman at a desk.'
        page['visualEnhancement']['actionDirection']='OLD_ACTION: press the elastic band at the desk.'
        original=deepcopy(pages)
        scene='Left: worried about body proportions in an ordinary loose jumpsuit. Right: the same woman confident in the white French-sleeve V-neck jumpsuit. Matched full-body 50mm framing and window light.'
        settings={'referenceMode':'textDesign','pages':{'12':{'headline':'こんなお悩み、ありませんか','scene':scene,'goal':'Explain body balance, not waistband comfort.'}}}
        prompts,compiled=backend.build_ai_image_suite_prompts('[Product] white V-neck jumpsuit',BRIEF,
            backend.AI_IMAGE_SUITE_SIZE,plan=pages,suite_count=25,jp25_workbench_settings=settings)
        self.assertIn(scene,prompts[11])
        for old in ('OLD_PRESSURE_STORY','OLD_SINGLE_PANEL','OLD_ACTION'):
            self.assertNotIn(old,prompts[11])
        self.assertIn('こんなお悩み、ありませんか',prompts[11])
        self.assertEqual(pages,original)


if __name__ == '__main__': unittest.main()
