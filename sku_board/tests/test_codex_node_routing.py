"""Codex model routing must not fall back to Web-only image nodes."""
import unittest
from unittest.mock import patch

from sku_board import backend


class CodexNodeRoutingTests(unittest.TestCase):
    def setUp(self):
        backend.reset_ai_image_node_runtime_stats()
        self.addCleanup(backend.reset_ai_image_node_runtime_stats)
        self.web = {'id': 'web', 'name': 'Web only', 'baseUrl': 'https://web.invalid/v1'}
        self.codex = {'id': 'codex', 'name': 'Codex ready', 'baseUrl': 'https://codex.invalid/v1'}
        for node, models in ((self.web, ['gpt-image-2']), (self.codex, ['codex-gpt-image-2'])):
            backend.record_ai_image_node_health({
                'id': node['id'], 'status': 'ok', 'models': models,
                'modelsHttpStatus': 200, 'accountPoolReady': 1,
            })

    def dispatch(self, nodes, **kwargs):
        with patch.object(backend, 'chatgpt2api_service_nodes', return_value=nodes):
            return backend._dispatch_images_via_chatgpt2api_tasks(
                prompt='Generate a kitten', model='codex-gpt-image-2', size='750x1000',
                count=1, **kwargs,
            )

    def test_selected_codex_never_reaches_web_only_node_including_affinity(self):
        for affinity in ('', 'product-identity'):
            with self.subTest(affinity=affinity), patch.object(
                backend, '_generate_images_via_chatgpt2api_tasks_single', return_value=[(b'image', 'image/png')]
            ) as generate:
                self.assertTrue(self.dispatch([self.web, self.codex], node_affinity_key=affinity))
                self.assertEqual([c.kwargs['service_node']['id'] for c in generate.call_args_list], ['codex'])
                self.assertEqual(generate.call_args.kwargs['model'], 'codex-gpt-image-2')

    def test_all_web_only_nodes_fail_before_any_paid_submission(self):
        with patch.object(backend, '_generate_images_via_chatgpt2api_tasks_single') as generate:
            with self.assertRaisesRegex(ValueError, '不支持.*codex-gpt-image-2'):
                self.dispatch([self.web])
            generate.assert_not_called()

    def test_unknown_catalog_is_probed_without_creating_an_image(self):
        backend.reset_ai_image_node_runtime_stats()
        from unittest.mock import Mock
        response = Mock(ok=True)
        response.json.return_value = {'data': [{'id': 'codex-gpt-image-2'}]}
        with patch('requests.get', return_value=response) as get, patch.object(
            backend, '_generate_images_via_chatgpt2api_tasks_single', return_value=[(b'image', 'image/png')]
        ) as generate:
            self.assertTrue(self.dispatch([self.codex]))
            self.assertTrue(get.call_args.args[0].endswith('/models'))
            generate.assert_called_once()

    def test_failed_catalog_probe_does_not_assume_codex_support(self):
        backend.reset_ai_image_node_runtime_stats()
        import requests
        with patch('requests.get', side_effect=requests.Timeout), patch.object(
            backend, '_generate_images_via_chatgpt2api_tasks_single'
        ) as generate:
            with self.assertRaisesRegex(ValueError, 'codex-gpt-image-2'):
                self.dispatch([self.codex])
            generate.assert_not_called()

    def test_capacity_error_code_survives_generic_upstream_message(self):
        task = {'public_error': 'The image generation tool encountered an error. Please try again.',
                'error_code': 'no_available_account'}
        self.assertIn('no_available_account', backend.chatgpt2api_task_error(task))

    def test_sync_fallback_also_selects_a_codex_capable_node(self):
        with patch.object(backend, 'chatgpt2api_service_nodes', return_value=[self.web, self.codex]):
            self.assertEqual(backend.chatgpt2api_sync_image_node('codex-gpt-image-2')['id'], 'codex')

    def test_codex_requests_wait_for_the_running_request_and_cancel_before_submit(self):
        backend._AI_IMAGE_CODEX_REQUEST_LOCK.acquire()
        try:
            with patch.object(backend.image_cancellation, 'check', side_effect=backend.image_cancellation.OperationCancelled('cancelled')):
                with self.assertRaises(backend.image_cancellation.OperationCancelled):
                    with backend.ai_image_model_request_slot('codex-gpt-image-2'):
                        self.fail('Cancelled waiter acquired the generation slot')
        finally:
            backend._AI_IMAGE_CODEX_REQUEST_LOCK.release()
        with backend.ai_image_model_request_slot('codex-gpt-image-2'):
            self.assertTrue(backend._AI_IMAGE_CODEX_REQUEST_LOCK.locked())
        self.assertFalse(backend._AI_IMAGE_CODEX_REQUEST_LOCK.locked())


if __name__ == '__main__':
    unittest.main()
