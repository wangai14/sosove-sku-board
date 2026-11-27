from copy import deepcopy
import json
import unittest

from sku_board import robot_source_scope as scope
from sku_board import design_robot as robot
from sku_board.tests import test_design_robot as fixtures


def state():
    return {'mainCount':2,'detailCount':1,'totalCount':3,'requirements':'保留原商品和人物，设计整套',
        'references':[{'index':i,'role':'auto'} for i in range(1,5)],
        'analysis':{'summary':'ALL_SKU_SUMMARY','facts':['原图1纯黑款面料','原图2格纹款背面'],
            'unknowns':['无可读洗护标签'],'categoryDiagnosis':'ALL_SKU_DIAGNOSIS',
            'productCategory':'dress','images':[
                {'index':1,'role':'usage','observations':['SOLID_ONLY black skirt'],'textInventory':[]},
                {'index':2,'role':'usage','observations':['CHECK_ONLY back view'],'textInventory':[]},
                {'index':3,'role':'person','observations':['face only, pink outfit is not authority'],'textInventory':[]},
                {'index':4,'role':'styleset','observations':['LAYOUT_ONLY'],'textInventory':[]}],
            'skuVariants':[{'id':'solid','name':'纯黑','status':'observed','sourceIndexes':[1],'trim':'plain'},
                {'id':'check','name':'格纹','status':'observed','sourceIndexes':[2],'trim':'windowpane'},
                {'id':'unknown','name':'未确认','status':'unconfirmed','sourceIndexes':[],'trim':''}]}}


class SourceScopeTests(unittest.TestCase):
    def test_selection_rejects_missing_duplicate_and_unconfirmed_without_guessing(self):
        s=state();before=deepcopy(s)
        self.assertIsNone(scope.select(s))
        raw={'pages':[{'page':n,'variantIds':['check']} for n in range(1,4)]}
        plan=scope.select(s,raw)
        self.assertEqual(plan['2'],['check'])
        for bad in ({'pages':raw['pages'][:2]}, {'pages':raw['pages']+[raw['pages'][0]]},
                    {'pages':[{'page':n,'variantIds':['unknown']} for n in range(1,4)]}):
            with self.subTest(bad=bad),self.assertRaises(ValueError):scope.select(s,bad)
        self.assertEqual(s,before)

    def test_single_observed_sku_auto_selects_and_batches_never_mix_scopes(self):
        s=state();s['analysis']['skuVariants']=s['analysis']['skuVariants'][1:2]
        self.assertEqual(scope.select(s),{'1':['check'],'2':['check'],'3':['check']})
        progress={'sourceSelections':{'1':['solid'],'2':['check'],'3':['check']}}
        self.assertEqual(scope.batch(progress,[1,2,3]),[1])
        self.assertEqual(scope.batch(progress,[2,3]),[2,3])

    def test_scoped_context_excludes_other_color_facts_and_aliases_product_first(self):
        s=state();before=deepcopy(s)
        progress={'sourceSelections':{'1':['check']},'pages':{}}
        c,mapping=scope.writing_context(s,progress,[1],{'analysis':s['analysis'],
            'referenceRoles':[{'sourceIndex':1}], 'detailDesignPolicy':{'sourceAuthority':[1]},
            'priorTurns':[{'text':'ALL_SKU_TURN'}],'designBriefInsights':{'text':'ALL_SKU_REPORT'},
            'instruction':'Keep complete creative briefs.'})
        encoded=json.dumps(c)
        self.assertNotIn('SOLID_ONLY',encoded);self.assertNotIn('ALL_SKU_SUMMARY',encoded)
        self.assertNotIn('ALL_SKU_REPORT',encoded);self.assertNotIn('ALL_SKU_TURN',encoded)
        self.assertIn('CHECK_ONLY',encoded)
        self.assertEqual(mapping,{1:2,2:3,3:4})
        self.assertEqual(c['analysis']['skuVariants'][0]['sourceIndexes'],[1])
        self.assertEqual(c['referenceRoles'][0]['sourceIndex'],1)
        self.assertEqual(c['sourceBindingGuide']['skuSources'][0]['allowedLocalImages'],[1])
        self.assertEqual(s,before)

    def test_decoding_restores_original_ids_but_exact_copy_and_page_numbers_stay_data(self):
        raw={'pages':[{'page':2,'variantIds':['check'],'evidence':'原图1可见格纹背面',
             'sellingPoints':['Image 1 back seam'],'headline':'図1を確認','labels':['Image 1'],
             'composition':{'headlineLines':['図1を確認']},
             'visualMechanism':{'demonstration':'Image 1 skirt','avoid':['Do not use Image 9']}}]}
        before=deepcopy(raw)
        result=scope.decode(raw,{1:2},['check'],first_header=False)
        row=result['pages'][0]
        self.assertEqual(row['page'],2);self.assertEqual(row['headline'],'図1を確認')
        self.assertEqual(row['labels'],['Image 1'])
        self.assertIn('Image 2',row['evidence']);self.assertIn('Image 2',row['sellingPoints'][0])
        self.assertNotIn('Image 9',row['visualMechanism']['avoid'][0])
        self.assertEqual(raw,before)
        raw['pages'][0]['evidence']='原图9可见格纹'
        with self.assertRaises(ValueError):scope.decode(raw,{1:2},['check'],first_header=False)
        raw['pages'][0]['variantIds']=['solid']
        with self.assertRaises(ValueError):scope.decode(raw,{1:2},['check'],first_header=False)
        raw['pages'][0]['variantIds']=['check',1]
        with self.assertRaises(ValueError):scope.decode(raw,{1:2},['check'],first_header=False)
        # Lineup page: echoing only part of the saved selection restores the full saved scope.
        raw['pages'][0]['evidence']='Image 1 可见格纹';raw['pages'][0]['variantIds']=['check']
        lineup=scope.decode(raw,{1:2},['check','solid'],first_header=False)['pages'][0]
        self.assertEqual(lineup['variantIds'],['check','solid'])
        for bad in (['check','other'],['check','check']):
            raw['pages'][0]['variantIds']=bad
            with self.assertRaises(ValueError):scope.decode(raw,{1:2},['check','solid'],first_header=False)

    def test_color_lineup_keeps_both_confirmed_sources_without_forcing_other_pages(self):
        s=state();selected=scope.select(s,{'pages':[{'page':1,'variantIds':['solid']},
            {'page':2,'variantIds':['check']},{'page':3,'variantIds':['solid','check']}]})
        c,mapping=scope.writing_context(s,{'sourceSelections':selected},[3],{})
        self.assertEqual(c['sourceScope']['selectedVariantIds'],['check','solid'])
        self.assertEqual(mapping,{1:1,2:2,3:3,4:4})
        self.assertEqual(len(c['sourceBindingGuide']['skuSources']),2)
        self.assertEqual(selected['1'],['solid'])

    def test_context_renumbers_adopted_style_and_drops_other_page_garment_reports(self):
        c,_=scope.writing_context(state(),{'sourceSelections':{'1':['check']},'errors':{'1':'字段scene 引用Image 7'}},[1],{
            'adoptedGlobalStyle':{'person':'Person from Image 3'},
            'pageIndex':[{'page':2,'scene':'SOLID_ONLY'}],'recentDiagnosis':[{'text':'SOLID_ONLY'}]})
        self.assertEqual(c['adoptedGlobalStyle']['person'],'Person from Image 2')
        self.assertNotIn('SOLID_ONLY',json.dumps(c));self.assertNotIn('Image 7',json.dumps(c))
        self.assertIn('scene',c['previousValidationErrors']['1'])


class SourceScopeWorkflowTests(unittest.TestCase):
    setUp=fixtures.DesignRobotTests.setUp
    invoke=fixtures.DesignRobotTests.invoke
    turn=fixtures.DesignRobotTests.turn

    def scoped_fixture(self,roles=('product','usage','person','styleset')):
        images=[(f'{i}.png',f'original{i}'.encode(),'image/png') for i in range(1,len(roles)+1)]
        self.project=robot.create(self.store,self.actor,{'requestId':'scope-fixture','mainCount':2,'detailCount':1},images)
        s=robot.load(self.store,self.actor,self.project['sessionId']);a=fixtures.analysis()
        a['images']=[{**deepcopy(a['images'][0]),'index':i,'role':role,'observations':[f'SOURCE_{i}_ONLY']}
                     for i,role in enumerate(roles,1)]
        a['skuVariants']=[{'id':'solid','name':'纯黑','status':'observed','sourceIndexes':[1],'trim':'纯色'},
                          {'id':'check','name':'格纹','status':'observed','sourceIndexes':[2],'trim':'格纹'}]
        s['analysis']=robot.clean_analysis(a,s);robot.save(self.store,self.actor,s)
        return s

    def test_single_back_view_sku_avoids_selection_call_and_role_promotions(self):
        s=self.scoped_fixture();s['analysis']['skuVariants']=s['analysis']['skuVariants'][1:]
        s['analysis']['images'][1]['observations']=['格纹裙背面；未见正面与洗护标签']
        robot.save(self.store,self.actor,s);contexts=[]
        def answer(settings,messages):
            c=json.loads(messages[1]['content'][0]['text']);contexts.append(c)
            self.assertEqual(c['tool'],'plan_storyboard')
            self.assertEqual(c['sourceScope']['selectedVariantIds'],['check'])
            self.assertNotIn('SOURCE_1_ONLY',json.dumps(c))
            b=fixtures.board()
            for p in b['pages']:p.update(variantIds=['check'],evidence='Image 1 格纹裙背面',sellingPoints=['背面可见格纹'])
            return json.dumps(b),1
        self.engine.invoke_ai_director_chat.side_effect=answer
        self.project=self.turn('plan_storyboard',numbers=[],request='single-back')
        final=self.turn('write_page_prompts',numbers=[1,2,3],request='compile-back')
        self.assertEqual(len(contexts),1)
        for p in final['pages']:
            products=[r['sourceIndex'] for r in p['referenceRoles'] if r['role'] in {'product','detail','usage'}]
            self.assertEqual(products,[2])
            self.assertEqual(p['designContract']['sellingPoints'],['背面可见格纹'])
        self.engine.start_ai_image_job.assert_not_called()

    def test_invalid_local_alias_preserves_good_siblings_and_saved_selection_on_retry(self):
        self.scoped_fixture();contexts=[];bad=True
        def answer(settings,messages):
            c=json.loads(messages[1]['content'][0]['text']);contexts.append(c)
            if c['tool']=='select_page_sources':return json.dumps({'pages':[{'page':n,'variantIds':['check']} for n in range(1,4)]}),1
            b=fixtures.board();b['pages']=[p for p in b['pages'] if p['page'] in c['pageNumbers']]
            for p in b['pages']:
                p.update(variantIds=['check'],evidence='Image 1 visible back',sellingPoints=['格纹裙背面'])
                if bad and p['page']==2:p['evidence']='Image 99 missing source'
            return json.dumps(b),1
        self.engine.invoke_ai_director_chat.side_effect=answer
        with self.assertRaisesRegex(ValueError,'待补页 2'):
            self.turn('plan_storyboard',numbers=[],request='retry-scope')
        before=robot.load(self.store,self.actor,self.project['sessionId'])
        saved=deepcopy(before['storyboardProgress']['pages'])
        self.assertEqual(set(saved),{'1','3'})
        self.assertNotIn('2',before['storyboardProgress'].get('invalidDrafts',{}))
        self.assertEqual(before['storyboardProgress']['invalidLocalDrafts']['2']['localToOriginal']['1'],2)
        bad=False;result=self.turn('plan_storyboard',numbers=[],request='retry-scope')
        self.assertEqual(contexts[-1]['pageNumbers'],[2])
        self.assertEqual(sum(c['tool']=='select_page_sources' for c in contexts),1)
        for n in (1,3):self.assertEqual(result['blueprint']['pages'][n-1],saved[str(n)])
        self.engine.start_ai_image_job.assert_not_called()

    def test_legacy_project_keeps_global_numbered_planning_and_does_not_opt_in_on_read(self):
        s=self.scoped_fixture();s.pop('sourceScopePolicyVersion');robot.save(self.store,self.actor,s)
        before=deepcopy(robot.load(self.store,self.actor,self.project['sessionId']))
        robot.read(self.store,self.actor,self.project['sessionId'])
        self.assertEqual(before,robot.load(self.store,self.actor,self.project['sessionId']))
        b=fixtures.board()
        for p in b['pages']:p.update(variantIds=['check'],evidence='Image 2 actual back',sellingPoints=['格纹背面'])
        self.answers=[b];result=self.turn('plan_storyboard',numbers=[],request='legacy-scope')
        self.assertNotIn('sourceScopeVersion',result['blueprint'])
        self.assertEqual(self.engine.invoke_ai_director_chat.call_count,1)
        self.assertIn('Image 2',result['blueprint']['pages'][0]['evidence'])

    def test_old_pending_checkpoint_is_not_silently_upgraded_even_on_marked_project(self):
        s=self.scoped_fixture();b=fixtures.board()
        for p in b['pages']:p.update(variantIds=['check'],evidence='Image 2 garment back',sellingPoints=['格纹背面'])
        cleaned=robot.clean_board(b,s,[1,2,3])
        s['storyboardProgress']={'schemaVersion':robot.PLAN_VERSION,'requestId':'old-pending',
            'header':{k:v for k,v in cleaned.items() if k!='pages'},'pages':{'1':cleaned['pages'][0]},'errors':{}}
        robot.save(self.store,self.actor,s);original=deepcopy(cleaned['pages'][0])
        self.answers=[{'pages':b['pages'][1:]}]
        result=self.turn('plan_storyboard',numbers=[],request='old-pending')
        self.assertEqual(result['blueprint']['pages'][0],original)
        self.assertNotIn('sourceScopeVersion',result['blueprint'])
        c=json.loads(self.engine.invoke_ai_director_chat.call_args.args[1][1]['content'][0]['text'])
        self.assertNotIn('sourceScope',c)

    def test_changed_source_analysis_does_not_reuse_a_stale_saved_selection(self):
        s=self.scoped_fixture();s['analysis']['skuVariants']=s['analysis']['skuVariants'][1:]
        robot.save(self.store,self.actor,s)
        b=fixtures.board()
        for p in b['pages']:p.update(variantIds=['check'],evidence='Image 1 back',sellingPoints=['格纹背面'])
        b['pages'][1]['evidence']='Image 99 unavailable'
        self.answers=[b]
        with self.assertRaisesRegex(ValueError,'待补页 2'):
            self.turn('plan_storyboard',numbers=[],request='changed-analysis')
        changed=robot.load(self.store,self.actor,self.project['sessionId'])
        saved=deepcopy(changed['storyboardProgress'])
        changed['analysis']['images'][1]['observations'].append('新增观察，原策划输入已变化')
        robot.save(self.store,self.actor,changed);self.engine.invoke_ai_director_chat.reset_mock()
        with self.assertRaisesRegex(ValueError,'商品分析或原图用途已更新'):
            self.turn('plan_storyboard',numbers=[],request='changed-analysis')
        self.engine.invoke_ai_director_chat.assert_not_called()
        after=robot.load(self.store,self.actor,self.project['sessionId'])
        self.assertEqual(after['storyboardProgress'],saved)

    def test_25_page_four_color_new_product_preserves_scope_across_bounded_batches(self):
        roles=['product']*4+['person','styleset'];images=[(f'{i}.png',str(i).encode(),'image/png') for i in range(1,7)]
        self.project=robot.create(self.store,self.actor,{'requestId':'25-scope','mainCount':10,'detailCount':15},images)
        s=robot.load(self.store,self.actor,self.project['sessionId']);a=fixtures.analysis()
        a['images']=[{**deepcopy(a['images'][0]),'index':i,'role':r,'observations':[f'COLOR_{i}_ONLY']}
                     for i,r in enumerate(roles,1)]
        a['skuVariants']=[{'id':f'color{i}','name':f'色{i}','status':'observed','sourceIndexes':[i],'trim':'原图可见'} for i in range(1,5)]
        s['analysis']=robot.clean_analysis(a,s);robot.save(self.store,self.actor,s)
        contexts=[]
        def answer(settings,messages):
            c=json.loads(messages[1]['content'][0]['text']);contexts.append(c)
            if c['tool']=='select_page_sources':return json.dumps({'pages':[{'page':n,'variantIds':[f'color{(n-1)%4+1}']} for n in range(1,26)]}),1
            self.assertLessEqual(len(c['pageNumbers']),4)
            ids=c['sourceScope']['selectedVariantIds'];color=int(ids[0][-1])
            for i in range(1,5):self.assertEqual(f'COLOR_{i}_ONLY' in json.dumps(c),i==color)
            b=fixtures.board(25);b['pages']=[p for p in b['pages'] if p['page'] in c['pageNumbers']]
            for p in b['pages']:p.update(variantIds=ids,evidence='Image 1 actual garment',sellingPoints=['商品可见轮廓'])
            return json.dumps(b),1
        self.engine.invoke_ai_director_chat.side_effect=answer
        result=self.turn('plan_storyboard',numbers=[],request='whole-25')
        self.assertEqual(len(result['blueprint']['pages']),25)
        for p in result['blueprint']['pages']:
            original=(p['page']-1)%4+1
            self.assertEqual(p['variantIds'],[f'color{original}']);self.assertIn(f'Image {original}',p['evidence'])
        self.assertEqual(sum(c['tool']=='select_page_sources' for c in contexts),1)
        self.assertEqual(sum(c['tool']=='plan_storyboard' for c in contexts),8)
        self.assertFalse(result['pages']);self.assertFalse(robot.load(self.store,self.actor,self.project['sessionId'])['renders'])
        self.engine.start_ai_image_job.assert_not_called()

    def test_new_multi_sku_plans_are_selected_then_locally_scoped_and_restored(self):
        self.images=[('solid.png',b'original solid','image/png'),('check.png',b'original check','image/png')]
        self.project=robot.create(self.store,self.actor,{'requestId':'scoped','mainCount':2,'detailCount':1},self.images)
        a=fixtures.analysis();a.update(images=[{**fixtures.analysis()['images'][0],**r} for r in state()['analysis']['images'][:2]],skuVariants=state()['analysis']['skuVariants'][:2])
        contexts=[]
        def answer(settings,messages):
            c=json.loads(messages[1]['content'][0]['text']);contexts.append(c)
            if c['tool']=='analyze_images':return json.dumps(a),1
            if c['tool']=='select_page_sources':return json.dumps({'pages':[{'page':1,'variantIds':['check']},{'page':2,'variantIds':['solid']},{'page':3,'variantIds':['check']}]}),1
            self.assertIn('sourceScope',c)
            ids=c['sourceScope']['selectedVariantIds']
            b=fixtures.board();b['pages']=[p for p in b['pages'] if p['page'] in c['pageNumbers']]
            for row in b['pages']:row.update(variantIds=ids,evidence='Image 1 visible garment',sellingPoints=['可见拼接轮廓'])
            return json.dumps(b),1
        self.engine.invoke_ai_director_chat.side_effect=answer
        result=self.turn('plan_storyboard',numbers=[],request='scope-plan')
        writing=[c for c in contexts if c['tool']=='plan_storyboard']
        self.assertEqual([c['pageNumbers'] for c in writing],[[1,3],[2]])
        self.assertNotIn('SOLID_ONLY',json.dumps(writing[0]));self.assertNotIn('CHECK_ONLY',json.dumps(writing[1]))
        self.assertEqual(result['blueprint']['sourceScopeVersion'],scope.VERSION)
        self.assertIn('Image 2',result['blueprint']['pages'][0]['evidence'])
        self.assertEqual(result['blueprint']['sourceSelections'],{'1':['check'],'2':['solid'],'3':['check']})
        self.assertEqual(sum(c['tool']=='select_page_sources' for c in contexts),1)
        self.engine.start_ai_image_job.assert_not_called()
        # First final prompts are a local compilation of these saved creative
        # briefs, not a second AI pass re-authoring garment facts or image IDs.
        self.project=result;calls=len(contexts)
        final=self.turn('write_page_prompts',numbers=[1,2,3],request='scope-compile')
        self.assertEqual(len(contexts),calls)
        self.assertEqual(len(final['pages']),3)
        for p in final['pages']:
            expected=2 if p['page'] in (1,3) else 1
            products=[r['sourceIndex'] for r in p['referenceRoles'] if r['role'] in {'product','detail','usage'}]
            self.assertEqual(products,[expected])
            self.assertIn(p['headline'],p['resolvedPrompt'])
            self.assertEqual(p['planSource'],'saved-creative-plan')
        self.assertFalse(final['accepted']);self.engine.start_ai_image_job.assert_not_called()


if __name__=='__main__':unittest.main()
