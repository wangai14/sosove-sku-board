from contextlib import ExitStack
import unittest
from unittest.mock import patch
from sku_board import backend


class RobotTransportSafetyTests(unittest.TestCase):
    def test_readiness_reprobes_only_when_all_nodes_unavailable_and_throttles(self):
        with ExitStack() as stack:
            stack.enter_context(patch.object(backend,'await_ai_image_health_monitor_ready'))
            stack.enter_context(patch.object(backend,'chatgpt2api_service_nodes',return_value=[{'id':'node'}]))
            stack.enter_context(patch.object(backend,'_AI_IMAGE_NODE_RUNTIME_STATS',{'node':{'healthStatus':'error'}}))
            stack.enter_context(patch.object(backend,'_ROBOT_QUEUE_HEALTH_CHECKED',0))
            probe=stack.enter_context(patch.object(backend,'check_ai_image_service'))
            actor={'username':'test','role':'admin'}
            self.assertFalse(backend.design_robot_queue_readiness(actor,'gpt-image-2.5-sunburst')['ready'])
            self.assertFalse(backend.design_robot_queue_readiness(actor,'gpt-image-2.5-sunburst')['ready'])
            self.assertEqual(probe.call_count,1)
            backend._AI_IMAGE_NODE_RUNTIME_STATS['node'].update(healthStatus='ok',accountPoolTotal=5,accountPoolReady=2)
            self.assertTrue(backend.design_robot_queue_readiness(actor,'gpt-image-2.5-sunburst')['ready'])
            self.assertEqual(probe.call_count,1)

    def test_robot_signed_prompt_uses_single_paid_attempt_without_rewriting_prompt(self):
        prompt='Create one ecommerce main image. Exact signed prompt.'
        with patch.object(backend,'generate_images_via_chatgpt2api_tasks',side_effect=ValueError('HTTP 502 connection reset')) as dispatch:
            with self.assertRaises(ValueError):
                backend.generate_ai_image_tasks_with_transient_retry(actor={'role':'admin'},prompt=prompt,model='gpt-image-2.5-sunburst',size='1500x2000',count=1,single_submission=True)
        self.assertEqual(dispatch.call_count,1);self.assertEqual(dispatch.call_args.kwargs['prompt'],prompt)

    def test_robot_never_starts_a_hedge_on_dead_adjacent_backup(self):
        nodes=[{'id':'healthy-primary'},{'id':'dead-adjacent'},{'id':'healthy-other'}]
        with ExitStack() as stack:
            stack.enter_context(patch.object(backend,'chatgpt2api_service_nodes',return_value=nodes))
            stack.enter_context(patch.object(backend,'reserve_ai_image_generation_nodes',return_value=([0],{0})))
            stack.enter_context(patch.object(backend,'record_ai_image_node_runtime'))
            single=stack.enter_context(patch.object(backend,'_generate_images_via_chatgpt2api_tasks_single',side_effect=ValueError('HTTP 502 gateway')))
            with self.assertRaises(ValueError):backend._dispatch_images_via_chatgpt2api_tasks(prompt='signed robot prompt',model='gpt-image-2.5-sunburst',size='1500x2000',count=1,single_submission=True)
            self.assertEqual(single.call_count,1)

    def test_proven_pre_dispatch_node_block_is_not_an_ambiguous_paid_outcome(self):
        job={'id':'AIJ-FAKE','owner':'alice','mode':'text','status':'queued','actor':{'username':'alice','role':'admin'},'payload':{'robotProjectId':'VR-fixture'}}
        with ExitStack() as stack:
            stack.enter_context(patch.object(backend,'_AI_IMAGE_JOBS',{'AIJ-FAKE':job}))
            stack.enter_context(patch.object(backend,'_AI_IMAGE_JOB_THREADS',set()))
            for name in ('save_ai_image_jobs_locked','log_ai_image_error','delete_ai_image_job_files'):stack.enter_context(patch.object(backend,name))
            stack.enter_context(patch.object(backend,'generate_ad_launch_ai_image',side_effect=ValueError('[IMAGE_NODES_UNAVAILABLE] 请恢复节点连接；本次未分配远端生图请求。')))
            backend.run_ai_image_job('AIJ-FAKE')
            self.assertFalse(backend.get_ai_image_job('AIJ-FAKE',{'username':'alice','role':'admin'})['outcomeUncertain'])
