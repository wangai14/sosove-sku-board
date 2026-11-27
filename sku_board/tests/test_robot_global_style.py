from copy import deepcopy
import json
import unittest
from sku_board import design_robot as robot
from sku_board.tests import test_design_robot as fixtures
analysis,board,page=fixtures.analysis,fixtures.board,fixtures.page

class GlobalStyleTests(fixtures.DesignRobotTests):
    def style_query(self,state,style,request='save-style'):
        return {'sessionId':state['sessionId'],'revision':state['revision'],'requestId':request,'globalStyle':style}

    def test_incomplete_progress_already_exposes_the_fixed_direction(self):
        bad=board();bad['pages'][1].pop('scene');self.answers=[analysis(),bad]
        with self.assertRaises(ValueError):self.turn('plan_storyboard',numbers=[])
        p=robot.read(self.store,self.actor,self.project['sessionId'])
        self.assertEqual(p['activeGlobalStyle'],bad['globalStyle'])
        self.assertIn('分批',p['globalStyleSource'])
        self.assertEqual(p['globalStyleToolsVersion'],1)
        self.assertEqual(p['blueprintPendingCount'],2)

    def test_continuation_omits_or_changes_header_without_losing_pages(self):
        self.project=robot.create(self.store,self.actor,{'requestId':'map6','mainCount':3,'detailCount':3},self.images)
        fail=[True];calls=[]
        def invoke(settings,messages):
            c=json.loads(messages[1]['content'][0]['text'])
            if c['tool']=='analyze_images':return json.dumps(analysis()),1
            calls.append(c['pageNumbers']);data=board(6)
            data['pages']=[p for p in data['pages'] if p['page'] in c['pageNumbers']]
            if c['pageNumbers'][0]==5:
                if fail[0]:fail[0]=False;raise ValueError('fixture stop after first chunk')
                # Precisely the live failure: model emits only page entries.
                data={'pages':data['pages']}
            return json.dumps(data),1
        self.engine.invoke_ai_director_chat.side_effect=invoke
        with self.assertRaisesRegex(ValueError,'fixture stop'):self.turn('plan_storyboard',numbers=[])
        partial=robot.read(self.store,self.actor,self.project['sessionId'])
        before=deepcopy(partial['storyboardProgress']['pages'])
        p=self.turn('plan_storyboard',numbers=[])
        self.assertEqual(calls,[[1,2,3,4],[5,6],[5,6]])
        self.assertEqual(p['blueprint']['globalStyle'],board()['globalStyle'])
        self.assertEqual(p['blueprint']['pages'][:4],list(before.values()))
        self.assertEqual(len(p['blueprint']['pages']),6)

    def test_adopted_style_wins_over_model_and_enters_actual_prompt(self):
        style=board()['globalStyle'];style['aesthetic']='已采纳的自然日杂风格';style['person']='同一成年短发女性，自然肤质'
        p=robot.save_style(self.store,self.actor,self.style_query(self.project,style));self.project=p
        result=self.turn(numbers=[1])
        self.assertEqual(result['blueprint']['globalStyle'],style)
        self.assertEqual(result['pages'][0]['designContract']['globalStyle'],style)
        self.assertIn(style['aesthetic'],result['pages'][0]['resolvedPrompt'])
        self.engine.start_ai_image_job.assert_not_called()

    def test_changed_style_invalidates_adoption_without_deleting_artifacts(self):
        p=self.turn();row=p['pages'][0]
        robot.accept(self.store,self.actor,{'sessionId':p['sessionId'],'page':1,'specHash':row['specHash']})
        before=deepcopy(p['pages']);style=deepcopy(p['blueprint']['globalStyle']);style['mood']='更清爽克制'
        q=self.style_query(p,style);p=robot.save_style(self.store,self.actor,q)
        self.assertEqual(p['pages'],before);self.assertEqual(p['accepted'],{})
        self.assertTrue(p['blueprint']['styleStale']);self.assertTrue(p['analysis'])
        self.assertEqual(len(p['references']),1)
        with self.assertRaises(ValueError):robot.accept(self.store,self.actor,{'sessionId':p['sessionId'],'page':1,'specHash':row['specHash']})
        again=robot.save_style(self.store,self.actor,q);self.assertEqual(p,again)
        q['globalStyle']={**style,'mood':'changed-again'}
        with self.assertRaises(ValueError):robot.save_style(self.store,self.actor,q)

    def test_identical_style_does_not_expire_existing_prompts(self):
        p=self.turn();row=p['pages'][0]
        robot.accept(self.store,self.actor,{'sessionId':p['sessionId'],'page':1,'specHash':row['specHash']})
        p=robot.save_style(self.store,self.actor,self.style_query(p,p['blueprint']['globalStyle']))
        self.assertFalse(p['blueprint'].get('styleStale',False));self.assertIn('1',p['accepted'])
        self.assertEqual(p['pages'][0],row)

    def test_draft_is_not_auto_adopted_and_keeps_existing_pages(self):
        p=self.turn();self.project=p;old=deepcopy(p['pages'])
        style=board()['globalStyle'];style['mood']='AI草案的清透感'
        self.answers=[{'globalStyle':style}]
        p=self.turn('plan_global_style',numbers=[],request='style-draft')
        self.assertEqual(p['pages'],old);self.assertEqual(p['globalStyleDraft']['globalStyle'],style)
        self.assertNotEqual(p['activeGlobalStyle'],style)
        self.assertFalse(p['blueprint'].get('styleStale',False));self.engine.start_ai_image_job.assert_not_called()

    def test_identical_style_confirmation_keeps_partial_request_resumable(self):
        bad=board();bad['pages'][1].pop('scene');self.answers=[analysis(),bad]
        with self.assertRaises(ValueError):self.turn('plan_storyboard',numbers=[])
        p=robot.read(self.store,self.actor,self.project['sessionId']);revision=p['revision']
        q=self.style_query(p,p['activeGlobalStyle']);p=robot.save_style(self.store,self.actor,q)
        self.assertEqual(p['revision'],revision)
        state=robot.load(self.store,self.actor,p['sessionId']);self.assertIn('turn1',state['pendingOperations'])
        data=board();data['pages']=[data['pages'][1]];self.answers=[data]
        p=self.turn('plan_storyboard',numbers=[])
        self.assertEqual(len(p['blueprint']['pages']),3)

    def test_revision_owner_and_field_guards(self):
        style=board()['globalStyle'];q=self.style_query(self.project,style)
        with self.assertRaises(ValueError):robot.save_style(self.store,{'username':'bob','role':'admin'},q)
        with self.assertRaises(ValueError):robot.save_style(self.store,self.actor,{**q,'revision':99})
        with self.assertRaises(ValueError):robot.save_style(self.store,self.actor,{**q,'globalStyle':{'mood':'only one'}})
        self.assertEqual(robot.read(self.store,self.actor,self.project['sessionId'])['revision'],0)

    def test_style_change_retains_partial_map_then_archives_on_replan(self):
        bad=board();bad['pages'][1].pop('scene');self.answers=[analysis(),bad]
        with self.assertRaises(ValueError):self.turn('plan_storyboard',numbers=[])
        p=robot.read(self.store,self.actor,self.project['sessionId']);before=deepcopy(p['storyboardProgress']['pages'])
        style=p['activeGlobalStyle'];style['mood']='新方向'
        p=robot.save_style(self.store,self.actor,self.style_query(p,style));self.project=p
        self.assertEqual(p['storyboardProgress']['pages'],before)
        self.assertTrue(p['storyboardProgress']['styleStale'])
        p=self.turn('plan_storyboard',numbers=[],request='replan-new-style')
        self.assertEqual(p['blueprint']['globalStyle']['mood'],'新方向')
        state=robot.load(self.store,self.actor,p['sessionId'])
        self.assertEqual(state['storyboardArchives'][-1]['pages'],before)

    def test_repetitive_prove_run_is_reported_as_rhythm_not_visual_rating(self):
        data=board(6);data['pages'][4]['role']='Enrich'
        cleaned=robot.clean_board(data,{'totalCount':6,'mainCount':3})
        report=robot.diversity_report(cleaned)
        self.assertTrue(any(w['pages']==[2,3,4] and '节奏' in w['reason'] for w in report['warnings']))

if __name__=='__main__':unittest.main()
