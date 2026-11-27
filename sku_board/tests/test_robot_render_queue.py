from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from sku_board import design_robot as core, robot_render_queue as queue
from sku_board.tests import test_design_robot as fixtures


class RobotRenderQueueTests(unittest.TestCase):
    invoke=fixtures.DesignRobotTests.invoke
    turn=fixtures.DesignRobotTests.turn
    def setUp(self):
        fixtures.DesignRobotTests.setUp(self)
        self.project=self.turn(numbers=[1,2,3])
        self.jobs={}; self.submitted=[]
        self.engine.get_ai_image_job=lambda job_id,actor:deepcopy(self.jobs[job_id]['result'])
        self.engine.design_robot_queue_actor=lambda username:dict(self.actor)
        self.engine.find_design_robot_image_job=self.find_job
        self.engine.start_ai_image_job.side_effect=self.submit
        self.kick=patch.object(queue,'kick');self.kick.start();self.addCleanup(self.kick.stop)

    def submit(self,mode,fields,actor,files):
        jid='JOB-'+str(len(self.jobs)+1)
        self.jobs[jid]={'ticket':fields['promptAgentTicket'],'result':{'ok':True,'pending':True,'status':'running','jobId':jid}}
        ticket=self.store.get(self.actor['username'],'prompt-agent-ticket',fields['promptAgentTicket'])
        self.submitted.append(ticket['page'])
        return {'ok':True,'pending':True,'jobId':jid}

    def find_job(self,ticket,actor):
        return next((jid for jid,j in self.jobs.items() if j['ticket']==ticket),None)

    def request(self,**extra):return {'sessionId':self.project['sessionId'],'pageNumbers':[1,2,3],'mode':'missing',**extra}
    def begin(self,**extra):
        query=self.request(**extra)
        preview=queue.preview(self.engine,self.store,self.actor,query)['preview']
        return queue.start(self.engine,self.store,self.actor,{**query,'requestId':extra.get('requestId','batch-1'),
            'fingerprint':preview['fingerprint'],'maxSubmissions':preview['submitCount']})['queue']
    def tick(self,q):return queue.tick(self.engine,self.store,self.actor,q['id'])
    def status(self,q):return queue.status(self.store,self.actor,{'sessionId':self.project['sessionId'],'queueId':q['id']})['queue']
    def finish(self,status='success',**extra):
        for jid,j in self.jobs.items():j['result']={'ok':status=='success','pending':False,'status':status,'jobId':jid,**extra}

    def test_existing_success_is_skipped_and_two_missing_pages_submit_exactly_once(self):
        page=self.project['pages'][0]
        args={'sessionId':self.project['sessionId'],'page':1,'specHash':page['specHash'],'requestId':'old-one'}
        core.accept(self.store,self.actor,args);core.render(self.engine,self.store,self.actor,args);self.finish()
        q=self.begin();self.assertEqual(q['submitCount'],2)
        self.tick(q);self.assertEqual(self.submitted,[1,2,3])
        self.tick(q);self.assertEqual(self.submitted,[1,2,3])
        self.finish();self.tick(q)
        self.assertEqual(self.status(q)['status'],'complete')
        self.assertEqual(self.status(q)['completed'],3)

    def test_three_page_run_caps_in_flight_at_two(self):
        q=self.begin();self.tick(q);self.assertEqual(self.submitted,[1,2])
        self.tick(q);self.assertEqual(self.submitted,[1,2])
        self.jobs['JOB-1']['result']={'ok':True,'pending':False,'status':'success'}
        self.tick(q);self.assertEqual(self.submitted,[1,2,3])

    def test_confirm_replay_and_other_double_click_reuse_same_active_queue(self):
        q=self.begin();same=self.begin(requestId='another-click')
        self.assertEqual(q['id'],same['id'])
        self.tick(q);self.assertEqual(len(self.submitted),2)

    def test_stop_then_resume_keeps_jobs_and_starts_only_remaining_page(self):
        q=self.begin();self.tick(q)
        queue.stop(self.store,self.actor,{'sessionId':self.project['sessionId'],'queueId':q['id']})
        self.finish();self.tick(q);self.assertEqual(len(self.submitted),2)
        self.assertEqual(self.status(q)['status'],'stopped')
        queue.resume(self.engine,self.store,self.actor,{'sessionId':self.project['sessionId'],'queueId':q['id']})
        self.tick(q);self.assertEqual(self.submitted,[1,2,3])

    def test_edited_prompt_rejects_confirmation_without_any_submission(self):
        query=self.request();p=queue.preview(self.engine,self.store,self.actor,query)['preview']
        state=core.load(self.store,self.actor,self.project['sessionId']);state['pages']['1']['specHash']='f'*64
        core.save(self.store,self.actor,state)
        with self.assertRaises(ValueError):queue.start(self.engine,self.store,self.actor,{**query,'requestId':'stale','fingerprint':p['fingerprint'],'maxSubmissions':3})
        self.assertEqual(self.submitted,[])

    def test_confirm_budget_cannot_be_silently_exceeded(self):
        p=queue.preview(self.engine,self.store,self.actor,self.request())['preview']
        with self.assertRaises(ValueError):queue.start(self.engine,self.store,self.actor,{**self.request(),'requestId':'budget','fingerprint':p['fingerprint'],'maxSubmissions':1})
        self.assertEqual(self.submitted,[])

    def test_lost_response_after_backend_created_job_recovers_by_saved_ticket(self):
        def lost(*a,**kw):self.submit(*a,**kw);raise OSError('response lost after enqueue')
        self.engine.start_ai_image_job.side_effect=lost
        q=self.begin(pageNumbers=[1]);self.tick(q)
        self.assertEqual(self.submitted,[1]);self.assertTrue(self.status(q)['pages'][0]['jobId'])
        self.tick(q);self.assertEqual(self.submitted,[1])
        self.finish();self.tick(q);self.assertEqual(self.status(q)['status'],'complete')

    def test_unknown_submit_outcome_pauses_instead_of_retrying(self):
        self.engine.start_ai_image_job.side_effect=OSError('unknown enqueue outcome')
        q=self.begin(pageNumbers=[1]);self.tick(q);self.tick(q)
        self.assertEqual(self.status(q)['status'],'paused')
        self.assertEqual(self.engine.start_ai_image_job.call_count,1)

    def test_restart_reuses_running_job_and_does_not_resubmit(self):
        q=self.begin(pageNumbers=[1]);self.tick(q)
        state=queue.status(self.store,self.actor,{'sessionId':self.project['sessionId'],'queueId':q['id']})
        self.assertEqual(state['queue']['pages'][0]['jobId'],'JOB-1')
        queue.resume_on_startup(self.engine,self.store)
        self.tick(q);self.assertEqual(self.submitted,[1])

    def test_shared_pool_error_pauses_later_submissions(self):
        q=self.begin();self.tick(q)
        self.finish('error',error='[IMAGE_NODES_UNAVAILABLE] no live nodes')
        self.tick(q);self.assertEqual(self.submitted,[1,2]);self.assertEqual(self.status(q)['status'],'paused')

    def test_one_page_redo_is_explicit_and_preserves_prior_output_record(self):
        first=self.begin(pageNumbers=[1]);self.tick(first);self.finish();self.tick(first)
        q=self.begin(pageNumbers=[1],mode='redo',requestId='redo-one');self.tick(q)
        self.assertEqual(self.submitted,[1,1])
        state=core.load(self.store,self.actor,self.project['sessionId']);self.assertEqual(len(state['renders']),2)

    def test_owner_and_live_permission_checks(self):
        q=self.begin()
        with self.assertRaises(ValueError):queue.status(self.store,{'username':'bob','role':'admin'},{'sessionId':self.project['sessionId'],'queueId':q['id']})
        self.engine.design_robot_queue_actor=lambda user: (_ for _ in ()).throw(PermissionError('account disabled'))
        self.tick(q);self.assertEqual(self.submitted,[]);self.assertEqual(self.status(q)['status'],'paused')

    def test_backend_uncertain_paid_result_is_not_a_retryable_missing_page(self):
        q=self.begin(pageNumbers=[1]);self.tick(q)
        self.finish('error',outcomeUncertain=True,error='upstream outcome unknown')
        self.tick(q)
        self.assertEqual(self.status(q)['status'],'paused')
        with self.assertRaises(ValueError):self.begin(pageNumbers=[1],requestId='retry-uncertain')
        self.assertEqual(self.submitted,[1])

    def test_manual_click_and_queue_reuse_one_active_job(self):
        q=self.begin(pageNumbers=[1]);self.tick(q)
        p=self.project['pages'][0]
        result=core.render(self.engine,self.store,self.actor,{'sessionId':self.project['sessionId'],'page':1,'specHash':p['specHash'],'requestId':'manual-race'})
        self.assertTrue(result['reused']);self.assertEqual(self.submitted,[1])

    def test_later_prompt_change_pauses_queue_without_submitting_that_page(self):
        q=self.begin();self.tick(q);self.finish()
        state=core.load(self.store,self.actor,self.project['sessionId']);state['pages']['3']['promptHash']='changed';core.save(self.store,self.actor,state)
        self.tick(q);self.assertEqual(self.submitted,[1,2]);self.assertEqual(self.status(q)['status'],'paused')

    def test_read_only_refresh_recovers_uncertain_job_without_submitting_later_pages(self):
        self.engine.start_ai_image_job.side_effect=OSError('unknown enqueue outcome')
        q=self.begin();self.tick(q)
        state=core.load(self.store,self.actor,self.project['sessionId']);record=next(iter(state['renders'].values()))
        self.jobs['RECOVERED']={'ticket':record['ticketId'],'result':{'ok':True,'pending':False,'status':'success'}}
        result=queue.refresh(self.engine,self.store,self.actor,{'sessionId':self.project['sessionId'],'queueId':q['id']})
        self.assertEqual(result['queue']['pages'][0]['status'],'complete')
        self.assertEqual(self.engine.start_ai_image_job.call_count,1)

    def test_stop_waits_for_local_enqueue_boundary_and_blocks_later_pages(self):
        import threading,time
        entered=threading.Event()
        def slow(*args,**kwargs):entered.set();time.sleep(.15);return self.submit(*args,**kwargs)
        self.engine.start_ai_image_job.side_effect=slow
        q=self.begin();worker=threading.Thread(target=self.tick,args=(q,));worker.start();self.assertTrue(entered.wait(3))
        try:queue.stop(self.store,self.actor,{'sessionId':self.project['sessionId'],'queueId':q['id']})
        finally:worker.join(4)
        self.finish();self.tick(q);self.assertEqual(self.submitted,[1,2]);self.assertEqual(self.status(q)['status'],'stopped')

    def test_resume_old_queue_rejects_another_active_queue_for_same_project(self):
        a=self.begin(pageNumbers=[1]);query={'sessionId':self.project['sessionId'],'queueId':a['id']}
        queue.stop(self.store,self.actor,query)
        b=self.begin(pageNumbers=[2,3],requestId='second-batch');self.tick(b)
        with self.assertRaises(ValueError):queue.resume(self.engine,self.store,self.actor,query)
        self.assertEqual(self.submitted,[2,3])

    def test_direct_new_token_does_not_bypass_uncertain_upstream_result(self):
        q=self.begin(pageNumbers=[1]);self.tick(q);self.finish('error',outcomeUncertain=True,error='transport timeout');self.tick(q)
        p=self.project['pages'][0]
        with self.assertRaises(ValueError):core.render(self.engine,self.store,self.actor,{'sessionId':self.project['sessionId'],'page':1,'specHash':p['specHash'],'requestId':'manual-after-timeout'})
        self.assertEqual(self.submitted,[1])

    def test_confirmed_success_survives_backend_job_cache_eviction(self):
        q=self.begin(pageNumbers=[1]);self.tick(q);self.finish();self.tick(q)
        self.jobs.clear()
        p=queue.preview(self.engine,self.store,self.actor,self.request())['preview']
        self.assertEqual(p['completed'],1);self.assertEqual(p['submitCount'],2)

    def test_no_nodes_waits_without_consuming_job_or_approved_budget_then_recovers(self):
        self.engine.design_robot_queue_readiness=lambda actor,model:{'ready':False,'message':'正在等待可用节点'}
        q=self.begin();self.tick(q)
        self.assertEqual(self.submitted,[]);self.assertEqual(self.status(q)['status'],'waiting_service')
        self.assertEqual(self.status(q)['submitted'],0)
        self.engine.design_robot_queue_readiness=lambda actor,model:{'ready':True}
        self.tick(q);self.assertEqual(self.submitted,[1,2])

    def test_explicit_one_page_uncertain_redo_binds_exact_prior_job_and_keeps_audit(self):
        q=self.begin(pageNumbers=[1]);self.tick(q);self.finish('error',outcomeUncertain=True,error='HTTP 502');self.tick(q)
        redo=self.begin(pageNumbers=[1],mode='redo',requestId='confirmed-uncertain-redo',retryUncertainJobId='JOB-1')
        self.tick(redo);self.assertEqual(self.submitted,[1,1])
        state=core.load(self.store,self.actor,self.project['sessionId'])
        self.assertEqual(state['renders']['batch-'+redo['id']+'-1']['replacesUncertainJobId'],'JOB-1')
        self.jobs['JOB-2']['result']={'ok':True,'pending':False,'status':'success'}
        self.tick(redo)
        # A successful confirmed replacement supersedes (but retains) the old
        # ambiguous record, independent of random request-id lexical order.
        state=core.load(self.store,self.actor,self.project['sessionId'])
        replacement=state['renders'].pop('batch-'+redo['id']+'-1');state['renders']['aaa-replacement']=replacement
        old=state['renders'].pop('batch-'+q['id']+'-1');state['renders']['zzz-old-uncertain']=old
        core.save(self.store,self.actor,state)
        preview=queue.preview(self.engine,self.store,self.actor,self.request())['preview']
        self.assertEqual(preview['completed'],1)
