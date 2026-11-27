import unittest
from unittest.mock import Mock, patch

from sku_board import backend, image_model_catalog as catalog


class ModelCatalogTests(unittest.TestCase):
    def setUp(self):
        catalog.clear()
        self.addCleanup(catalog.clear)
        self.a = {'id': 'a', 'name': 'A', 'baseUrl': 'https://a.invalid/v1', 'authKey': 'secret-a'}
        self.b = {'id': 'b', 'name': 'B', 'baseUrl': 'https://b.invalid/v1', 'authKey': 'secret-b'}

    def response(self, models):
        import json
        return Mock(status_code=200, iter_content=Mock(return_value=[json.dumps({'data': [{'id': m} for m in models]}).encode()]))

    def test_fetch_filters_deduplicates_and_never_returns_credentials(self):
        with patch('requests.get', return_value=self.response(['gpt-image-2.6', 'gpt-image-2.6', 'gpt-6', 'gemini-3-image', '<script>', 'auto'])) as get:
            result = catalog.fetch([self.a], refresh=True)
        self.assertEqual(result['models'], ['gpt-image-2.6'])
        self.assertEqual(result['status'], 'ok')
        self.assertNotIn('secret-a', str(result))
        self.assertEqual(get.call_args.args[0], 'https://a.invalid/v1/models')
        self.assertFalse(get.call_args.kwargs['allow_redirects'])

    def test_cache_binds_address_and_key_and_error_keeps_stale_models(self):
        with patch('requests.get', return_value=self.response(['gpt-image-2.6'])) as get:
            catalog.fetch([self.a], refresh=True)
            catalog.fetch([self.a])
            self.assertEqual(get.call_count, 1)
        import requests
        with patch('requests.get', side_effect=requests.Timeout('secret-a')):
            result = catalog.fetch([self.a], refresh=True)
            self.assertEqual(result['models'], ['gpt-image-2.6'])
            self.assertEqual(result['status'], 'error')
            self.assertTrue(result['nodes'][0]['stale'])
            self.assertNotIn('secret-a', str(result))
            self.assertEqual(catalog.fetch([{**self.a, 'authKey': 'changed'}])['models'], [])

    def test_partial_empty_and_invalid_catalogs_are_truthful(self):
        def fetch(url, **kwargs):
            return self.response(['gpt-image-2.7']) if '/a.' in url else Mock(status_code=401)
        with patch('requests.get', side_effect=fetch):
            result = catalog.fetch([self.a, self.b], refresh=True)
        self.assertEqual(result['status'], 'partial')
        with patch('requests.get', return_value=Mock(status_code=200, iter_content=Mock(return_value=[b'{"error":"secret"}']))):
            self.assertEqual(catalog.fetch([self.b], refresh=True)['status'], 'error')
        with patch('requests.get', return_value=self.response([])):
            result = catalog.fetch([self.a], refresh=True)
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['models'], [])

    def test_new_model_routes_only_to_advertising_node_including_sync(self):
        with patch('requests.get', side_effect=lambda url, **kw: self.response(['gpt-image-2.7'] if '/b.' in url else ['gpt-image-2'])):
            selected = backend.chatgpt2api_nodes_for_model([self.a, self.b], 'gpt-image-2.7')
            self.assertEqual([n['id'] for n in selected], ['b'])
            with patch.object(backend, 'chatgpt2api_service_nodes', return_value=[self.a, self.b]):
                self.assertEqual(backend.chatgpt2api_sync_image_node('gpt-image-2.7')['id'], 'b')
        with patch('requests.get', return_value=self.response(['gpt-image-2'])):
            with self.assertRaisesRegex(ValueError, 'IMAGE_MODEL_UNAVAILABLE'):
                backend.chatgpt2api_nodes_for_model([self.a], 'gpt-image-9')

    def test_endpoint_permissions_and_disabled_config(self):
        with patch.object(backend, 'can_use_ai_image', return_value=False), patch('requests.get') as get:
            with self.assertRaises(PermissionError):
                backend.get_ai_image_models({}, refresh=True)
            get.assert_not_called()
        with patch.object(backend, 'can_use_ai_image', return_value=True), patch.object(backend, 'chatgpt2api_service_nodes', side_effect=ValueError()):
            self.assertEqual(backend.get_ai_image_models({})['catalog']['status'], 'disabled')

    def test_dynamic_model_exact_id_and_node_are_preserved_in_dispatch(self):
        with patch('requests.get', side_effect=lambda url, **kw: self.response(['gpt-image-2.7'] if '/b.' in url else ['gpt-image-2'])), patch.object(
            backend, 'chatgpt2api_service_nodes', return_value=[self.a, self.b]
        ), patch.object(backend, '_generate_images_via_chatgpt2api_tasks_single', return_value=[(b'fixture', 'image/png')]) as generate:
            backend._dispatch_images_via_chatgpt2api_tasks(prompt='fixture', model='gpt-image-2.7', size='750x1000', count=1)
        self.assertEqual(generate.call_args.kwargs['model'], 'gpt-image-2.7')
        self.assertEqual(generate.call_args.kwargs['service_node']['id'], 'b')
        # Existing manually supplied provider aliases keep their original path.
        self.assertEqual(backend.chatgpt2api_nodes_for_model([self.a], 'custom-provider-alias'), [self.a])

    def test_bounds_invalid_ids_and_stale_catalog_cannot_authorize_submission(self):
        with patch('requests.get', return_value=self.response(['gpt-image-' + str(i) for i in range(600)])):
            result = catalog.fetch([self.a], refresh=True)
            self.assertTrue(result['nodes'][0]['truncated'])
            self.assertEqual(len(result['models']), 512)
        import requests
        with patch('requests.get', side_effect=requests.Timeout):
            catalog.fetch([self.a], refresh=True)
            supported, result = catalog.supported_nodes([self.a], 'gpt-image-1')
            self.assertEqual(supported, [])
        huge = Mock(status_code=200, iter_content=Mock(return_value=[b'x' * (2 * 1024 * 1024 + 1)]))
        with patch('requests.get', return_value=huge):
            self.assertEqual(catalog.fetch([self.b], refresh=True)['status'], 'error')
        for invalid in ('gpt-image-2\n', 'gpt-image-' + 'x' * 80, '<img src=x>', None, 42):
            self.assertFalse(catalog.recognized(invalid))

    def test_authenticated_http_route_and_refresh_flag(self):
        import threading
        import json
        from http.client import HTTPConnection
        from http.server import ThreadingHTTPServer
        from sku_board import server
        def auth(token):
            return {'user': {'role': 'viewer' if token == 'viewer' else 'admin'} if token else None}
        with patch.object(server, 'auth_state', side_effect=auth), patch.object(
            backend, 'chatgpt2api_service_nodes', return_value=[self.a]
        ), patch('requests.get', return_value=self.response(['gpt-image-2.8'])) as get:
            httpd = ThreadingHTTPServer(('127.0.0.1', 0), server.SkuBoardHandler)
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            def call(token=''):
                conn = HTTPConnection(*httpd.server_address, timeout=5)
                try:
                    conn.request('GET', '/api/sku-board/ai-image-models?refresh=1', headers={'Cookie': 'sku_board_session=' + token})
                    r = conn.getresponse()
                    return r.status, json.loads(r.read())
                finally:
                    conn.close()
            try:
                self.assertEqual(call()[0], 401)
                self.assertEqual(call('viewer')[0], 403)
                get.assert_not_called()
                status, body = call('admin')
                self.assertEqual(status, 200)
                self.assertEqual(body['catalog']['models'], ['gpt-image-2.8'])
                self.assertNotIn('secret-a', str(body))
            finally:
                httpd.shutdown()
                httpd.server_close()
                thread.join(timeout=5)


if __name__ == '__main__':
    unittest.main()
