"""Exercise the same durable step API used by the main-panel Generate button."""
from copy import deepcopy
import json
import unittest

from sku_board import design_robot as robot, robot_main_panel as bridge
from sku_board.tests import test_design_robot as fixtures


class AutomaticRecoveryTests(unittest.TestCase):
    setUp = fixtures.DesignRobotTests.setUp
    invoke = fixtures.DesignRobotTests.invoke

    def bind(self, count=6):
        result = bridge.create(self.store, self.actor, {
            'suiteKey': 'jp-landing-page-25', 'clientKey': 'recovery-test',
            'suiteBrief': 'Only the supplied green garment.', 'mainCount': 10 if count == 15 else 4,
            'detailCount': 5 if count == 15 else 2, 'size': '1500x2000',
            'referenceBindings': [{'index': 1, 'role': 'product'}],
        }, self.images, 'fixture')
        self.query = {'sessionId': result['project']['sessionId'],
                      'signature': result['binding']['signature']}
        return result

    def advance(self, request):
        return bridge.step(self.engine, self.store, self.actor,
                           {**self.query, 'requestId': request})

    def prepare_board(self):
        self.bind()
        self.advance('analysis')
        first, second = fixtures.board(6), fixtures.board(6)
        first['pages'], second['pages'] = first['pages'][:4], second['pages'][4:]
        self.answers = [first, second]
        self.advance('map-1')
        self.advance('map-2')

    def test_timeout_shrinks_next_checkpoint_and_preserves_completed_pages(self):
        self.bind()
        self.advance('analysis')
        calls = []
        def director(settings, messages):
            context = json.loads(messages[1]['content'][0]['text'])
            numbers = context['pageNumbers']
            calls.append(numbers)
            if len(calls) == 1:
                raise ValueError('AI director request timed out')
            data = fixtures.board(6)
            data['pages'] = [p for p in data['pages'] if p['page'] in numbers]
            return json.dumps(data), 1
        self.engine.invoke_ai_director_chat.side_effect = director
        failed = self.advance('map-1')
        self.assertEqual(failed['error'], '')
        self.assertTrue(failed['repairPending'])
        self.advance('map-1')  # duplicate HTTP step: no duplicate provider call
        self.assertEqual(len(calls), 1)
        self.advance('map-2')
        state = robot.load(self.store, self.actor, self.query['sessionId'])
        self.assertEqual(sorted(state['storyboardProgress']['pages']), ['1', '2'])
        saved = deepcopy(state['storyboardProgress']['pages'])
        self.advance('map-3')
        state = robot.load(self.store, self.actor, self.query['sessionId'])
        self.assertEqual(calls, [[1, 2, 3, 4], [1, 2], [3, 4]])
        self.assertEqual({k: state['storyboardProgress']['pages'][k] for k in saved}, saved)
        self.engine.start_ai_image_job.assert_not_called()

    def test_authentication_error_stops_without_automatic_recovery(self):
        self.bind()
        self.advance('analysis')
        self.engine.invoke_ai_director_chat.side_effect = ValueError('HTTP 401 invalid API key')
        result = self.advance('map')
        self.assertTrue(result['error'])
        self.assertFalse(result.get('repairPending', False))
        self.engine.start_ai_image_job.assert_not_called()

    def test_timeout_budget_survives_new_http_tokens(self):
        self.bind()
        self.advance('analysis')
        calls = []
        def director(settings, messages):
            calls.append(json.loads(messages[1]['content'][0]['text'])['pageNumbers'])
            raise ValueError('AI director request timed out')
        self.engine.invoke_ai_director_chat.side_effect = director
        for key in ('first', 'second'):
            self.assertTrue(self.advance(key).get('repairPending'))
        result = self.advance('third')
        self.assertTrue(result['error'])
        self.assertFalse(result.get('repairPending', False))
        self.assertEqual(calls, [[1, 2, 3, 4], [1, 2], [1]])
        self.engine.start_ai_image_job.assert_not_called()

    def test_storyboard_schema_repair_retains_good_siblings(self):
        self.bind()
        self.advance('analysis')
        data = fixtures.board(6)
        data['pages'] = data['pages'][:4]
        data['pages'][1].pop('mood')
        self.answers = [data]
        result = self.advance('map-invalid')
        self.assertEqual(result['error'], '')
        self.assertTrue(result.get('repairPending'))
        sid = self.query['sessionId']
        before = deepcopy(robot.load(self.store, self.actor, sid)['storyboardProgress']['pages'])
        calls = []
        def director(settings, messages):
            c = json.loads(messages[1]['content'][0]['text'])
            calls.append(c['pageNumbers'])
            board = fixtures.board(6)
            board['pages'] = [p for p in board['pages'] if p['page'] in c['pageNumbers']]
            return json.dumps(board), 1
        self.engine.invoke_ai_director_chat.side_effect = director
        self.advance('map-repair')
        self.assertEqual(calls, [[2]])
        after = robot.load(self.store, self.actor, sid)['storyboardProgress']['pages']
        self.assertEqual({k: after[k] for k in before}, before)

    def test_unknown_sku_and_provider_configuration_are_not_auto_retried(self):
        self.bind()
        self.advance('analysis')
        for i, message in enumerate(('HTTP 429 rate limit', 'HTTP 402 insufficient balance',
                'HTTP 400 unknown provider for model X; fallback timed out',
                '本页配色仍待确认，请补充原图或选择已确认SKU：white')):
            with self.subTest(message=message):
                self.engine.invoke_ai_director_chat.side_effect = ValueError(message)
                result = self.advance('stop-' + str(i))
                self.assertTrue(result['error'])
                self.assertFalse(result.get('repairPending', False))

    def test_prompt_timeout_reduces_batch_without_touching_saved_hashes_or_renders(self):
        self.prepare_board()
        self.advance('prompts-1')
        sid = self.query['sessionId']
        state = robot.load(self.store, self.actor, sid)
        saved = deepcopy(state['pages'])
        state['accepted'] = {'1': state['pages']['1']['specHash']}
        state['renders'] = {'immutable-old-render': {'page': 1, 'status': 'success', 'jobId': 'saved-job'}}
        robot.save(self.store, self.actor, state)
        calls = []
        def director(settings, messages):
            c = json.loads(messages[1]['content'][0]['text'])
            calls.append(c['pageNumbers'])
            if len(calls) == 1:
                raise ValueError('HTTP 504 gateway timeout')
            return json.dumps({'pages': [fixtures.page(n) for n in c['pageNumbers']]}), 1
        self.engine.invoke_ai_director_chat.side_effect = director
        self.assertTrue(self.advance('prompts-2').get('repairPending'))
        self.advance('prompts-3')
        after = robot.load(self.store, self.actor, sid)
        self.assertEqual(calls, [[4, 5, 6], [4]])
        self.assertEqual({k: after['pages'][k] for k in saved}, saved)
        self.assertEqual(after['accepted'], state['accepted'])
        self.assertEqual(after['renders'], state['renders'])
        self.engine.start_ai_image_job.assert_not_called()

    def test_validation_budget_is_replayed_without_recalling_provider(self):
        self.prepare_board()
        calls = []
        def director(settings, messages):
            c = json.loads(messages[1]['content'][0]['text'])
            calls.append(c['pageNumbers'])
            rows = [fixtures.page(n) for n in c['pageNumbers']]
            for row in rows:
                row['mustPreserve']={'invalid':'explicit constraint object'}
            return json.dumps({'pages': rows}), 1
        self.engine.invoke_ai_director_chat.side_effect = director
        self.assertTrue(self.advance('p1').get('repairPending'))
        self.assertTrue(self.advance('p2').get('repairPending'))
        terminal = self.advance('p3')
        self.assertTrue(terminal['error'])
        replay = self.advance('p3')
        self.assertEqual(replay['error'], terminal['error'])
        self.assertEqual(len(calls), 3)
        self.assertTrue(replay['recoveryManaged'])

    def test_entire_fifteen_page_button_flow_recovers_without_manual_state_edits(self):
        self.bind(15)
        timed_out = set()
        invalid_once = set()
        completed = {'plan_storyboard': set(), 'write_page_prompts': set()}
        calls = []
        def director(settings, messages):
            c = json.loads(messages[1]['content'][0]['text'])
            tool = c['tool']
            calls.append(tool)
            if tool == 'analyze_images':
                return json.dumps(fixtures.analysis()), 1
            numbers = c['pageNumbers']
            self.assertFalse(completed[tool].intersection(numbers), 'saved siblings must not be regenerated')
            if tool not in timed_out:
                timed_out.add(tool)
                raise ValueError('director timed out')
            data = fixtures.board(15) if tool == 'plan_storyboard' else {'pages': [fixtures.page(n) for n in numbers]}
            data['pages'] = [p for p in data['pages'] if p['page'] in numbers]
            for p in data['pages']:
                if p['page'] == 5 and tool not in invalid_once:
                    p.pop('mood' if tool == 'plan_storyboard' else 'mustPreserve')
                    invalid_once.add(tool)
                else:
                    completed[tool].add(p['page'])
            return json.dumps(data), 1
        self.engine.invoke_ai_director_chat.side_effect = director
        for i in range(60):
            result = self.advance(f'full-{i}')
            self.assertEqual(result['error'], '')
            if result['ready']:
                break
        self.assertTrue(result['ready'])
        self.assertEqual([p['page'] for p in result['suitePages']], list(range(1, 16)))
        self.assertEqual(calls.count('analyze_images'), 1)
        self.engine.start_ai_image_job.assert_not_called()


class CitedSourceRecoveryTests(unittest.TestCase):
    def state(self):
        from sku_board.tests.test_robot_execution_contract import ExecutionContractTests
        return ExecutionContractTests().state()

    def test_explicit_same_sku_citation_is_bound_even_if_writer_omits_list_item(self):
        from sku_board import robot_detail_policy as policy
        state = self.state()
        row = {**fixtures.page(1), 'kind': 'editorial', 'hasHuman': False, 'variantIds': ['beige']}
        row['imagePrompt'] += ' Macro seam evidence from Image 2.'
        original = deepcopy(row)
        refs, prompt = policy.compile_references(state, row, {'productReferenceIndexes': [1]})
        self.assertEqual([r['sourceIndex'] for r in refs], [1, 2])
        self.assertIn('Image 2', prompt)
        self.assertEqual(row, original)

    def test_citations_do_not_promote_wrong_sku_person_or_unknown_source(self):
        from sku_board import robot_detail_policy as policy
        for index in (3, 4, 99):
            with self.subTest(index=index):
                row = {**fixtures.page(1), 'kind': 'editorial', 'hasHuman': False, 'variantIds': ['beige']}
                row['imagePrompt'] += f' Macro seam evidence from Image {index}.'
                with self.assertRaises(ValueError):
                    policy.compile_references(self.state(), row, {'productReferenceIndexes': [1]})


if __name__ == '__main__':
    unittest.main()
