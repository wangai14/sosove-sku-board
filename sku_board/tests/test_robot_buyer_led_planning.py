from copy import deepcopy
import json
import unittest

from sku_board import design_robot as robot, robot_creative_planning as creative
from sku_board import robot_visual_rhythm as rhythm, robot_design_contract as contract
from sku_board import robot_prompt_compiler as compiler
from sku_board.tests import test_robot_prompt_optimization as prompt_fixtures
from sku_board.tests import test_design_robot as fixtures


class BuyerLedPolicyTests(unittest.TestCase):
    def test_advisory_matrix_exposes_real_copy_density_and_repeat_axes_without_rewriting(self):
        rows=[{'page':n,'title':'腰线与垂感','kind':'editorial','scene':'公寓客厅窗边浅灰墙面',
               'shot':'平视全身','action':'站立','layoutFamily':'single_scene',
               'composition':{'crop':'从头到鞋底完整全身','textZone':'左上方留白'},
               'sellingModules':[{'title':'结构','description':'说明','icon':'line'}]} for n in range(1,9)]
        board={'pages':rows+[{'page':9,'kind':'white'}]};before=deepcopy(board)
        report=creative.review(board)
        self.assertFalse(report['blocking']);self.assertEqual(board,before)
        self.assertEqual(len(report['pageMatrix']),9)
        first=report['pageMatrix'][0]
        self.assertEqual((first['environmentGroup'],first['cropGroup'],first['textSide']),('home','full','left'))
        self.assertEqual((first['moduleCount'],first['iconCount']),(1,1))
        self.assertTrue(report['pageMatrix'][-1]['platformException'])
        codes={r['code'] for r in report['warnings']}
        self.assertTrue({'environment_reuse','text_position_bias','icon_dependency'}<=codes)
        self.assertTrue(all(9 not in r['pages'] for r in report['warnings']))

    def test_varied_saved_choices_and_zero_icons_are_valid_without_a_forced_quota(self):
        rows=[]
        for n,scene,zone,family in [(1,'街道户外','左上','single_scene'),(2,'咖啡馆','右上','matched_compare'),(3,'书房','中央','locator_macro'),
                             (4,'摄影棚','底部','single_detail'),(5,'画廊','右侧','story_strip'),(6,'办公楼','左下','hero_split')]:
            rows.append({'page':n,'scene':scene,'layoutFamily':family,
                         'composition':{'textZone':zone},'sellingModules':[]})
        review=creative.review({'pages':rows})
        self.assertEqual(review['warnings'],[])
        singles=creative.review({'pages':[{**r,'layoutFamily':'single_scene'} for r in rows]})
        self.assertEqual([w['code'] for w in singles['warnings']],['single_frame_bias'])
        self.assertFalse(singles['blocking'])
        self.assertTrue(all(p['iconCount']==0 for p in review['pageMatrix']))
        self.assertEqual(creative.planning_context(self.state(),{'mode':'legacy'}),{})
        self.assertFalse(review['blocking'])

    def test_warm_neutral_background_synonyms_count_but_garment_color_alone_does_not(self):
        scenes=['暖白墙面','浅暖灰影棚背景','浅米白极简空间','暖米灰摄影棚','奶油白背景','off-white studio']
        report=creative.review({'pages':[{'page':i,'scene':v} for i,v in enumerate(scenes,1)]})
        self.assertIn('background_bias',{w['code'] for w in report['warnings']})
        report=creative.review({'pages':[{'page':i,'scene':'街头行走，模特身穿米白色连衣裙'} for i in range(1,7)]})
        self.assertNotIn('background_bias',{w['code'] for w in report['warnings']})

    def state(self):
        return {'totalCount':25,'mainCount':10,'detailCount':15,'requirements':'按商品卖点设计，不限制房间',
                'analysis':fixtures.analysis(),'sourceSlots':[]}

    def test_new_policy_does_not_assign_a_room_layout_action_or_crop_by_page_number(self):
        s=self.state();snap=creative.snapshot(s,rhythm.VERSION)
        self.assertEqual(snap,creative.snapshot(s,rhythm.VERSION))
        self.assertEqual(len(snap['pages']),25)
        for row in snap['pages']:
            for fixed in ('layoutFamily','environment','action','crop','textPlacement','backgroundTreatment'):
                self.assertNotIn(fixed,row)
        self.assertEqual(snap['mode'],creative.VERSION)

    def test_white_slot_is_the_only_preassigned_visual_exception(self):
        s=self.state();s['sourceSlots']=[{'page':1,'kind':'white'},{'page':3,'kind':'comparison','name':'旧版默认对比图'}]
        snap=creative.snapshot(s,rhythm.VERSION)
        self.assertEqual(snap['pages'][0]['layoutFamily'],'product_only')
        self.assertNotIn('layoutFamily',snap['pages'][2])
        context=creative.planning_context(s,snap)
        self.assertEqual(context['detailDesignPolicy']['detailChapters'],[])
        self.assertTrue(all(r.get('kind') in {'white','editorial'} for r in context['sourceSlots']))

    def test_binding_uses_actual_director_scene_and_copy_not_rotating_defaults(self):
        s=self.state();s['visualRhythmSnapshot']=creative.snapshot(s,rhythm.VERSION)
        row={**fixtures.board()['pages'][0],'layoutFamily':'single_scene','scene':'街角雨棚下收起透明伞，裙摆自然垂落。',
             'composition':{'crop':'头到鞋底','textZone':'上方左侧留白'},'action':'收伞','effects':'无'}
        before=deepcopy(row);direction=creative.bind(s,row)
        self.assertEqual(direction['environment'],row['scene'])
        self.assertEqual(direction['textPlacement'],'上方左侧留白')
        self.assertEqual(direction['action'],'收伞')
        self.assertEqual(direction['layoutFamily'],'single_scene')
        self.assertEqual(row,before)
        self.assertIn('single_scene',contract.context(s)['layoutFamilies'])
        self.assertEqual(contract.layout_contract(s,row)['family'],'single_scene')

    def test_review_warns_about_background_and_panel_bias_without_mutation_or_gating(self):
        b=fixtures.board();b['pages']=[{**deepcopy(b['pages'][0]),'page':n,'scene':'明亮浅米灰墙面与木质靠椅',
             'layoutFamily':'story_strip','hasHuman':True} for n in range(1,11)]
        before=deepcopy(b);review=creative.review(b)
        self.assertTrue({'background_bias','panel_dependency'}<={w['code'] for w in review['warnings']})
        self.assertFalse(review['blocking']);self.assertEqual(b,before)
        white={'pages':[{**r,'kind':'white'} for r in b['pages']]}
        self.assertEqual(creative.review(white)['warnings'],[])

    def test_single_frame_prompt_is_a_designed_page_without_invented_insets_or_reference_room(self):
        f=prompt_fixtures.PromptOptimizationTests();s=f.state();row=f.row()
        row['layoutFamily']='single_scene';row['layout']='一幅室外行走照片，标题利用自然留白'
        row['visualMechanism']['frameStructure']='单幅场景照片，衣物与动作清楚'
        prompt=compiler.compile_prompt(s,row,row['referenceRoles'])
        self.assertIn('[PAGE DESIGN]',prompt)
        self.assertIn('designed ecommerce page, not a bare photo',prompt)
        self.assertIn('Add no extra photo panels, insets or comparison frames',prompt)
        self.assertIn('Series layout system:',prompt)
        self.assertIn('Reference backgrounds are not scene authority',prompt)
        self.assertNotIn('Primary area:',prompt)
        compiler.validate_copy(row,prompt)

    def test_panel_prompt_carries_layout_contract_and_shared_series_system(self):
        f=prompt_fixtures.PromptOptimizationTests();s=f.state();row=f.row()
        row['layoutFamily']='matched_compare';row['layoutContract']=contract.layout_contract(s,row)
        prompt=compiler.compile_prompt(s,row,row['referenceRoles'])
        self.assertIn('designed infographic page',prompt)
        self.assertIn('Primary area: 两幅同尺度对照',prompt)
        self.assertIn('Reading order:',prompt)
        self.assertIn('Mincho-style serif',prompt)
        self.assertIn('Subtitle ONLY in a slim footer band',prompt)
        self.assertIn('#F5F0EB',prompt)
        row.pop('designContract',None)
        s['blueprint']['globalStyle']={**s['blueprint'].get('globalStyle',{}),'colorTone':'炭黑 #2B2B2B 与暖灰底'}
        hexed=compiler.compile_prompt(s,row,row['referenceRoles'])
        self.assertIn('use the colorTone colors above',hexed);self.assertNotIn('#F5F0EB',hexed)
        s['blueprint']['globalStyle']['layoutSystem']='Navy panels, gold rules.'
        self.assertIn('Series layout system: Navy panels, gold rules.',compiler.compile_prompt(s,row,row['referenceRoles']))

    def test_no_face_crop_wording_uses_garment_scope(self):
        row={'kind':'editorial','hasHuman':True,'scene':'模特下半身站姿','composition':{'crop':'切在臀下至鞋跟底部，画面无面部'}}
        self.assertEqual(compiler.human_scope(row),'garment')

    def test_review_flags_mostly_single_photo_sets(self):
        b=fixtures.board();b['pages']=[{**deepcopy(b['pages'][0]),'page':n,'scene':'城市街道步行',
             'layoutFamily':'single_scene' if n<8 else 'matched_compare','hasHuman':True} for n in range(1,11)]
        codes={w['code'] for w in creative.review(b)['warnings']}
        self.assertIn('single_frame_bias',codes);self.assertNotIn('panel_dependency',codes)


class BuyerLedWorkflowTests(unittest.TestCase):
    invoke=fixtures.DesignRobotTests.invoke
    turn=fixtures.DesignRobotTests.turn
    def setUp(self):fixtures.DesignRobotTests.setUp(self)

    def test_new_storyboard_sends_optional_methods_not_fixed_chapters_and_preserves_single_photo(self):
        b=fixtures.board()
        for row in b['pages']:
            row.update(layoutFamily='single_scene',layout='一幅照片，顶部一行标题',
                       scene='室外步道转身停步，衣物整体清楚。')
        self.answers=[fixtures.analysis(),b]
        result=self.turn('plan_storyboard',numbers=[])
        contexts=[json.loads(c.args[1][1]['content'][0]['text']) for c in self.engine.invoke_ai_director_chat.call_args_list]
        planning=next(c for c in contexts if c['tool']=='plan_storyboard')
        self.assertEqual(planning['creativePlanningPolicy']['mode'],creative.VERSION)
        self.assertEqual(planning['detailDesignPolicy']['detailChapters'],[])
        self.assertNotIn('不要把所有特效都设为none',json.dumps(planning['detailDesignPolicy'],ensure_ascii=False))
        self.assertNotIn('Reserve final pages for sourced color/size/care guidance',planning['instruction'])
        self.assertNotIn('Include factual overviews, multi-panel detail proof',planning['instruction'])
        self.assertNotIn('尺码、洗护和选购核对安排在收尾',json.dumps(planning['detailDesignPolicy'],ensure_ascii=False))
        self.assertTrue(all('layoutFamily' not in p for p in planning['visualRhythm']['pages']))
        self.assertTrue(all(p['layoutFamily']=='single_scene' for p in result['blueprint']['pages']))
        self.assertEqual(result['blueprint']['creativePlanningVersion'],creative.VERSION)
        self.engine.start_ai_image_job.assert_not_called()

    def test_missing_layout_uses_content_not_page_number_and_reads_never_migrate_old_prompts(self):
        b=fixtures.board()
        self.answers=[fixtures.analysis(),b]
        result=self.turn('plan_storyboard',numbers=[])
        self.assertTrue(all(p['layoutFamily']=='single_scene' for p in result['blueprint']['pages']))
        self.project=result;self.turn(numbers=[1],request='compile')
        state=robot.load(self.store,self.actor,result['sessionId'])
        state['pages']['1']['rendererCompilerVersion']='historical'
        state['accepted']['1']=state['pages']['1']['specHash'];robot.save(self.store,self.actor,state)
        before=deepcopy(state);robot.read(self.store,self.actor,state['sessionId'])
        self.assertEqual(robot.load(self.store,self.actor,state['sessionId']),before)

    def test_advisory_set_review_reaches_later_batches_without_extra_calls_or_blocking(self):
        self.project=robot.create(self.store,self.actor,{'requestId':'nine-pages','mainCount':3,'detailCount':6},self.images)
        b=fixtures.board(9)
        for row in b['pages']:
            row.update(scene='浅米灰墙面前站立',layoutFamily='story_strip',
                       composition={'crop':'平视全身','textZone':'左上方留白'},
                       sellingModules=[{'title':'仕立て','description':'自然な一着','icon':'line'}])
        self.answers=[fixtures.analysis(),{**b,'pages':b['pages'][:4]},
                      {**b,'pages':b['pages'][4:8]},{**b,'pages':b['pages'][8:]}]
        result=self.turn('plan_storyboard',numbers=[])
        contexts=[json.loads(c.args[1][1]['content'][0]['text']) for c in self.engine.invoke_ai_director_chat.call_args_list]
        batches=[c for c in contexts if c['tool']=='plan_storyboard']
        self.assertEqual(len(batches),3)
        codes={w['code'] for w in batches[-1]['completedCreativeReview']['warnings']}
        self.assertTrue({'background_bias','panel_dependency'}<=codes)
        memory=batches[-1]['completedPageMap'][0]
        self.assertEqual(memory['textSide'],'left')
        self.assertEqual(memory['moduleCount'],1)
        self.assertEqual(memory['iconCount'],1)
        self.assertEqual(memory['crop'],'平视全身')
        self.assertIn('same-side copy',batches[-1]['instruction'])
        self.assertTrue(batches[-1]['creativePlanningPolicy']['respectExplicitRestrictions'])
        self.assertEqual(len(result['blueprint']['pages']),9)
        self.assertFalse(result['creativePlanningReview']['blocking'])
        self.engine.start_ai_image_job.assert_not_called()


class CreativeDraftForkTests(unittest.TestCase):
    invoke=fixtures.DesignRobotTests.invoke
    turn=fixtures.DesignRobotTests.turn
    def setUp(self):fixtures.DesignRobotTests.setUp(self)

    def test_fork_copies_checked_sources_analysis_not_signed_pages_and_retry_keeps_child_progress(self):
        self.project=self.turn(numbers=[1])
        parent=robot.load(self.store,self.actor,self.project['sessionId'])
        parent['accepted']['1']=parent['pages']['1']['specHash']
        parent['renders']['old']={'page':1,'jobId':'old-success','status':'success'}
        robot.save(self.store,self.actor,parent);before=deepcopy(parent)
        calls=self.engine.invoke_ai_director_chat.call_count
        payload={'sessionId':parent['sessionId'],'revision':parent['revision'],'requestId':'draft-1'}
        child_public=robot.fork_creative_draft(self.store,self.actor,payload)
        child=robot.load(self.store,self.actor,child_public['sessionId'])
        self.assertNotEqual(child['sessionId'],parent['sessionId'])
        self.assertEqual(child['analysis'],parent['analysis'])
        for field in ('pages','blueprint','accepted','renders'):self.assertEqual(child[field],{})
        self.assertNotIn('stylePreferences',child)  # Generated old gray-room style is not adopted.
        self.assertEqual(child['creativeDraftOf'],parent['sessionId'])
        self.assertEqual(robot.reference(self.store,self.actor,child['sessionId'],1)[1],self.images[0][1])
        child['blueprint']={'saved':'child progress'};robot.save(self.store,self.actor,child)
        again=robot.fork_creative_draft(self.store,self.actor,payload)
        self.assertEqual(again['blueprint'],child['blueprint'])
        self.assertEqual(robot.load(self.store,self.actor,parent['sessionId']),before)
        self.assertEqual(self.engine.invoke_ai_director_chat.call_count,calls)
        self.engine.start_ai_image_job.assert_not_called()

    def test_fork_retains_explicit_user_style_and_rejects_foreign_stale_or_corrupt_sources(self):
        self.project=self.turn(numbers=[1]);s=robot.load(self.store,self.actor,self.project['sessionId'])
        s['stylePreferences']=deepcopy(s['blueprint']['globalStyle']);robot.save(self.store,self.actor,s)
        payload={'sessionId':s['sessionId'],'revision':s['revision'],'requestId':'explicit'}
        child=robot.fork_creative_draft(self.store,self.actor,payload)
        self.assertEqual(child['activeGlobalStyle'],s['stylePreferences'])
        with self.assertRaises(ValueError):robot.fork_creative_draft(self.store,{'username':'bob','role':'admin'},payload)
        with self.assertRaises(ValueError):robot.fork_creative_draft(self.store,self.actor,{**payload,'requestId':'stale','revision':999})
        path=self.store.path.parent/'design_robot_uploads'/s['sessionId']/'1.bin';path.write_bytes(b'corrupt')
        with self.assertRaises(ValueError):robot.fork_creative_draft(self.store,self.actor,{**payload,'requestId':'corrupt'})


if __name__=='__main__':unittest.main()
