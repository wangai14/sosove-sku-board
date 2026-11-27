from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock,patch
from sku_board import design_robot as core, obsidian_knowledge as kb, robot_knowledge as memory
from sku_board.tests import test_design_robot as fixtures


class RobotKnowledgeTests(fixtures.DesignRobotTests):
    def setUp(self):
        super().setUp()
        self.vault=Path(self.temp.name)/'vault';self.root=self.vault/'生图策划知识库';self.root.mkdir(parents=True)
        data=Path(self.temp.name)/'settings';data.mkdir()
        (data/'obsidian_knowledge_settings.json').write_text(json.dumps({'enabled':True,'vaultPath':str(self.vault),'folder':self.root.name}),'utf8')
        self.env=patch.dict(os.environ,{'SKU_BOARD_DATA_DIR':str(data)});self.env.start();self.addCleanup(self.env.stop)
        self.note('rule','approved','design_rule','Use a visible seam locator and one macro inset.')

    def note(self,name,status,type,body):
        p=self.root/(name+'.md');p.write_text('---\nstatus: '+status+'\ntype: '+type+'\nmarket: JP\ncategory: apparel\nslots: all\nversion: 1\n---\n# '+name+'\n'+body,'utf8');return p

    def planned(self):
        result=self.turn(numbers=[1,2,3]);return core.load(self.store,self.actor,result['sessionId'])

    def test_actual_robot_planner_receives_approved_notes_not_an_empty_lookup(self):
        self.turn(numbers=[1])
        c=json.loads(self.engine.invoke_ai_director_chat.call_args.args[1][1]['content'][0]['text'])
        self.assertEqual(len(c['knowledge']['sources']),1)
        self.assertTrue(c['knowledge']['pageSources'])
        self.engine.start_ai_image_job.assert_not_called()

    def test_archive_is_pending_bounded_idempotent_and_allowlisted(self):
        state=self.planned();before=deepcopy(state['pages'])
        state['apiKey']='DO_NOT_EXPORT';state['turns'].append({'text':'DO_NOT_EXPORT'})
        core.save(self.store,self.actor,state)
        query={'sessionId':state['sessionId'],'requestId':'archive1','pageNumbers':[1,3],'evaluation':'需要人工核对商品细节'}
        first=memory.archive_project(self.engine,self.store,self.actor,query)
        second=memory.archive_project(self.engine,self.store,self.actor,query)
        self.assertEqual(first,second);self.assertEqual(first['status'],'pending')
        notes=list(self.root.rglob('*.md'));self.assertLessEqual(len(notes),5)
        saved='\n'.join(p.read_text('utf8') for p in notes)
        self.assertNotIn('DO_NOT_EXPORT',saved);self.assertIn('status: pending',saved)
        self.assertIn(state['pages']['1']['resolvedPrompt'],saved)
        current=core.load(self.store,self.actor,state['sessionId']);self.assertEqual(current['pages'],before)
        self.assertEqual(len(memory.retrieve_for_robot(current)['sources']),1,'Generated pending notes must not become methods')
        self.engine.start_ai_image_job.assert_not_called()

    def test_approval_is_explicit_and_separate_from_product_facts(self):
        state=self.planned();archive=memory.archive_project(self.engine,self.store,self.actor,{'sessionId':state['sessionId'],'requestId':'a','pageNumbers':[1]})
        q={'sessionId':state['sessionId'],'requestId':'approve','archiveId':archive['id'],'humanReviewed':True,
           'type':'design_rule','title':'腰头局部解释方法','body':'整体定位与微距放大对应；仅复用布局，不复用本商品数据。',
           'category':'apparel','market':'JP','slots':['structure']}
        with self.assertRaises(ValueError):memory.approve_method(self.engine,self.store,self.actor,{**q,'humanReviewed':False})
        with self.assertRaises(PermissionError):memory.approve_method(self.engine,self.store,{'username':'alice','role':'selection'},q)
        result=memory.approve_method(self.engine,self.store,self.actor,q)
        self.assertEqual(result['status'],'approved');self.assertTrue((self.root/result['path']).is_file())
        self.assertIn('status: pending',(self.root/archive['notes'][0]['path']).read_text('utf8'))
        self.assertEqual(result,memory.approve_method(self.engine,self.store,self.actor,q))
        found=kb.retrieve([{'page':1,'jp34SlotKind':'structure'}],{'productSummary':'绿色上衣'})
        self.assertIn('腰头局部解释方法',[s['title'] for s in found['sources']])
        self.engine.start_ai_image_job.assert_not_called()

    def test_fake_success_case_and_secret_body_are_rejected(self):
        state=self.planned();a=memory.archive_project(self.engine,self.store,self.actor,{'sessionId':state['sessionId'],'requestId':'a','pageNumbers':[1]})
        q={'sessionId':state['sessionId'],'requestId':'case','archiveId':a['id'],'humanReviewed':True,'type':'approved_case',
           'title':'case','body':'layout method','category':'apparel','market':'JP','slots':['all']}
        with self.assertRaisesRegex(ValueError,'成图'):memory.approve_method(self.engine,self.store,self.actor,q)
        with self.assertRaisesRegex(ValueError,'凭证'):memory.approve_method(self.engine,self.store,self.actor,{**q,'type':'lesson','body':'api_key: sk-'+'A'*40})

    def test_refresh_and_reads_do_not_rewrite_signed_pages(self):
        state=self.planned();before=deepcopy(state['pages']);calls=self.engine.invoke_ai_director_chat.call_count
        self.note('new','approved','lesson','Use matched camera positions.')
        memory.refresh(self.store,self.actor,{'sessionId':state['sessionId']})
        after=core.load(self.store,self.actor,state['sessionId'])
        self.assertEqual(before,after['pages']);self.assertEqual(calls,self.engine.invoke_ai_director_chat.call_count)
        self.assertNotEqual(after['nextKnowledge']['fingerprint'],after['knowledge']['fingerprint'])

    def test_human_modified_export_is_not_overwritten(self):
        state=self.planned();q={'sessionId':state['sessionId'],'requestId':'export','pageNumbers':[1]}
        result=memory.archive_project(self.engine,self.store,self.actor,q)
        p=self.root/result['notes'][0]['path'];p.write_text(p.read_text('utf8')+'\nHuman edit.','utf8')
        with self.assertRaisesRegex(ValueError,'修改'):memory.archive_project(self.engine,self.store,self.actor,q)
        self.assertTrue(p.read_text('utf8').endswith('Human edit.'))

    def test_genuine_result_is_bound_to_page_spec_and_not_payload(self):
        state=self.planned();row=state['pages']['1']
        state['renders']['fixture']={'page':1,'jobId':'AIJ-OWNED','specHash':row['specHash']}
        core.save(self.store,self.actor,state)
        self.engine.get_ai_image_job=Mock(return_value={'pending':False,'materials':[{
            'id':'AI-fixture','promptAgentSessionId':state['sessionId'],'promptAgentPage':1,
            'promptAgentSpecHash':'wrong','promptAgentPromptHash':row['promptHash']}]})
        q={'sessionId':state['sessionId'],'requestId':'wrong','pageNumbers':[1],'imageEvidence':[{'status':'success'}]}
        self.assertFalse(memory.archive_project(self.engine,self.store,self.actor,q)['hasSuccessfulImage'])
        self.engine.get_ai_image_job.return_value['materials'][0]['promptAgentSpecHash']=row['specHash']
        good=memory.archive_project(self.engine,self.store,self.actor,{**q,'requestId':'good'})
        self.assertTrue(good['hasSuccessfulImage'])
        approved=memory.approve_method(self.engine,self.store,self.actor,{'sessionId':state['sessionId'],'requestId':'case-ok',
            'archiveId':good['id'],'humanReviewed':True,'type':'approved_case','category':'apparel','market':'JP',
            'slots':['all'],'title':'已验收的结构解释版式','body':'只复用局部解释与留白方法。'})
        self.assertEqual(approved['type'],'approved_case');self.engine.start_ai_image_job.assert_not_called()

    def test_new_plan_consumes_refreshed_snapshot_without_mutating_existing_pages(self):
        state=self.planned();before=deepcopy(state['pages']);self.project=core.public(state)
        self.note('new','approved','lesson','Use a different camera angle.')
        memory.refresh(self.store,self.actor,{'sessionId':state['sessionId']})
        refreshed=core.load(self.store,self.actor,state['sessionId'])['nextKnowledge']['fingerprint']
        result=self.turn('plan_storyboard',numbers=[],request='newplan')
        self.assertEqual(result['blueprint']['knowledgeFingerprint'],refreshed)
        self.assertEqual(core.load(self.store,self.actor,state['sessionId'])['pages'],before)

    def test_partial_plan_keeps_snapshot_when_a_new_method_is_reviewed(self):
        raw=fixtures.board();raw['pages']=raw['pages'][:1];self.answers=[fixtures.analysis(),raw]
        with self.assertRaises(ValueError):self.turn('plan_storyboard',numbers=[])
        state=core.load(self.store,self.actor,self.project['sessionId']);pinned=deepcopy(state['knowledge'])
        self.note('later','approved','lesson','Later layout change.')
        memory.refresh(self.store,self.actor,{'sessionId':state['sessionId']})
        result=self.turn('plan_storyboard',numbers=[])
        self.assertEqual(result['knowledgeReport']['fingerprint'],pinned['fingerprint'])
        self.assertTrue(result['knowledgeWorkflow']['nextPlanReport'])

    def test_secret_json_bad_scopes_and_path_traversal_are_rejected(self):
        with self.assertRaisesRegex(ValueError,'凭证'):memory._safe({'token':'private-token-fixture'})
        with self.assertRaises(ValueError):memory._target(self.root,'../elsewhere.md')
        state=self.planned()
        for numbers in ([[1]],['1'],[True],[1,2,3,4]):
            with self.assertRaises(ValueError):memory.archive_project(self.engine,self.store,self.actor,{'sessionId':state['sessionId'],'requestId':'bad','pageNumbers':numbers})

    def test_robot_category_comes_from_product_not_other_outfit_words(self):
        p=self.note('pants-only','approved','design_rule','Pants-only layout.')
        p.write_text(p.read_text('utf8').replace('category: apparel','category: trousers'),'utf8')
        p=self.note('tops-only','approved','design_rule','Top-only layout.')
        p.write_text(p.read_text('utf8').replace('category: apparel','category: tops'),'utf8')
        state=self.planned();state['requirements']+='搭配裤装和裙装';state['analysis']['productCategory']='top'
        titles=[s['title'] for s in memory.retrieve_for_robot(state)['sources']]
        self.assertIn('tops-only',titles);self.assertNotIn('pants-only',titles)

    def test_partial_filesystem_failure_resumes_frozen_draft(self):
        state=self.planned();query={'sessionId':state['sessionId'],'requestId':'partial','pageNumbers':[1]}
        original_write=memory._write;seen=[]
        def interrupted(root,path,body):
            seen.append(path)
            if len(seen)==2:raise OSError('fixture disk interruption')
            return original_write(root,path,body)
        with patch.object(memory,'_write',side_effect=interrupted):
            with self.assertRaises(OSError):memory.archive_project(self.engine,self.store,self.actor,query)
        saved=core.load(self.store,self.actor,state['sessionId']);record=saved['knowledgeExports']['partial']
        self.assertEqual(record['status'],'writing');frozen=deepcopy(record['notes'])
        result=memory.archive_project(self.engine,self.store,self.actor,query)
        self.assertEqual(result['status'],'pending')
        self.assertEqual(core.load(self.store,self.actor,state['sessionId'])['knowledgeExports']['partial']['notes'],frozen)
        self.assertEqual(len(list((self.root/'07-待审核').rglob('*.md'))),3)

    def test_manually_edited_method_is_preserved_and_white_pages_skip_methods(self):
        state=self.planned();archive=memory.archive_project(self.engine,self.store,self.actor,{'sessionId':state['sessionId'],'requestId':'source','pageNumbers':[1]})
        q={'sessionId':state['sessionId'],'requestId':'method','archiveId':archive['id'],'humanReviewed':True,
           'type':'lesson','title':'方法','body':'保持对照光线一致。','category':'apparel','market':'JP','slots':['all']}
        result=memory.approve_method(self.engine,self.store,self.actor,q);path=self.root/result['path']
        path.write_text(path.read_text('utf8')+'\n人工补充。','utf8')
        with self.assertRaisesRegex(ValueError,'修改'):memory.approve_method(self.engine,self.store,self.actor,q)
        state['blueprint']['pages'][0]['kind']='white'
        report=memory.retrieve_for_robot(state)
        self.assertEqual(report['pageSources'][0]['page'],1)
        self.assertEqual(report['pageSources'][0]['sourceIds'],[])
        self.assertEqual(report['pageSources'][0]['skipReason'],'text_free')
        secret=self.note('private','approved','design_rule','token: private-fixture-secret')
        self.assertNotIn('private',[s['title'] for s in memory.retrieve_for_robot(state)['sources']])

    def test_old_request_remains_idempotent_beyond_public_recent_twenty(self):
        state=self.planned();q={'sessionId':state['sessionId'],'requestId':'old','pageNumbers':[1]}
        first=memory.archive_project(self.engine,self.store,self.actor,q)
        state=core.load(self.store,self.actor,state['sessionId'])
        for i in range(21):state['knowledgeExports']['later'+str(i)]={'id':'later'+str(i),'status':'pending','notes':[],'pageNumbers':[]}
        core.save(self.store,self.actor,state)
        self.assertEqual(memory.archive_project(self.engine,self.store,self.actor,q),first)


class RetrievalScopeTests(unittest.TestCase):
    def test_robot_scope_supports_sixty_pages_but_legacy_scope_stays_34(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'vault'/'kb';root.mkdir(parents=True);data=Path(tmp)/'data';data.mkdir()
            (data/'obsidian_knowledge_settings.json').write_text(json.dumps({'enabled':True,'vaultPath':str(root.parent),'folder':'kb'}),'utf8')
            (root/'rule.md').write_text('---\nstatus: approved\ntype: design_rule\nmarket: JP\ncategory: apparel\nslots: all\n---\n# rule\nLayout method.','utf8')
            with patch.dict(os.environ,{'SKU_BOARD_DATA_DIR':str(data)}):
                state={'mainCount':30,'detailCount':30,'totalCount':60,'market':'JP','requirements':'服装','analysis':fixtures.analysis()}
                result=memory.retrieve_for_robot(state)
                self.assertTrue(any(p['page']==60 for p in result['pageSources']))
                self.assertTrue(any(p['page']==60 for p in kb.public_report(result)['pageSources']))
                self.assertFalse(kb.retrieve([{'page':60,'jp34SlotKind':'hero'}],{})['pageSources'])
                state['market']='US';self.assertEqual(memory.retrieve_for_robot(state)['sources'],[])


if __name__=='__main__':unittest.main()
