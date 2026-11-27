"""The actual source-to-dispatch boundary must keep planning prose off artwork."""
import unittest
from copy import deepcopy
import json
from unittest.mock import patch
from sku_board import backend, jp25_semantic, jp25_product, jp25_workbench, jp25_creative
from sku_board.tests.test_jp25_narrative_coherence import coherent_checks


class PrintBoundaryTests(unittest.TestCase):
    def test_final_approved_benefit_copy_replaces_planner_title_and_saved_user_copy_still_wins(self):
        from sku_board import jp25_render
        headline='すらりと、私らしく'
        page={'page':1,'headline':'脚長見え＆黄金比シルエット','textPolicy':'requested',
            'jp25RenderContractVersion':jp25_render.VERSION,'jp25ReferenceMode':'textDesign',
            'productIdentityContract':'White V-neck high-waist wide-leg jumpsuit.',
            'visualEnhancement':{'approvedCopy':{'headline':headline,'labels':[]},
                'companyPromptLayers':{k:'A natural full-body product photograph.' for k in jp25_render.LAYERS}}}
        page['visualEnhancement']['companyPromptLayers']['layoutAndCopy']=f'Headline "{headline}" in two compact lines.'
        prompt=backend.ai_image_jp_company_remote_authored_execution_prompt(page,'white jumpsuit',25)
        self.assertIn(headline,prompt)
        self.assertNotIn(page['headline'],prompt)
        edited=jp25_workbench.effective_page(page,{'pages':{'1':{'headline':'この言葉をそのまま'}}})
        prompt=backend.ai_image_jp_company_remote_authored_execution_prompt(edited,'white jumpsuit',25)
        self.assertIn('この言葉をそのまま',prompt)
        self.assertNotIn(headline,prompt)

    def test_internal_japanese_description_is_not_automatically_printable(self):
        point = {'title': '脚長見え', 'description':
                 '（ターゲットの悩み：お腹のたるみが気になる）\n商品特長：ハイウエスト。\nLPビジュアル提案：比較写真。'}
        self.assertEqual(backend.ai_image_jp_point_copy_labels(point), [])

    def test_new_render_contract_requires_approved_copy_before_dispatch(self):
        page = {'page': 1, 'role': '品牌首屏', 'focusSlot': 'hero', 'textPolicy': 'requested',
                'jp25RenderContractVersion': 'jp25-render-v1', 'jp25ReferenceMode': 'textDesign',
                'sourcePointIndex': 1, 'headline': '脚長見え',
                'sourcePointVerbatim': 'ターゲットの悩み：お腹。LPビジュアル提案：比較写真。',
                'visualEnhancement': {'companyPromptLayers': {
                    key: 'A white jumpsuit photograph' for key in backend.AI_IMAGE_JP_COMPANY_PROMPT_LAYER_FIELDS}}}
        with self.assertRaisesRegex(ValueError, '上图文案'):
            backend.ai_image_jp_company_remote_authored_execution_prompt(page, 'white jumpsuit', 25)

    def test_render_keeps_only_curated_copy_and_no_raw_source_or_old_modules(self):
        page = {'page': 6, 'role': '卖点4主图', 'textPolicy': 'requested',
                'jp25RenderContractVersion': 'jp25-render-v1', 'jp25ReferenceMode': 'textDesign',
                'sourcePointIndex': 4, 'sourcePointVerbatim':
                    'ターゲットの悩み：淡色。商品特長：スカート部分。LPビジュアル提案：透け防止テスト済み徽章。',
                'focusDescription': 'スカート部分には透け防止加工。',
                'copyLabels': ['ターゲットの悩み：淡色'],
                'companyModulePlan': [{'content': 'テスト済み徽章'}],
                'productIdentityContract': 'White V-neck jumpsuit with the same wide shirred waistband and trouser lining.',
                'visualEnhancement': {'approvedCopy': {'headline': '淡色も、すっきり着こなす', 'labels': []},
                    'companyPromptLayers': {key: 'One photograph of the current jumpsuit lining.'
                        for key in backend.AI_IMAGE_JP_COMPANY_PROMPT_LAYER_FIELDS}}}
        page['visualEnhancement']['companyPromptLayers']['layoutAndCopy'] = 'Place headline "淡色も、すっきり着こなす" at top.'
        prompt = backend.ai_image_jp_company_remote_authored_execution_prompt(page, 'white jumpsuit', 25)
        self.assertIn('淡色も、すっきり着こなす', prompt)
        self.assertIn('wide shirred waistband', prompt)
        for text in ('ターゲットの悩み', 'LPビジュアル提案', '商品特長', 'スカート部分', 'テスト済み'):
            self.assertNotIn(text, prompt)
        normalized = backend.normalize_ai_image_suite_plan([dict(deepcopy(page), page=n,
            focus='Lining proof', composition='One photograph', headline='淡色も、すっきり着こなす') for n in range(1, 26)])
        self.assertEqual(normalized[0].get('jp25RenderContractVersion'), 'jp25-render-v1')
        self.assertEqual(normalized[0]['visualEnhancement'].get('approvedCopy'), page['visualEnhancement']['approvedCopy'])

    def test_unapproved_words_inside_narrative_cannot_escape_the_copy_boundary(self):
        page = {'page': 1, 'jp25RenderContractVersion': 'jp25-render-v1', 'textPolicy': 'requested',
                'visualEnhancement': {'approvedCopy': {'headline': 'すっきり着こなす', 'labels': []},
                    'companyPromptLayers': {key: 'Print ターゲットの悩み on top.'
                        for key in backend.AI_IMAGE_JP_COMPANY_PROMPT_LAYER_FIELDS}}}
        with self.assertRaisesRegex(ValueError, '策划|未批准'):
            backend.ai_image_jp_company_remote_authored_execution_prompt(page, 'white jumpsuit', 25)

    def test_semantic_pass_requires_a_quote_from_the_actual_pain_narrative(self):
        page = {'page': 24, 'role': '痛点5', 'sourcePointIndex': 5,
                'jp25RenderContractVersion': 'jp25-render-v1'}
        visual = {'approvedCopy': {'headline': '朝の服選びに迷うとき', 'labels': []},
                  'companyPromptLayers': {k: 'Office and holiday outfits with a confident woman.' for k in jp25_semantic.LAYERS}}
        visual['companyPromptLayers']['layoutAndCopy'] = 'Top headline "朝の服選びに迷うとき".'
        for quote in ('', 'She hesitates in front of the wardrobe.'):
            _, report, _ = jp25_semantic.check('prompt', [page], {}, [visual], lambda _: (
                {'pages': [{'page': 24, 'sourcePointIndex': 5, 'status': 'pass', 'issues': [], 'baselineQuote': quote}]}, 1))
            self.assertEqual(report['blockedPages'], [24])
        visual['companyPromptLayers']['visualNarrative'] = 'She hesitates in front of the wardrobe. Right panel shows her calm in the finished outfit.'
        _, report, _ = jp25_semantic.check('prompt', [page], {}, [visual], lambda _: (
            {'pages': [{'page': 24, 'sourcePointIndex': 5, 'status': 'pass', 'issues': [],
                        'baselineQuote': 'She hesitates in front of the wardrobe.',
                        'coherenceChecks': coherent_checks(visual)}]}, 1))
        self.assertEqual(report['passedPages'], [24])

    def test_new_copy_still_supports_explicit_title_and_text_free_edits(self):
        page = {'page': 1, 'jp25RenderContractVersion': 'jp25-render-v1', 'textPolicy': 'requested',
                'visualEnhancement': {'approvedCopy': {'headline': '着回し自在', 'labels': ['一枚で完結']},
                    'companyPromptLayers': {k: 'One full-body photograph.' for k in jp25_semantic.LAYERS}}}
        page['visualEnhancement']['companyPromptLayers']['layoutAndCopy'] = 'Headline "着回し自在" and label "一枚で完結".'
        for edit in ({'headline': 'もう迷わない。'}, {'textFree': True}):
            updated = jp25_workbench.effective_page(page, {'pages': {'1': edit}})
            prompt = backend.ai_image_jp_company_remote_authored_execution_prompt(updated, 'White jumpsuit', 25)
            self.assertNotIn('着回し自在', prompt)
            if edit.get('textFree'): self.assertNotIn('一枚で完結', prompt)
            else: self.assertIn('もう迷わない。', prompt)

    def test_shared_neutral_geometry_is_kept_for_different_product_categories(self):
        for family, category, source, part, appearance in [
            ('apparel', 'Jumpsuit', '白い連体パンツ', 'waistband', 'Fine horizontal shirring around the same wide band'),
            ('accessory', 'Bag', '黒いバッグ', 'handle', 'The same rounded narrow handle silhouette'),
            ('home', 'Opener', '手動オープナー', 'grip', 'The same gently curved textured handle')]:
            p = jp25_product.normalize({'family': family, 'category': category, 'identity': category,
                'sourceQuote': source, 'features': [], 'designChoices': [{'part': part, 'appearance': appearance}]},
                source, [], text_design=True)
            pages = jp25_product.apply([{'page': 1}, {'page': 2}], {'_jp25ProductProfile': p})
            self.assertEqual(pages[0]['productIdentityContract'], pages[1]['productIdentityContract'])
            self.assertIn(appearance, pages[0]['productIdentityContract'])
            with self.assertRaises(ValueError):
                jp25_product.normalize({**p, 'sourceQuote': source}, source, [], text_design=False)

    def test_visual_badge_proposal_does_not_authorize_a_completed_test_claim(self):
        page = {'page': 6, 'jp25RenderContractVersion': 'jp25-render-v1',
                'sourcePointType': 'selling_point', 'sourcePointVerbatim': 'LPビジュアル提案：透け防止テスト済み徽章',
                'visualEnhancement': {'approvedCopy': {'headline': '淡色も安心', 'labels': ['透け防止テスト済み']},
                    'companyPromptLayers': {k: 'One product photograph.' for k in jp25_semantic.LAYERS}}}
        page['visualEnhancement']['companyPromptLayers']['layoutAndCopy'] = 'Print "淡色も安心" and "透け防止テスト済み".'
        with self.assertRaisesRegex(ValueError, '無依据|无依据'):
            backend.ai_image_jp_company_remote_authored_execution_prompt(page, 'White jumpsuit', 25)

    def test_product_extraction_repairs_overlong_field_without_guessing_facts(self):
        calls = []
        valid = {'category': 'Commuter bag', 'family': 'accessory', 'identity': 'Black bag',
                 'sourceQuote': '黒いバッグ', 'features': [], 'unknowns': [], 'designChoices': []}
        def invoke(messages):
            calls.append(messages)
            return ({**valid, 'identity': 'x' * 401} if len(calls) == 1 else valid), 1
        profile, elapsed = jp25_product.extract([{'page': 1, 'jp25ReferenceMode': 'textDesign'}],
            {'photographyGlobalRequirements': '黒いバッグ'}, [], invoke)
        self.assertEqual(profile['identity'], 'Black bag')
        self.assertEqual(elapsed, 2)
        self.assertIn('identity', calls[1][-1]['content'])

    def test_long_uncertainty_note_is_preserved_without_blocking_or_becoming_print_copy(self):
        note = ('The source mentions a skirt lining while the written target is a jumpsuit. '
                'The actual lining relationship and opacity testing are not confirmed; do not treat the suggested badge as evidence.')
        profile = jp25_product.normalize({'category': 'Jumpsuit', 'family': 'apparel', 'identity': 'White jumpsuit',
            'sourceQuote': '白い連体パンツ', 'features': [], 'unknowns': [note]},
            '白い連体パンツ', [], text_design=True)
        self.assertEqual(profile['unknowns'], [note])
        self.assertLess(len(jp25_product.contract(profile)), 3200)

    def test_shared_product_audit_resolves_a_legacy_category_without_losing_source(self):
        source = '白い連体パンツ。スカート部分には透け防止加工を施したペチコートが一体型。'
        profile = jp25_product.normalize({'category':'Jumpsuit','family':'apparel','identity':'White jumpsuit',
            'sourceQuote':'白い連体パンツ','features':[{'part':'lining','description':'Lining in the skirt portion',
                'basis':'brief','sourceQuote':'スカート部分には透け防止加工を施したペチコートが一体型'}]},source,[],text_design=True)
        calls=[]
        def invoke(messages):
            calls.append(messages)
            repaired=deepcopy(profile)
            repaired['features'][0]['description']='Requested integrated opacity lining designed for the trouser legs'
            return ({'status':'repair','issues':['Resolve legacy category'],'correctedProfile':repaired}
                    if len(calls)==1 else {'status':'pass','issues':[]}),1
        checked,elapsed=jp25_product.audit(profile,[{'page':1}],{'photographyGlobalRequirements':source},[],invoke)
        self.assertEqual(checked['features'][0]['sourceQuote'],profile['features'][0]['sourceQuote'])
        self.assertIn('trouser legs',jp25_product.contract(checked))
        self.assertNotIn('skirt portion',jp25_product.contract(checked))
        self.assertEqual(elapsed,2)

    def test_product_audit_preserves_corrections_when_the_model_needs_another_pass(self):
        source='白い連体パンツ'
        profile=jp25_product.normalize({'category':'Jumpsuit','family':'apparel','identity':'White jumpsuit',
            'sourceQuote':source,'features':[]},source,[],text_design=True)
        fixed=deepcopy(profile)
        fixed['designChoices']=[{'part':'leg shape','appearance':'The same wide straight leg'}]
        with self.assertRaises(jp25_product.ProductAuditPending) as error:
            jp25_product.audit(profile,[{'page':1}],{'photographyGlobalRequirements':source},[],
                lambda _: ({'status':'repair','issues':['Keep one shape'],'correctedProfile':fixed},1))
        self.assertEqual(error.exception.profile['designChoices'],fixed['designChoices'])
        checked,_=jp25_product.audit(error.exception.profile,[{'page':1}],{'photographyGlobalRequirements':source},[],
            lambda _: ({'status':'pass','issues':[]},1))
        self.assertEqual(checked['designChoices'],fixed['designChoices'])

    def test_repeated_product_audit_edits_do_not_bypass_the_final_print_gate(self):
        profile={'category':'Bag','family':'accessory','identity':'Black bag','sourceQuote':'黒いバッグ',
                 'features':[],'unknowns':[],'designChoices':[],'sellingPointIntents':[]}
        page={'page':1,'role':'品牌首屏','focusSlot':'hero','sourcePointIndex':0,'headline':'すっきり',
              'textPolicy':'requested','jp25ReferenceMode':'textDesign'}
        photo={'page':1,**{k:'A full view of the black bag' for k in jp25_creative.PHOTOGRAPHY_FIELDS},
               'hasHuman':False,'storyboard':{'pageType':'hero',**{k:'展示当前商品' for k in
                 ('conversionGoal','customerQuestion','visibleProof','emotion','readingOrder')}}}
        def model(settings,messages):
            content=messages[1]['content']
            if '[JP25 CURRENT PRODUCT EXTRACTION]' in content: payload=profile
            elif '[JP25 PRODUCT CONSISTENCY]' in content:
                payload={'status':'repair','issues':['Revise wording'],'correctedProfile':profile}
            elif '[JP25 GLOBAL PHOTOGRAPHY PLAN]' in content:
                payload={'visualBible':{'mood':'calm','lighting':'window light','palette':'#e5e8ef'},'pages':[photo]}
            elif '[JP25 SEMANTIC REVIEW]' in content:
                payload={'pages':[{'page':1,'sourcePointIndex':0,'status':'pass','issues':[]}]}
            elif '[JP25 PRINT COPY EDITOR]' in content: payload={'replacements':[]}
            else:
                payload={'pages':[{'page':1,'visualEnhancement':{'companyPromptLayers':
                    {k:'One bag photograph' for k in jp25_semantic.LAYERS}}}]}
            return json.dumps(payload,ensure_ascii=False),1
        with patch.object(backend,'invoke_ai_director_chat',side_effect=model):
            analysis,_=backend.refine_ai_director_page_visuals({'_jp25CreativePlanning':True,'_jp25QualityGate':True},
                [page],{'photographyGlobalRequirements':'黒いバッグ'},backend.AI_IMAGE_LANDING_SUITE_KEY,'JP',{})
        self.assertEqual(analysis['_jp25ProductAuditReport']['status'],'corrected')
        self.assertFalse(analysis['_creativePassStats']['companyPromptComplete'])
        self.assertEqual(analysis['_creativePassStats']['semanticBlockedPages'],[1])
        self.assertEqual(analysis['pageVisualEnhancements'],{})

    def test_styling_comparison_is_not_a_customer_pain_page(self):
        data=json.loads(jp25_semantic.messages('photography',[
            {'page':7,'role':'シーン比較','pageArchetype':'comparison','sourcePointIndex':5}],{},
            [{'scene':'Office blazer outfit versus holiday one-piece outfit'}])[1]['content'].split('\n',1)[1])
        contract=data['pages'][0]['contentContract']
        self.assertEqual(contract['pagePurpose']['pageType'],'comparison')
        self.assertFalse(contract['reviewPolicy']['requiresPainBaseline'])

    def test_copy_editor_replaces_wrong_category_and_pain_labels_consistently(self):
        pages=[{'page':6,'role':'卖点4主图'},{'page':24,'role':'痛点5'}]
        copies=[{'headline':'淡色も安心','labels':['ペチコート一体型']},
                {'headline':'朝の服選びに迷うとき','labels':['ON','OFF']}]
        candidates=[]
        for copy in copies:
            v={'approvedCopy':copy,'companyPromptLayers':{k:'One product photograph.' for k in jp25_semantic.LAYERS}}
            v['companyPromptLayers']['layoutAndCopy']='Headline '+copy['headline']+'; labels '+','.join(copy['labels'])
            candidates.append(v)
        candidates[1]['companyPromptLayers']['hardConstraints']='CONSTRAINT: preserve the same person.'
        edits=[{'page':6,'old':'ペチコート一体型','new':'裏地一体型'},
               {'page':24,'old':'ON','new':'服選びに迷う'},{'page':24,'old':'OFF','new':'一枚で支度'}]
        result,key,_,_=backend.jp25_render.review_copy(pages,{},candidates,lambda _:({'replacements':edits},1))
        self.assertIn('裏地一体型',result[0]['companyPromptLayers']['layoutAndCopy'])
        self.assertNotIn('ペチコート',json.dumps(result,ensure_ascii=False))
        self.assertEqual(result[1]['approvedCopy']['labels'],['服選びに迷う','一枚で支度'])
        self.assertEqual(result[1]['companyPromptLayers']['hardConstraints'],'CONSTRAINT: preserve the same person.')
        cached,_,_,ms=backend.jp25_render.review_copy(pages,{'_jp25PrintEditorKey':key},result,
            lambda _:self.fail('Matching corrected-copy cache must not call a model'))
        self.assertEqual(ms,0)

    def test_new_appliance_render_has_its_own_parts_without_garment_template_terms(self):
        source='ステンレス電気ケトル。取り外せる台座。'
        profile=jp25_product.normalize({'category':'Electric kettle','family':'appliance','identity':'Stainless electric kettle',
            'sourceQuote':'ステンレス電気ケトル','features':[{'part':'base','description':'Detachable base',
                'basis':'brief','sourceQuote':'取り外せる台座'}]},source,[],text_design=True)
        page=jp25_product.apply([{'page':1}],{'_jp25ProductProfile':profile,'_jp25RenderContractRequired':True})[0]
        page['visualEnhancement']={'approvedCopy':{'headline':'毎日の使いやすさ','labels':[]},
            'companyPromptLayers':{k:'A kettle standing on its detachable base in a Japanese kitchen.' for k in jp25_semantic.LAYERS}}
        page['visualEnhancement']['companyPromptLayers']['layoutAndCopy']='Headline "毎日の使いやすさ" at top.'
        prompt=backend.ai_image_jp_company_remote_authored_execution_prompt(page,'Stainless kettle',25)
        self.assertIn('Detachable base',prompt)
        for term in ('waistband','sleeve','neckline','jumpsuit','trouser'):
            self.assertNotIn(term,prompt)


if __name__ == '__main__':
    unittest.main()
