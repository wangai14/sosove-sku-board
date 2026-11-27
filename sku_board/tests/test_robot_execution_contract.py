from copy import deepcopy
import unittest
from sku_board import robot_design_contract as contract, robot_detail_policy as policy, design_robot as robot
from sku_board.tests import test_design_robot as fixtures


class ExecutionContractTests(unittest.TestCase):
    def state(self):
        images=[{**deepcopy(fixtures.analysis()['images'][0]),'index':i,'role':role} for i,role in [(1,'product'),(2,'detail'),(3,'usage'),(4,'person'),(5,'person')]]
        return {'mainCount':20,'detailCount':14,'totalCount':34,'requirements':'通勤服装','analysis':{
            **fixtures.analysis(),'images':images,'productCategory':'pants','skuVariants':[
            {'id':'beige','name':'浅米色','status':'observed','sourceIndexes':[1,2],'trim':'黑腰边'},
            {'id':'black','name':'黑色','status':'observed','sourceIndexes':[3],'trim':'浅色腰边'},
            {'id':'brown','name':'棕色待确认','status':'pending','sourceIndexes':[],'trim':''}]},
            'references':[{'index':i,'role':'auto'} for i in range(1,6)]}

    def test_copy_hierarchy_is_exact_and_white_pages_remain_text_free(self):
        raw={'subtitle':'毎日に、きれいなライン。','sellingModules':[{'title':'配色のアクセント','description':'腰まわりに重ね着のような表情を。','icon':'seam'}]}
        copy=contract.clean_copy(raw,'editorial')
        self.assertIn('腰まわりに重ね着のような表情を。',contract.printed_copy({**copy,'headline':'主役の一本','labels':[]}))
        with self.assertRaises(ValueError):contract.clean_copy(raw,'white')
        self.assertEqual(contract.clean_copy({},'editorial'),{'subtitle':'','sellingModules':[]})

    def test_top_dress_outerwear_profiles_do_not_force_trouser_parts(self):
        for category,feature in [('top','领口'),('dress','裙摆'),('outerwear','门襟'),('skirt','裙摆')]:
            state=self.state();state['analysis']['productCategory']=category
            chapters=' '.join(s['name']+' '+s['guide'] for s in policy.detail_slots(state))
            self.assertIn(feature,chapters);self.assertNotIn('裤脚',chapters);self.assertNotIn('选裤',chapters)
        state=self.state();state['analysis']['productCategory']='other'
        self.assertNotIn('裤脚',' '.join(s['name'] for s in policy.detail_slots(state)))

    def test_sku_sources_must_be_garment_authority_and_pending_is_not_selectable(self):
        state=self.state();analysis=state['analysis']
        bad=deepcopy(analysis);bad['skuVariants'][0]['sourceIndexes']=[4]
        with self.assertRaisesRegex(ValueError,'SKU'):contract.clean_variants(bad['skuVariants'],analysis['images'])
        with self.assertRaisesRegex(ValueError,'待确认'):contract.selected_variants(state,{'variantIds':['brown']})
        with self.assertRaisesRegex(ValueError,'SKU'):contract.selected_variants(state,{'variantIds':['invented']})

    def test_black_page_uses_black_usage_authority_not_global_beige_anchor(self):
        state=self.state();row={**fixtures.page(1),'kind':'editorial','variantIds':['black']}
        row['imagePrompt']='Create the exact trousers from Image 3, with the woman from Image 4. Print 自然な一着 日常に.'
        refs,prompt=policy.compile_references(state,row,{'productReferenceIndexes':[3],'personReferenceIndex':4})
        self.assertEqual(refs[0]['sourceIndex'],3)
        self.assertNotIn(1,[r['sourceIndex'] for r in refs]);self.assertIn('trousers from Image 1',prompt)
        with self.assertRaisesRegex(ValueError,'配色'):policy.compile_references(state,row,{'productReferenceIndexes':[1,3]})

    def test_wrong_sku_evidence_is_caught_before_prompt_compilation(self):
        state=self.state()
        with self.assertRaisesRegex(ValueError,'配色冲突'):
            policy.validate_plan_sources(state,{'variantIds':['black'],'evidence':'Image 1 waist','sellingPoints':[]})
        policy.validate_plan_sources(state,{'variantIds':['black'],'evidence':'Image 3 actual black garment','sellingPoints':[]})

    def test_multicolor_sources_and_render_contract_indexes_remain_consistent(self):
        state=self.state();row={**fixtures.page(1),'kind':'editorial','hasHuman':False,'variantIds':['beige','black']}
        refs,_=policy.compile_references(state,row,{'productReferenceIndexes':[1]})
        self.assertIn(3,[r['sourceIndex'] for r in refs])
        mapped=policy.renderer_contract({'identityContract':{'originalSourceIndex':4},'variantContract':[state['analysis']['skuVariants'][1]]},
            [{'index':1,'sourceIndex':3,'role':'usage'},{'index':2,'sourceIndex':4,'role':'person'}])
        self.assertEqual(mapped['identityContract']['rendererImageIndex'],2)
        self.assertEqual(mapped['variantContract'][0]['rendererImageIndexes'],[1])
        with self.assertRaisesRegex(ValueError,'颜色数量'):policy.validate_claims(state,{'headline':'4色から選べる','labels':[]})

    def test_single_identity_anchor_is_consistent_across_pages(self):
        state=self.state();row={**fixtures.page(1),'kind':'editorial'}
        with self.assertRaisesRegex(ValueError,'人物'):policy.compile_references(state,row,{'personReferenceIndex':5})
        self.assertEqual(contract.identity_anchor(state),4)

    def test_layout_contract_is_explicit_and_varied(self):
        state=self.state();families=set()
        for n in range(21,35):
            layout=contract.layout_contract(state,{'page':n,'kind':'editorial'})
            self.assertTrue(layout['readingOrder']);self.assertIn('copyArea',layout)
            families.add(layout['family'])
        self.assertGreaterEqual(len(families),5)
        self.assertEqual(contract.layout_contract(state,{'page':18,'kind':'white'})['family'],'product_only')


class ExecutionIntegrationTests(fixtures.DesignRobotTests):
    def test_rich_copy_survives_locked_board_and_exact_prompt_validation(self):
        b=fixtures.board();b['pages'][0].update(subtitle='毎日を、心地よく。',sellingModules=[{'title':'丸い襟もと','description':'顔まわりにやわらかな印象を。','icon':'collar'}])
        raw=fixtures.page(1);raw['imagePrompt']+=' Exact subtitle 毎日を、心地よく。 Module 丸い襟もと 顔まわりにやわらかな印象を。'
        self.answers=[fixtures.analysis(),b,{'pages':[raw]}]
        result=self.turn(numbers=[1]);p=result['pages'][0]
        self.assertEqual(p['subtitle'],b['pages'][0]['subtitle']);self.assertIn(p['sellingModules'][0]['description'],p['resolvedPrompt'])
        self.assertIn('layoutContract',p['designContract']);self.engine.start_ai_image_job.assert_not_called()

    def test_missing_duplicate_module_prose_uses_saved_plan_copy_in_final_prompt(self):
        b=fixtures.board();b['pages'][0]['sellingModules']=[{'title':'丸い襟もと','description':'顔まわりにやわらかな印象を。','icon':''}]
        self.answers=[fixtures.analysis(),b,{'pages':[fixtures.page(1)]}]
        saved=self.turn(numbers=[1])
        self.assertTrue(saved['blueprint'])
        self.assertIn('Module: 丸い襟もと — 顔まわりにやわらかな印象を。',saved['pages'][0]['resolvedPrompt'])
        self.assertTrue(saved['pages'][0]['draftDiagnostics'])

    def test_black_variant_actual_render_ticket_uses_black_original_only(self):
        from sku_board import prompt_agent
        self.images=[('beige.png',b'beige','image/png'),('detail.png',b'detail-beige','image/png'),('black.png',b'black','image/png'),('face.png',b'face','image/png')]
        self.project=robot.create(self.store,self.actor,{'requestId':'black-only','mainCount':2,'detailCount':1,
            'referenceBindings':[{'index':1,'role':'product'},{'index':2,'role':'detail'},{'index':3,'role':'usage'},{'index':4,'role':'person'}]},self.images)
        a=fixtures.analysis();a['images']=[{**deepcopy(a['images'][0]),'index':i,'role':r} for i,r in [(1,'product'),(2,'detail'),(3,'usage'),(4,'person')]]
        a['skuVariants']=[{'id':'beige','name':'浅米色','status':'observed','sourceIndexes':[1,2],'trim':'黑腰边'},
            {'id':'black','name':'黑色','status':'observed','sourceIndexes':[3],'trim':'浅腰边'}]
        b=fixtures.board()
        # New projects select the SKU first, then write with local aliases:
        # local Image 1 is original black source 3, local Image 2 is identity 4.
        for row in b['pages']:row.update(variantIds=['black'],sellingPoints=['Image 1可见黑色商品结构'],evidence='Image 1实物依据')
        selections={'pages':[{'page':n,'variantIds':['black']} for n in range(1,4)]}
        self.answers=[a,selections,b]
        result=self.turn(numbers=[1]);row=result['pages'][0]
        q={'sessionId':result['sessionId'],'page':1,'specHash':row['specHash'],'requestId':'black-render'}
        robot.accept(self.store,self.actor,q);robot.render(self.engine,self.store,self.actor,q)
        _,fields,_,files=self.engine.start_ai_image_job.call_args.args
        uploads=[(f.filename,f.file.read(),'image/png') for f in files.values()]
        self.assertEqual([u[1] for u in uploads],[b'black',b'face'])
        self.assertIn('Garment authority: Image 1.',row['resolvedPrompt'])
        self.assertIn('Identity reference: Image 2',row['resolvedPrompt'])
        prompt_agent.verify_ticket(self.store,self.actor,fields,row['resolvedPrompt'],uploads)


if __name__=='__main__':unittest.main()
