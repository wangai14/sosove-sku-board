from contextlib import ExitStack
from copy import deepcopy
import unittest
from unittest.mock import patch
from sku_board import backend


class RobotRenderRestartTests(unittest.TestCase):
    def test_compaction_preserves_robot_uncertain_and_identity_flags(self):
        job={'status':'error','owner':'alice','payload':{'robotProjectId':'VR-fixture','robotOutcomeUncertain':True,'promptAgentTicket':'ticket'}}
        saved=backend.compact_ai_image_job_for_storage(job)
        self.assertTrue(saved['payload']['robotOutcomeUncertain'])
        self.assertEqual(saved['payload']['robotProjectId'],'VR-fixture')

    def test_runtime_transport_timeout_is_uncertain_for_robot_job(self):
        job={'id':'AIJ-FAKE','owner':'alice','mode':'text','status':'queued','actor':{'username':'alice','role':'admin'},'payload':{'robotProjectId':'VR-fixture'}}
        with ExitStack() as stack:
            stack.enter_context(patch.object(backend,'_AI_IMAGE_JOBS',{'AIJ-FAKE':job}))
            stack.enter_context(patch.object(backend,'_AI_IMAGE_JOB_THREADS',set()))
            stack.enter_context(patch.object(backend,'save_ai_image_jobs_locked'))
            stack.enter_context(patch.object(backend,'log_ai_image_error'))
            stack.enter_context(patch.object(backend,'delete_ai_image_job_files'))
            stack.enter_context(patch.object(backend,'generate_ad_launch_ai_image',side_effect=TimeoutError('connection timeout')))
            backend.run_ai_image_job('AIJ-FAKE')
            self.assertTrue(backend.get_ai_image_job('AIJ-FAKE',{'username':'alice','role':'admin'})['outcomeUncertain'])

    def test_running_robot_image_is_marked_uncertain_not_replayed_on_restart(self):
        records={name:{'id':name,'owner':'alice','status':status,'payload':{'robotProjectId':'VR-fixture'}}
                 for name,status in [('RUNNING','running'),('QUEUED','queued')]}
        with ExitStack() as stack:
            stack.enter_context(patch.object(backend,'_AI_IMAGE_JOBS',{}))
            stack.enter_context(patch.object(backend,'_AI_IMAGE_JOB_THREADS',set()))
            stack.enter_context(patch.object(backend,'load_ai_image_jobs',return_value=deepcopy(records)))
            stack.enter_context(patch.object(backend,'save_ai_image_jobs_locked'))
            stack.enter_context(patch.object(backend,'load_board',return_value={'users':[{'username':'alice','role':'admin','active':True}]}))
            worker=stack.enter_context(patch.object(backend,'start_ai_image_job_worker',return_value=True))
            result=backend.resume_ai_image_jobs(prune_expired=False)
            self.assertEqual([c.args[0] for c in worker.call_args_list],['QUEUED'])
            self.assertEqual(result['resumed'],1)
            job=backend.get_ai_image_job('RUNNING',{'username':'alice','role':'admin'})
            self.assertTrue(job['outcomeUncertain'])

    def test_live_actor_is_resolved_without_saving_credentials(self):
        with patch.object(backend,'load_board',return_value={'users':[{'username':'alice','role':'viewer','active':True}]}):
            with self.assertRaises(ValueError):backend.design_robot_queue_actor('alice')
