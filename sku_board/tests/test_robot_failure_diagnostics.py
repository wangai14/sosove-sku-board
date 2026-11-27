import json
from unittest.mock import Mock
from sku_board import design_robot as robot
from sku_board.tests import test_design_robot as fixtures


class RobotFailureDiagnosticsTests(fixtures.DesignRobotTests):
    def test_failed_tool_retains_actionable_error_without_secrets(self):
        self.engine.load_ai_director_settings = lambda: {'enabled': True, 'visionEnabled': True,
            'model': 'fixture', 'apiKey': 'fixture-secret-123456', 'baseUrl': 'https://node.example/v1'}
        self.engine.invoke_ai_director_chat.side_effect = ValueError(
            'HTTP 429 model route at https://node.example/v1 Authorization: Bearer fixture-secret-123456')
        with self.assertRaises(ValueError) as caught:self.turn('analyze_images', [])
        self.assertNotIn('fixture-secret',str(caught.exception))
        saved = robot.read(self.store, self.actor, self.project['sessionId'])
        event = saved['events'][-1]
        self.assertIn('HTTP 429', event['error'])
        self.assertNotIn('fixture-secret', event['error'])
        self.assertNotIn('node.example', event['error'])
        self.assertEqual(event['failureAdvice']['codes'], ['rate_limit'])
        self.assertTrue(robot.load(self.store, self.actor, saved['sessionId'])['pendingOperations'])
        self.engine.start_ai_image_job.assert_not_called()

    def test_color_error_reports_selected_sku_and_allowed_sources_without_relaxing_guard(self):
        from sku_board import robot_detail_policy as policy
        from sku_board.tests.test_robot_execution_contract import ExecutionContractTests
        state=ExecutionContractTests().state()
        with self.assertRaises(ValueError) as caught:
            policy.validate_plan_sources(state,{'variantIds':['black'],'evidence':'Image 2 waist','sellingPoints':[]})
        self.assertIn('black',str(caught.exception))
        self.assertIn('3',str(caught.exception))
        self.assertIn('beige',str(caught.exception))

    def test_failed_storyboard_draft_is_retained_for_targeted_retry(self):
        bad = fixtures.board();bad['pages'] = bad['pages'][:1]
        bad['pages'][0]['sellingPoints'] = []
        self.answers = [fixtures.analysis(), bad]
        with self.assertRaises(ValueError):self.turn('plan_storyboard', [])
        state = robot.load(self.store, self.actor, self.project['sessionId'])
        self.assertEqual(state['storyboardProgress'].get('invalidDrafts', {}).get('1'), bad['pages'][0])
        self.assertEqual(state['storyboardProgress']['pages'], {})
        self.answers = [fixtures.board()]
        self.turn('plan_storyboard', [])
        context = json.loads(self.engine.invoke_ai_director_chat.call_args.args[1][1]['content'][0]['text'])
        self.assertEqual(context['previousInvalidDrafts'][0]['page'], 1)
        self.assertIn('sourceBindingGuide', context)
        self.engine.start_ai_image_job.assert_not_called()
