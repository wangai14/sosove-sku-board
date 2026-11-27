"""Different products retain their own grounded identity through public planning interfaces."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from sku_board import backend, jp25_creative, jp25_product, jp25_semantic
from sku_board.tests import test_jp25_prompt_contract_regressions as fixtures
from sku_board.tests.test_jp25_narrative_coherence import coherent_checks


class GeneralProductTests(unittest.TestCase):
    def test_written_bag_features_survive_plan_serialization_and_final_compilation(self):
        brief = '商品名：ナイロン通勤バッグ。黒。上部ファスナーと内側ポケット2個。\n主なポイント\n1. 整理しやすい：鍵とスマホを別のポケットに収納。\n画像要求：背景#e5e8ef、日文、不出现价格。'
        profile = jp25_product.normalize({
            'category': 'commuter bag', 'family': 'accessory',
            'identity': 'Black nylon commuter bag', 'sourceQuote': 'ナイロン通勤バッグ。黒',
            'features': [{'part': 'closure', 'description': 'one top zipper', 'basis': 'brief', 'sourceQuote': '上部ファスナー'},
                         {'part': 'interior', 'description': 'two interior pockets', 'basis': 'brief', 'sourceQuote': '内側ポケット2個'}],
            'unknowns': ['dimensions not supplied'],
        }, brief, [], text_design=True)
        pages = backend.build_ai_image_suite_plan('[Product] commuter bag', brief)
        analysis = {'_jp25ProductProfile': profile, 'photographyGlobalRequirements': brief}
        pages = jp25_product.apply(pages, analysis)
        pages = fixtures.Jp25PromptContractRegressionTests.attach_remote_layers(pages)
        original = deepcopy(pages)
        normalized = backend.normalize_ai_image_suite_plan(json.loads(json.dumps(pages)))
        prompts, compiled = backend.build_ai_image_suite_prompts('[Product] commuter bag', brief,
            backend.AI_IMAGE_SUITE_SIZE, plan=normalized, suite_count=25,
            jp25_workbench_settings={'referenceMode': 'textDesign'})
        for page, prompt in zip(compiled, prompts):
            self.assertIn('two interior pockets', page['writtenProductIdentity'])
            self.assertIn('one top zipper', prompt)
            self.assertNotIn('anatomical waist', prompt)
            self.assertNotIn('baseline outfit', prompt)
        messages = jp25_creative.build_photography_plan_messages(pages, analysis)
        self.assertIn('two interior pockets', json.dumps(messages))
        self.assertEqual(pages, original)

    def test_pain_story_is_repaired_then_independently_rechecked_and_cache_is_content_bound(self):
        page = {'page': 12, 'role': '商品痛点1', 'sourcePointIndex': 1,
                'sourcePointVerbatim': '鍵がバッグの底で見つからない。専用ポケットで整理。',
                'headline': '鍵が見つからない朝に', 'textPolicy': 'requested'}
        candidate = {'page': 12, **{f: 'A happy woman holds a closed bag' for f in jp25_creative.PHOTOGRAPHY_FIELDS}}
        repaired = {**candidate, 'scene': 'Left: she searches a disorganized ordinary bag for her keys. Right: she takes keys from the target bag pocket.',
                    'action': 'Searches before; retrieves keys after', 'evidenceTreatment': 'Visible keys stored in the confirmed dedicated pocket'}
        calls = []
        def invoke(messages):
            calls.append(messages)
            return {'pages': [{'page': 12, 'sourcePointIndex': 1,
                'status': 'repair' if len(calls) == 1 else 'pass',
                'issues': ['只有结果，没有找不到钥匙的困难'] if len(calls) == 1 else [],
                **({'corrected': {f: repaired[f] for f in jp25_creative.PHOTOGRAPHY_FIELDS}} if len(calls) == 1 else {})}]}, 1
        checked, report, latency = jp25_semantic.check('photography', [page], {}, [candidate], invoke)
        self.assertEqual(len(calls), 2)
        self.assertEqual(checked[0]['scene'], repaired['scene'])
        self.assertEqual(report['passedPages'], [12])
        self.assertEqual(report['repairedPages'], [12])
        self.assertEqual(latency, 2)
        self.assertEqual(candidate['scene'], 'A happy woman holds a closed bag')
        _, cached, _ = jp25_semantic.check('photography', [page], {}, checked,
            lambda _: self.fail('unchanged review should be cached'), report)
        self.assertEqual(cached['passedPages'], [12])
        changed = {**page, 'sourcePointVerbatim': '肩の負担が気になる。幅広ストラップ。'}
        rechecks = []
        def blocked(messages):
            rechecks.append(messages)
            return {'pages': [{'page': 12, 'sourcePointIndex': 1, 'status': 'blocked', 'issues': ['证据不对应肩部负担']}]}, 1
        _, failed, _ = jp25_semantic.check('photography', [changed], {}, checked, blocked, report)
        self.assertEqual(len(rechecks), 1)
        self.assertEqual(failed['passedPages'], [])
        self.assertEqual(failed['blockedPages'], [12])

    def test_online_pipeline_excludes_failed_prompt_then_resumes_only_failed_page(self):
        brief = '黒い通勤バッグ。上部ファスナー。鍵を専用ポケットから取り出せる。'
        page = {'page': 12, 'role': '商品痛点1', 'sourcePointIndex': 1,
                'sourcePointVerbatim': '鍵を探すのに手間がかかる。専用ポケットから取り出せる。',
                'headline': '鍵が見つからない朝に', 'textPolicy': 'requested', 'jp25ReferenceMode': 'textDesign'}
        profile = {'category': 'commuter bag', 'family': 'accessory', 'identity': 'Black commuter bag',
                   'sourceQuote': '黒い通勤バッグ', 'features': [
                       {'part': 'closure', 'description': 'top zipper', 'basis': 'brief', 'sourceQuote': '上部ファスナー'}],
                   'unknowns': ['material unspecified'], 'sellingPointIntents':[
                       {'sourcePointIndex':1,'sourceQuote':'鍵を探すのに手間がかかる',
                        'customerProblem':'keys hard to find','mechanism':'dedicated pocket',
                        'observableOutcome':'keys stored separately and retrieved','baseline':'ordinary disorganized bag'}]}
        photo = {'page': 12, **{f: 'Find keys in the bag pocket' for f in jp25_creative.PHOTOGRAPHY_FIELDS},
                 'hasHuman': True, 'storyboard': {'pageType': 'painSolution',
                     **{f: '找不到钥匙的困难与专用口袋取出钥匙的解决' for f in ('conversionGoal','customerQuestion','visibleProof','emotion','readingOrder')}}}
        layers = {k: 'Left searches for keys; right retrieves keys from the confirmed pocket.' for k in jp25_semantic.LAYERS}
        layers['layoutAndCopy'] = 'Place headline "鍵が見つからない朝に" at top.'
        events, block_final = [], True
        def model(settings, messages):
            content = messages[1]['content']
            if '[JP25 CURRENT PRODUCT EXTRACTION]' in content:
                events.append('product')
                return json.dumps(profile), 1
            if '[JP25 PRODUCT CONSISTENCY]' in content:
                events.append('product-audit')
                return json.dumps({'status': 'pass', 'issues': []}), 1
            if '[JP25 PRINT COPY EDITOR]' in content:
                return json.dumps({'replacements': []}), 1
            if '[JP25 GLOBAL PHOTOGRAPHY PLAN]' in content:
                events.append('photography')
                return json.dumps({'visualBible': {'mood': 'calm','lighting':'window light','palette':'#e5e8ef'}, 'pages':[photo]}), 1
            if '[JP25 SEMANTIC REVIEW]' in content:
                data = json.loads(content.split('\n', 1)[1])
                stage = data['stage']
                events.append('review-' + stage)
                self.assertEqual(data['currentProduct']['category'], 'commuter bag')
                return json.dumps({'pages': [{'page': 12, 'sourcePointIndex': 1,
                    **({'coherenceChecks': coherent_checks(data['pages'][0]['candidate'])} if stage == 'prompt' else {}),
                    'baselineQuote': 'Left searches for keys' if stage == 'prompt' else photo['scene'],
                    'status': 'blocked' if stage == 'prompt' and block_final else 'pass',
                    'issues': ['取钥匙结果没有对应找钥匙的困难'] if stage == 'prompt' and block_final else []}]}), 1
            events.append('author')
            if not block_final:
                self.assertIn('取钥匙结果没有对应找钥匙的困难', content)
            return json.dumps({'pages': [{'page': 12, 'visualEnhancement': {'companyPromptLayers': layers,
                'imagePrompt': 'Create a Japanese e-commerce comparison image. Left searches for keys; right retrieves keys from the confirmed pocket. Text overlay: \"鍵が見つからない朝に\".',
                'approvedCopy': {'headline': '鍵が見つからない朝に', 'labels': []}}}]}), 1
        settings = {'model': 'fixture', 'timeout': 120, '_jp25CreativePlanning': True, '_jp25QualityGate': True}
        with patch.object(backend, 'invoke_ai_director_chat', side_effect=model):
            first, _ = backend.refine_ai_director_page_visuals(settings, [page], {'photographyGlobalRequirements':brief},
                backend.AI_IMAGE_LANDING_SUITE_KEY, 'JP', {})
            self.assertFalse(first['_creativePassStats']['companyPromptComplete'])
            self.assertEqual(first['_creativePassStats']['semanticBlockedPages'], [12])
            self.assertEqual(first['pageVisualEnhancements'], {})
            stale = deepcopy(page)
            stale['visualEnhancement'] = {'companyPromptLayers': layers}
            applied = backend.apply_ai_director_visual_enhancements([stale], first)
            self.assertEqual(applied[0]['jp25SemanticStatus'], 'blocked')
            self.assertNotIn('companyPromptLayers', applied[0].get('visualEnhancement', {}))
            self.assertEqual(backend.ai_image_jp_company_prompt_status(applied)['readyCount'], 0)
            block_final = False
            completed, _ = backend.refine_ai_director_page_visuals(settings, [page], first,
                backend.AI_IMAGE_LANDING_SUITE_KEY, 'JP', {})
            self.assertTrue(completed['_creativePassStats']['companyPromptComplete'])
            self.assertEqual(completed['_creativePassStats']['semanticReviewedPages'], 1)
            self.assertEqual(events.count('product'), 1)
            self.assertEqual(events.count('photography'), 1)
            self.assertEqual(events.count('review-photography'), 1)
            self.assertEqual(events.count('author'), 2)
            before = list(events)
            cached, _ = backend.refine_ai_director_page_visuals(settings, [page], completed,
                backend.AI_IMAGE_LANDING_SUITE_KEY, 'JP', {})
            self.assertTrue(cached['_creativePassStats']['companyPromptComplete'])
            self.assertEqual(events, before)

    def test_fabricated_source_or_style_image_cannot_become_product_features(self):
        profile = {'category': 'bag','family':'accessory','identity':'Black bag','sourceQuote':'黒いバッグ',
                   'features':[{'part':'material','description':'leather','basis':'brief','sourceQuote':'本革'}]}
        with self.assertRaisesRegex(ValueError, '引用不在'):
            jp25_product.normalize(profile, '黒いバッグ', [], text_design=True)
        profile['features'][0] = {'part':'material','description':'leather','basis':'reference','referenceIndex':1}
        for design, role in [(True, 'product'), (False, 'layout'), (False, 'person')]:
            with self.subTest(design=design, role=role), self.assertRaises(ValueError):
                jp25_product.normalize(profile, '黒いバッグ', [{'index':1,'role':role}], text_design=design)

    def test_missing_review_or_source_reassignment_cannot_pass(self):
        page = {'page':3,'sourcePointIndex':2}
        candidate = {f: 'use evidence' for f in jp25_creative.PHOTOGRAPHY_FIELDS}
        for payload in ({'pages':[]}, {'pages':[{'page':3,'sourcePointIndex':1,'status':'pass','issues':[]}]},
                        {'pages':[{'page':3,'sourcePointIndex':2,'status':'repair','issues':['偏题'],
                                   'corrected':{'sourcePointVerbatim':'different point'}}]}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                jp25_semantic.check('photography', [page], {}, [candidate], lambda _: (payload, 1))

    def test_flat_english_product_sources_stay_out_of_shared_requirements(self):
        brief = 'Product name: Stainless kitchen opener. Selling point 1: Large-grip handle. Customer problem: grip slips on narrow handles. Feature: wide textured grip. Selling point 2: Hanging storage. Feature: tail hanging hole. Global requirements: background #e5e8ef; Japanese text; no price.'
        points = backend.extract_ai_image_jp_source_points('', brief)
        self.assertEqual(len(points), 2)
        self.assertIn('tail hanging hole', points[1]['sourceVerbatim'])
        globals_ = backend.ai_image_prompt_global_constraints(brief, 3600, include_identity=False)
        self.assertIn('#e5e8ef', globals_)
        self.assertNotIn('tail hanging hole', globals_)
        self.assertNotIn('grip slips', globals_)

    def test_apparel_and_appliance_get_distinct_confirmed_features_without_previous_product(self):
        cases = [
            ('apparel', 'Vネックの白いブラウス。フレンチスリーブ。', 'White V-neck blouse',
             'Vネックの白いブラウス', 'sleeve', 'French cap sleeves', 'フレンチスリーブ'),
            ('appliance', 'ステンレス電気ケトル。取り外せる台座。', 'Stainless electric kettle',
             'ステンレス電気ケトル', 'base', 'detachable base', '取り外せる台座'),
        ]
        for family, source, identity, quote, part, feature, evidence in cases:
            with self.subTest(family=family):
                brief = source + '\n主なポイント\n1. 扱いやすい：日常の使用を具体的に示す。\n画像要件：背景#e5e8ef。'
                profile = jp25_product.normalize({'category': identity,'family':family,'identity':identity,
                    'sourceQuote':quote,'features':[{'part':part,'description':feature,'basis':'brief','sourceQuote':evidence}],
                    'unknowns':[]}, brief, [], text_design=True)
                analysis = {'_jp25ProductProfile':profile,'photographyGlobalRequirements':brief}
                pages = jp25_product.apply(backend.build_ai_image_suite_plan('[Product] '+identity, brief), analysis)
                pages = fixtures.Jp25PromptContractRegressionTests.attach_remote_layers(pages)
                normalized = backend.normalize_ai_image_suite_plan(json.loads(json.dumps(pages)))
                prompts, _ = backend.build_ai_image_suite_prompts('[Product] '+identity, brief, backend.AI_IMAGE_SUITE_SIZE,
                    plan=normalized,suite_count=25,jp25_workbench_settings={'referenceMode':'textDesign'})
                for prompt in prompts:
                    self.assertIn(feature, prompt)
                    self.assertNotIn('top zipper', prompt)
                    self.assertNotIn('two interior pockets', prompt)
                    if family == 'appliance': self.assertNotIn('anatomical waist', prompt)

    def test_real_product_identity_can_use_product_original_when_brief_has_no_category(self):
        payload = {'category':'kettle','family':'appliance','identity':'Stainless electric kettle',
            'sourceQuote':'','identityReferenceIndex':2,
            'features':[{'part':'body','description':'stainless body','basis':'reference','referenceIndex':2}], 'unknowns':[]}
        result = jp25_product.normalize(payload, '日本25张套图', [{'index':1,'role':'person'},{'index':2,'role':'product'}], text_design=False)
        self.assertEqual(result['identityReferenceIndex'], 2)
        with self.assertRaises(ValueError):
            jp25_product.normalize(payload, '日本25张套图', [{'index':2,'role':'product'}], text_design=True)

    def test_successful_review_accepts_explicit_null_correction(self):
        page = {'page':1,'sourcePointIndex':0,'focusSlot':'hero'}
        candidate = {f:'Single dominant product view' for f in jp25_creative.PHOTOGRAPHY_FIELDS}
        _, report, _ = jp25_semantic.check('photography',[page],{},[candidate], lambda _: (
            {'pages':[{'page':1,'sourcePointIndex':0,'status':'pass','issues':[],'corrected':None}]},1))
        self.assertEqual(report['passedPages'],[1])

    def test_repair_may_repeat_but_never_rewrite_the_authored_headline(self):
        page = {'page':15,'sourcePointIndex':2,'headline':'掛けて収納','role':'结构与工艺'}
        candidate = {'localizedHeadline':'掛けて収納','companyPromptLayers':{'visualNarrative':'An unsupported gold hook'}}
        calls = []
        def repair(messages):
            calls.append(messages)
            return {'pages':[{'page':15,'sourcePointIndex':2,'status':'repair' if len(calls)==1 else 'pass',
                'issues':['不要臆造金色材质'] if len(calls)==1 else [],
                **({'corrected':{'localizedHeadline':'掛けて収納','companyPromptLayers':{'visualNarrative':'The product hangs through its documented hole on a neutral hook.'}}} if len(calls)==1 else {})}]},1
        checked, report, _ = jp25_semantic.check('prompt',[page],{},[candidate],repair)
        self.assertEqual(report['passedPages'],[15])
        self.assertEqual(checked[0]['localizedHeadline'],'掛けて収納')
        with self.assertRaisesRegex(ValueError,'日文标题'):
            jp25_semantic.check('prompt',[page],{},[candidate],lambda _: ({'pages':[{'page':15,'sourcePointIndex':2,
                'status':'repair','issues':['偏题'],'corrected':{'localizedHeadline':'別の文案','shotConcept':'A different view'}}]},1))

    def test_source_intents_follow_their_ids_and_do_not_leak_other_benefits(self):
        pages = [{'page':12,'sourcePointIndex':1,'sourcePointVerbatim':'細い持ち手では滑る。幅広の滑り止めハンドル。','role':'商品痛点1'},
                 {'page':15,'sourcePointIndex':2,'sourcePointVerbatim':'吊り下げ穴でフック収納。','role':'结构与工艺'}]
        profile = {'category':'opener','family':'home','identity':'Manual opener','sourceQuote':'手動オープナー',
            'features':[], 'unknowns':[], 'sellingPointIntents':[
                {'sourcePointIndex':2,'sourceQuote':'吊り下げ穴でフック収納', 'customerProblem':'storage choice',
                 'mechanism':'tail hanging hole','observableOutcome':'hangs on hook','baseline':'no comparison required'},
                {'sourcePointIndex':1,'sourceQuote':'細い持ち手では滑る。幅広の滑り止めハンドル',
                 'customerProblem':'ordinary narrow handles slip','mechanism':'wide anti-slip handle',
                 'observableOutcome':'hand visibly grips target handle','baseline':'ordinary narrow-handle opener'}]}
        normalized = jp25_product.normalize(profile, '手動オープナー\n'+pages[0]['sourcePointVerbatim']+pages[1]['sourcePointVerbatim'],
            [],text_design=True,pages=pages)
        applied = jp25_product.apply(pages, {'_jp25ProductProfile':normalized})
        self.assertIn('ordinary narrow',applied[0]['sourceIntent']['baseline'])
        self.assertEqual(applied[1]['sourceIntent']['mechanism'],'tail hanging hole')
        message = jp25_semantic.messages('photography',[applied[0]],{'_jp25ProductProfile':normalized},[{'scene':'gripping'}])
        submitted = json.dumps(message)
        self.assertIn('ordinary narrow-handle opener',submitted)
        self.assertNotIn('tail hanging hole',submitted)
        self.assertNotIn('tail hanging hole',applied[0]['productIdentityContract'])
        profile['sellingPointIntents'][0]['sourceQuote'] = '細い持ち手では滑る'
        with self.assertRaisesRegex(ValueError,'对应卖点'):
            jp25_product.normalize(profile,'手動オープナー\n'+pages[0]['sourcePointVerbatim']+pages[1]['sourcePointVerbatim'],
                [],text_design=True,pages=pages)

    def test_review_batch_error_preserves_other_passed_pages(self):
        pages = [{'page':n,'sourcePointIndex':n,'role':'结构与工艺'} for n in range(1,7)]
        candidates = [{f:'Inspect documented construction' for f in jp25_creative.PHOTOGRAPHY_FIELDS} for p in pages]
        def model(messages):
            data = json.loads(messages[1]['content'].split('\n',1)[1])
            numbers = [p['contentContract']['page'] for p in data['pages']]
            if numbers == [6]: raise ValueError('model response missing')
            return {'pages':[{'page':n,'sourcePointIndex':n,'status':'pass','issues':[]} for n in numbers]},1
        _, report, _ = jp25_semantic.check_batches('photography',pages,{},candidates,model)
        self.assertEqual(report['passedPages'],[1,2,3,4,5])
        self.assertEqual(report['blockedPages'],[6])
        self.assertNotIn('6',report['records'])

    def test_supported_flat_layer_and_optional_risk_shapes_are_normalized_before_recheck(self):
        page={'page':15,'sourcePointIndex':1,'role':'结构与工艺'}
        candidate={'companyPromptLayers':{'visualNarrative':'Unsupported extra gold part'}}
        calls=[]
        def model(messages):
            calls.append(messages)
            return {'pages':[{'page':15,'sourcePointIndex':1,'status':'repair' if len(calls)==1 else 'pass',
                'issues':['不要增加金色部件'] if len(calls)==1 else [],
                **({'corrected':{'visualNarrative':'Inspect only the confirmed neutral part','negativeConstraints':None,
                                 'riskControls':'Do not invent an additional part'}} if len(calls)==1 else {})}]},1
        checked,report,_=jp25_semantic.check('prompt',[page],{},[candidate],model)
        self.assertEqual(report['passedPages'],[15])
        self.assertEqual(checked[0]['companyPromptLayers']['visualNarrative'],'Inspect only the confirmed neutral part')
        self.assertEqual(checked[0]['negativeConstraints'],[])
        self.assertEqual(checked[0]['riskControls'],['Do not invent an additional part'])

    def test_benefit_and_craft_review_do_not_require_pain_baseline_or_all_source_visual_suggestions(self):
        page={'page':6,'sourcePointIndex':4,'focusSlot':'main:3','role':'卖点4主图',
            'sourcePointVerbatim':'透け防止。一体型裏地。LPビジュアル提案：断面図やテスト済みバッジ。'}
        candidate={f:'A clear close-up of the integrated lining in the current target product' for f in jp25_creative.PHOTOGRAPHY_FIELDS}
        messages=jp25_semantic.messages('photography',[page],{},[candidate])
        data=json.loads(messages[1]['content'].split('\n',1)[1])
        policy=data['pages'][0]['contentContract']['reviewPolicy']
        self.assertFalse(policy['requiresPainBaseline'])
        self.assertFalse(policy['requiresEverySuggestedVisual'])
        self.assertFalse(policy['requiresUnsupportedTestBadge'])
        self.assertTrue(policy['allowDirectFeatureCloseup'])

    def test_passing_v1_report_is_reused_only_when_original_content_is_unchanged(self):
        page={'page':1,'focusSlot':'hero','sourcePointIndex':0}
        candidate={'scene':'One dominant product photo'}
        previous={'version':'jp25-source-semantic-v1','stage':'photography',
                  'records':{'1':'d3be1c6c1394ccc90b235c19d352af083b35a04c1969092d0350355c86079d2a'}}
        _,report,_=jp25_semantic.check('photography',[page],{},[candidate],
            lambda _: self.fail('already passed unchanged frame must not rerun the model'),previous)
        self.assertEqual(report['passedPages'],[1])
        calls=[]
        def changed(messages):
            calls.append(messages)
            return {'pages':[{'page':1,'sourcePointIndex':0,'status':'blocked','issues':['目标商品不一致']}]},1
        _,changed_report,_=jp25_semantic.check('photography',[page],{},[{'scene':'Different target product'}],changed,previous)
        self.assertEqual(len(calls),1)
        self.assertEqual(changed_report['passedPages'],[])


if __name__ == '__main__': unittest.main()
