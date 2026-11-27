"""Public knowledge boundaries; all files/models are isolated fixtures."""
from copy import deepcopy
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from sku_board import obsidian_knowledge as kb, design_robot as robot, robot_knowledge as memory
from sku_board.tests import test_obsidian_knowledge as kb_fixtures
from sku_board.tests import test_design_robot as fixtures


class RetrievalTraceTests(unittest.TestCase):
    setUp = kb_fixtures.KnowledgeTests.setUp
    note = kb_fixtures.KnowledgeTests.note
    def test_page_matches_explain_selection_and_scope_only_requested_pages(self):
        self.note('hero-method', body='Hero figure and copy separation.', slots='hero')
        self.note('fabric-method', body='Macro side light.', slots='material')
        self.note('unreviewed', body='MUST NOT ENTER', slots='all', status='pending')
        snapshot = kb.retrieve(self.pages, {'productSummary': '阔腿裤'})
        original = deepcopy(snapshot)
        report = kb.public_report(snapshot)
        page = next(p for p in report['pageSources'] if p['page'] == 16)
        self.assertEqual(page['slot'], 'material')
        self.assertIn('版位匹配：material', page['matches'][0]['reasons'])
        self.assertEqual(next(p for p in report['pageSources'] if p['page'] == 18)['skipReason'], 'text_free')
        context = kb.page_context(snapshot, [16, 18])
        self.assertEqual([p['page'] for p in context['pageSources']], [16, 18])
        self.assertEqual([s['title'] for s in context['sources']], ['fabric-method'])
        self.assertEqual(context['fingerprint'], snapshot['fingerprint'])
        self.assertNotIn('MUST NOT ENTER', json.dumps(context))
        self.assertEqual(snapshot, original)


class PlanningTraceTests(unittest.TestCase):
    invoke = fixtures.DesignRobotTests.invoke
    turn = fixtures.DesignRobotTests.turn

    def setUp(self):
        fixtures.DesignRobotTests.setUp(self)
        self.root = Path(self.temp.name) / 'vault' / 'knowledge'
        self.root.mkdir(parents=True)
        data = Path(self.temp.name) / 'settings'
        data.mkdir()
        (data / 'obsidian_knowledge_settings.json').write_text(json.dumps({
            'enabled': True, 'vaultPath': str(self.root.parent), 'folder': 'knowledge'}), 'utf8')
        env = patch.dict(os.environ, {'SKU_BOARD_DATA_DIR': str(data)})
        env.start(); self.addCleanup(env.stop)
        self.note('rule', 'A large outline and one matching seam inset.')

    def note(self, name, body):
        (self.root / (name+'.md')).write_text('---\nstatus: approved\ntype: design_rule\nmarket: JP\n'
            'category: apparel\nslots: all\nversion: 1\n---\n# '+name+'\n'+body, 'utf8')

    def test_actual_prompt_request_is_scoped_and_provenance_is_saved_without_rendering(self):
        result = self.turn(numbers=[1])
        contexts = [json.loads(c.args[1][1]['content'][0]['text']) for c in self.engine.invoke_ai_director_chat.call_args_list]
        writing = next(c for c in contexts if c['tool'] == 'write_page_prompts')
        self.assertEqual([p['page'] for p in writing['knowledge']['pageSources']], [1])
        trace = result['pages'][0]['knowledgeProvenance']
        self.assertEqual(trace['stage'], 'write_page_prompts')
        self.assertEqual(trace['sources'][0]['title'], 'rule')
        self.assertEqual(trace['fingerprint'], writing['knowledge']['fingerprint'])
        self.assertEqual(result['blueprint']['pages'][0]['knowledgeProvenance']['stage'], 'plan_storyboard')
        self.assertNotIn('excerpt', json.dumps(trace))
        self.assertNotIn(str(self.root), json.dumps(trace))
        self.assertNotIn(trace['sources'][0]['id'], result['pages'][0]['resolvedPrompt'])
        before = deepcopy(result['pages'])
        self.note('new-method', 'A different layout.')
        after = memory.refresh(self.store, self.actor, {'sessionId': result['sessionId']})
        self.assertEqual(after['pages'], before)
        self.assertNotEqual(after['knowledgeWorkflow']['nextPlanReport']['fingerprint'], trace['fingerprint'])
        self.engine.start_ai_image_job.assert_not_called()

    def test_archive_preserves_page_receipt_and_only_matching_render_review(self):
        result = self.turn(numbers=[1])
        sid = result['sessionId']; row = result['pages'][0]
        state = robot.load(self.store, self.actor, sid)
        state['renderReviews'] = [
            {'page': 1, 'status': 'reviewed', 'specHash': row['specHash'], 'promptHash': row['promptHash'],
             'summary': 'Fixture matching review: inspect seam.', 'issues': [], 'token': 'NEVER_EXPORT'},
            {'page': 1, 'status': 'reviewed', 'specHash': 'old', 'promptHash': 'old',
             'summary': 'STALE REVIEW MUST NOT ENTER', 'issues': []}]
        robot.save(self.store, self.actor, state)
        record = memory.archive_project(self.engine, self.store, self.actor,
            {'sessionId': sid, 'requestId': 'archive-trace', 'pageNumbers': [1], 'evaluation': '待人工核对'})
        note = next(n for n in record['notes'] if n.get('page') == 1)
        text = (self.root / note['path']).read_text('utf8')
        self.assertIn(row['knowledgeProvenance']['fingerprint'], text)
        self.assertIn('Fixture matching review: inspect seam.', text)
        self.assertNotIn('STALE REVIEW MUST NOT ENTER', text)
        self.assertNotIn('NEVER_EXPORT', text)
        self.assertIn('status: pending', text)
        self.assertEqual(robot.read(self.store, self.actor, sid)['pages'], result['pages'])
        self.engine.start_ai_image_job.assert_not_called()

    def test_known_white_page_does_not_receive_pinned_editorial_methods(self):
        result = self.turn('plan_storyboard', numbers=[])
        state = robot.load(self.store, self.actor, result['sessionId'])
        # A confirmed white slot may be established after the first retrieval.
        state['blueprint']['pages'][0]['kind'] = 'white'
        before = deepcopy(state['knowledge'])
        context = memory.planning_context(state, [1])
        self.assertEqual(context['sources'], [])
        self.assertEqual(context['pageSources'][0]['skipReason'], 'text_free')
        self.assertEqual(state['knowledge'], before)
        self.assertEqual(context['fingerprint'], before['fingerprint'])

    def test_legacy_pages_do_not_acquire_new_provenance_on_read_or_refresh(self):
        result = self.turn(numbers=[1])
        state = robot.load(self.store, self.actor, result['sessionId'])
        state['pages']['1'].pop('knowledgeProvenance')
        robot.save(self.store, self.actor, state)
        original = deepcopy(state['pages']['1'])
        self.note('later', 'New note shall not be retroactively attributed.')
        refreshed = memory.refresh(self.store, self.actor, {'sessionId': state['sessionId']})
        self.assertEqual(refreshed['pages'][0], original)
        record = memory.archive_project(self.engine, self.store, self.actor,
            {'sessionId': state['sessionId'], 'requestId': 'archive-legacy', 'pageNumbers': [1]})
        note = next(n for n in record['notes'] if n.get('page') == 1)
        self.assertIn('历史页未记录', (self.root / note['path']).read_text('utf8'))
