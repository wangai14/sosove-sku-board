import unittest
from unittest.mock import Mock, patch

from sku_board import backend
from sku_board.visual_agents.failures import describe


ERROR = ('upstream 400: {"code":11128,"msg":"conversation id missing",'
         '"requestId":"fixture-request-id","displayMsg":{"en":"Request blocked. Please send it again"},'
         '"displayTips":{"en":"This call failed channel verification, possibly because it was not sent from an official client."}}')


class DirectorSessionFailureTests(unittest.TestCase):
    def test_real_response_keeps_channel_reason_instead_of_truncated_json(self):
        response = Mock(ok=False, status_code=400)
        response.json.return_value = {'error': {'message': ERROR}}
        settings = {'baseUrl':'https://fixture.invalid/v1','apiKey':'fixture-key','model':'fixture','timeout':5}
        with patch.object(backend.image_cancellation,'post',return_value=response):
            with self.assertRaises(ValueError) as caught:
                backend.invoke_ai_director_chat_once(settings,[{'role':'user','content':'test'}])
        message = str(caught.exception)
        self.assertIn('渠道校验',message)
        self.assertIn('11128',message)
        self.assertNotIn('fixture-key',message)

    def test_session_rejection_does_not_resubmit_same_endpoint_with_fallback_name(self):
        settings = {'model':'primary','fallbackModels':['backup'],'timeout':30}
        with patch.object(backend,'invoke_ai_director_chat_once',side_effect=ValueError(ERROR)) as request:
            with self.assertRaises(ValueError) as caught:
                backend.invoke_ai_director_chat(settings,[{'role':'user','content':'test'}])
        self.assertEqual(request.call_count,1)
        self.assertIn('上游会话',str(caught.exception))
        self.assertTrue(backend.ai_director_last_call_info(settings)['sessionBlocked'])

    def test_failure_advice_points_to_director_gateway_and_preserves_tasks(self):
        detail=describe(ERROR)
        self.assertEqual(detail['codes'],['upstream_session'])
        self.assertFalse(detail['automaticRetry'])
        self.assertIn('渠道',detail['actions'][0])
        self.assertNotIn('上传',detail['actions'][0])

    def test_other_http400_keeps_configured_model_fallback(self):
        settings = {'model':'primary','fallbackModels':['backup'],'timeout':30}
        with patch.object(backend,'invoke_ai_director_chat_once',side_effect=[ValueError('HTTP 400: unknown model'),('{"ok":true}',1)]) as request:
            self.assertEqual(backend.invoke_ai_director_chat(settings,[])[0],'{"ok":true}')
        self.assertEqual(request.call_count,2)


if __name__=='__main__':
    unittest.main()
