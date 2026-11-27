import unittest
import json
import os
from unittest.mock import Mock, patch

from sku_board import backend


class DirectorEmptyOutputRecoveryTests(unittest.TestCase):
    def response(self, content, finish):
        response = Mock(ok=True)
        response.json.return_value = {
            'choices': [{'message': {'content': content}, 'finish_reason': finish}],
        }
        return response

    def settings(self, budget=5000):
        return {'baseUrl': 'http://director.test/v1', 'apiKey': 'fixture-only',
                'model': 'gpt-5.6-terra', '_singleModel': True,
                'timeout': 30, '_maxOutputTokens': budget}

    def test_empty_length_response_recovers_on_same_model_with_more_output_room(self):
        session = Mock()
        session.post.side_effect = [self.response('', 'length'), self.response('{"pages":[]}', 'stop')]
        settings = self.settings()
        with patch('requests.Session', return_value=session):
            content, _ = backend.invoke_ai_director_chat(settings, [{'role': 'user', 'content': 'Return JSON'}])
        self.assertEqual(content, '{"pages":[]}')
        requests = [call.kwargs['json'] for call in session.post.call_args_list]
        self.assertEqual([r['model'] for r in requests], ['gpt-5.6-terra'] * 2)
        self.assertEqual([r['max_tokens'] for r in requests], [5000, 10000])
        self.assertEqual(settings['_maxOutputTokens'], 5000)
        self.assertEqual(settings['_lastDirectorCall']['attempts'][0]['status'], 'output-budget-retry')

    def test_budget_recovery_is_bounded_to_one_retry(self):
        session = Mock()
        session.post.return_value = self.response('', 'length')
        with patch('requests.Session', return_value=session), self.assertRaises(ValueError):
            backend.invoke_ai_director_chat(self.settings(), [{'role': 'user', 'content': 'Return JSON'}])
        self.assertEqual(session.post.call_count, 2)

    def test_other_empty_responses_and_maximum_budget_are_not_replayed(self):
        for budget, finish in ((5000, 'stop'), (12000, 'length')):
            with self.subTest(budget=budget, finish=finish):
                session = Mock()
                session.post.return_value = self.response('', finish)
                with patch('requests.Session', return_value=session), self.assertRaises(ValueError):
                    backend.invoke_ai_director_chat(self.settings(budget), [{'role': 'user', 'content': 'Return JSON'}])
                self.assertEqual(session.post.call_count, 1)

    def test_explicit_low_reasoning_is_forwarded_for_gpt_authoring_only(self):
        for model, effort, expected in (('gpt-5.6-terra', 'low', 'low'),
                                       ('gpt-5.6-terra', None, None),
                                       ('other-provider', 'low', None)):
            with self.subTest(model=model, effort=effort):
                session = Mock()
                session.post.return_value = self.response('{"ok":true}', 'stop')
                settings = {**self.settings(), 'model': model, '_reasoningEffort': effort}
                with patch('requests.Session', return_value=session):
                    backend.invoke_ai_director_chat_once(settings, [{'role': 'user', 'content': 'Return JSON'}])
                self.assertEqual(session.post.call_args.kwargs['json'].get('reasoning_effort'), expected)

    def test_cod_authoring_reserves_budget_for_reasoning_and_complete_page_layers(self):
        layers = {field: 'Concrete page-specific direction.' for field in backend.AI_IMAGE_JP_COMPANY_PROMPT_LAYER_FIELDS}
        response = json.dumps({'pages': [{'page': 1, 'visualEnhancement': {
            'camera': '50mm eye level', 'companyPromptLayers': layers}}]})
        with patch.dict(os.environ, {}, clear=True), patch.object(
                backend, 'invoke_ai_director_chat', return_value=(response, 10)) as invoke:
            backend.refine_ai_director_page_visuals(self.settings(),
                [{'page': 1, 'focus': 'V-neck dress', 'scene': 'Studio'}],
                {'productSummary': 'Black V-neck dress'}, backend.AI_IMAGE_COD_SUITE_KEY, 'DE', None)
        self.assertEqual(invoke.call_args.args[0]['_maxOutputTokens'], 12000)
        self.assertEqual(invoke.call_args.args[0]['_reasoningEffort'], 'low')
