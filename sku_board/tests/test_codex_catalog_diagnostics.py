import unittest
from unittest.mock import Mock, patch
import requests
from sku_board import backend


class CatalogDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        backend.reset_ai_image_node_runtime_stats()
        self.addCleanup(backend.reset_ai_image_node_runtime_stats)
        self.node={'id':'fixture','name':'Fixture','baseUrl':'https://fixture.invalid/v1','authKey':'fixture-secret'}

    def test_confirmed_missing_model_is_distinct_from_a_probe_failure(self):
        response=Mock(ok=True,status_code=200)
        response.json.return_value={'data':[{'id':'gpt-image-2.5-sunburst'},{'id':'gpt-image-2'}]}
        with patch('requests.get',return_value=response), self.assertRaises(ValueError) as caught:
            backend.chatgpt2api_nodes_for_model([self.node],'codex-gpt-image-2')
        message=str(caught.exception)
        self.assertIn('IMAGE_MODEL_UNAVAILABLE',message)
        self.assertIn('gpt-image-2.5-sunburst',message)
        self.assertNotIn('fixture-secret',message)

    def test_auth_and_timeout_report_unconfirmed_instead_of_false_no_support(self):
        response=Mock(ok=False,status_code=401);response.json.return_value={'error':'invalid key'}
        for result in (response,requests.Timeout('fixture timeout')):
            with self.subTest(kind=type(result).__name__):
                kwargs={'side_effect':result} if isinstance(result,Exception) else {'return_value':result}
                with patch('requests.get',**kwargs),self.assertRaises(ValueError) as caught:
                    backend.chatgpt2api_nodes_for_model([self.node],'codex-gpt-image-2')
                self.assertIn('IMAGE_MODEL_UNCONFIRMED',str(caught.exception))
                self.assertNotIn('fixture-secret',str(caught.exception))

    def test_late_catalog_entry_is_not_lost_and_exact_model_remains_required(self):
        response=Mock(ok=True,status_code=200)
        response.json.return_value={'data':[{'id':f'other-{i}'} for i in range(20)]+[{'id':'codex-gpt-image-2'}]}
        with patch('requests.get',return_value=response):
            self.assertEqual(backend.chatgpt2api_nodes_for_model([self.node],'codex-gpt-image-2'),[self.node])
        self.assertEqual(backend.chatgpt2api_nodes_for_model([self.node],'gpt-image-2'),[self.node])


if __name__=='__main__':unittest.main()
