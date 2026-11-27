"""Approved headline layout prose must survive the actual authoring boundary."""
from copy import deepcopy
from unittest.mock import patch
import json
import unittest

from sku_board import design_robot as robot, robot_prompt_recipe as recipe, robot_prompt_compiler as compiler
from sku_board.tests import test_design_robot as fixtures


class QuotedLineRecoveryTests(fixtures.DesignRobotTests):
    def prepare(self):
        board = fixtures.board()
        for row in board['pages']:
            row['headline'] = '朝の装い、軽やかに。'
            row['composition'] = {'headlineLines': ['朝の装い、', '軽やかに。']}
        self.answers = [fixtures.analysis(), board]
        self.project = self.turn('plan_storyboard', [], request='map')

    def draft(self, n):
        row = fixtures.page(n)
        row['headline'] = '朝の装い、軽やかに。'
        row['composition'] = {'headlineLines': ['朝の装い、', '軽やかに。']}
        row['imagePrompt'] = row['imagePrompt'].replace(
            'Headline "自然な一着"',
            "Display the exact two-line Japanese headline: '朝の装い、' on the first line "
            "and '軽やかに。' on the second line")
        return row

    def test_real_three_page_writer_accepts_exact_line_prose_and_preserves_render_copy(self):
        self.prepare()
        self.answers = [{'pages': [self.draft(n) for n in (1, 2, 3)]}]
        result = self.turn(numbers=[1, 2, 3], request='lines')
        self.assertEqual([p['page'] for p in result['pages']], [1, 2, 3])
        for page in result['pages']:
            self.assertIn('Headline: 朝の装い、軽やかに。', page['resolvedPrompt'])
            self.assertIn('朝の装い、\n軽やかに。', page['resolvedPrompt'])
            self.assertIn('日常に', page['resolvedPrompt'])
        self.engine.start_ai_image_job.assert_not_called()

    def seed_failed_request(self):
        self.prepare()
        self.answers = [{'pages': [self.draft(1), self.draft(2)]}]
        # Exercise a real persisted copy-validation failure at the canonical
        # boundary, then replay that same request after compilation recovers.
        with patch.object(compiler, 'compile_prompt', return_value='Incomplete renderer copy'):
            with self.assertRaisesRegex(ValueError, '实际提交提示词.*文案'):
                self.turn(numbers=[1, 2], request='retry-lines')
        self.engine.invoke_ai_director_chat.reset_mock()

    def test_same_request_revalidates_saved_drafts_without_ai_and_is_idempotent(self):
        self.seed_failed_request()
        state = robot.load(self.store, self.actor, self.project['sessionId'])
        old_renders = {'old-output': {'status': 'success', 'page': 3, 'jobId': 'keep'}}
        state['renders'] = deepcopy(old_renders)
        robot.save(self.store, self.actor, state)
        self.engine.invoke_ai_director_chat.side_effect = AssertionError('No AI needed for saved exact copy')
        result = self.turn(numbers=[1, 2], request='retry-lines')
        self.assertEqual([p['page'] for p in result['pages']], [1, 2])
        saved = robot.load(self.store, self.actor, result['sessionId'])
        self.assertEqual(saved['invalidPageDrafts'], {})
        self.assertEqual(saved['pageErrors'], {})
        self.assertEqual(saved['renders'], old_renders)
        self.assertEqual(result, self.turn(numbers=[1, 2], request='retry-lines'))
        self.engine.invoke_ai_director_chat.assert_not_called()
        self.engine.start_ai_image_job.assert_not_called()

    def test_new_request_does_not_reuse_prior_draft(self):
        self.seed_failed_request()
        self.answers = [{'pages': [self.draft(1)]}]
        self.turn(numbers=[1], request='different-edit', message='换一个场景')
        self.assertEqual(self.engine.invoke_ai_director_chat.call_count, 1)

    def test_stale_blueprint_draft_still_needs_new_authoring(self):
        self.seed_failed_request()
        state = robot.load(self.store, self.actor, self.project['sessionId'])
        for draft in state['invalidPageDrafts'].values():
            draft['blueprintVersion'] -= 1
        robot.save(self.store, self.actor, state)
        self.answers = [{'pages': [self.draft(1), self.draft(2)]}]
        self.turn(numbers=[1, 2], request='retry-lines')
        self.assertEqual(self.engine.invoke_ai_director_chat.call_count, 1)

    def test_mixed_recovery_only_sends_genuinely_invalid_page_to_model(self):
        self.seed_failed_request()
        state = robot.load(self.store, self.actor, self.project['sessionId'])
        state['invalidPageDrafts']['2']['draft']['mustPreserve'] = {'invalid':'constraint'}
        robot.save(self.store, self.actor, state)
        self.answers = [{'pages': [self.draft(2)]}]
        result = self.turn(numbers=[1, 2], request='retry-lines')
        self.assertEqual(len(result['pages']), 2)
        context = json.loads(self.engine.invoke_ai_director_chat.call_args.args[1][1]['content'][0]['text'])
        self.assertEqual(context['pageNumbers'], [2])

    def test_legacy_inline_copy_errors_are_not_hidden(self):
        self.prepare()
        state = robot.load(self.store, self.actor, self.project['sessionId'])
        state['pages']['1']=robot.clean_page(self.draft(1),[1],state)
        state['blueprint']['schemaVersion']='legacy-inline'
        for before, after in [('朝の装い、', '朝の装い'), ('軽やかに。', '別のコピー'),
                              ('on the first line', 'on the second line'), ('日常に', 'wrong label')]:
            with self.subTest(change=(before, after)):
                row = self.draft(1)
                row['imagePrompt'] = row['imagePrompt'].replace(before, after)
                with self.assertRaisesRegex(ValueError, '逐字文案与提示词不一致'):
                    robot.clean_page(row, [1], state)

    def test_saved_module_is_compiled_and_invalid_product_reference_still_fails(self):
        self.prepare()
        state = robot.load(self.store, self.actor, self.project['sessionId'])
        state['blueprint']['pages'][0]['sellingModules'] = [
            {'title': '丸首', 'description': '自然な襟元。', 'icon': 'neck'}]
        page=robot.clean_page(self.draft(1), [1], state)
        self.assertIn('Module: 丸首 — 自然な襟元。',page['resolvedPrompt'])
        row = self.draft(1)
        row['imagePrompt'] += ' Module: 丸首 — 自然な襟元。'
        row['productReferenceIndexes'] = [99]
        with self.assertRaises(ValueError):
            robot.clean_page(row, [1], state)

    def test_recovered_page_survives_provider_failure_for_remaining_page(self):
        self.seed_failed_request()
        state = robot.load(self.store, self.actor, self.project['sessionId'])
        state['invalidPageDrafts']['2']['draft']['mustPreserve'] = {'invalid':'constraint'}
        for draft in state['invalidPageDrafts'].values():
            draft.pop('knowledgeProvenance', None)  # legacy failure, no receipt
        robot.save(self.store, self.actor, state)
        self.engine.invoke_ai_director_chat.side_effect = ValueError('HTTP 503 fixture unavailable')
        with self.assertRaisesRegex(ValueError, 'HTTP 503'):
            self.turn(numbers=[1, 2], request='retry-lines')
        after = robot.load(self.store, self.actor, self.project['sessionId'])
        self.assertIn('1', after['pages'])
        self.assertNotIn('1', after['pageErrors'])
        self.assertIn('2', after['invalidPageDrafts'])
        self.assertEqual(after['draftRecoveries'][0]['originalImagePrompt'], self.draft(1)['imagePrompt'])
        self.assertNotIn('knowledgeProvenance', after['pages']['1'])

    def test_existing_newer_page_is_not_overwritten_by_saved_draft(self):
        self.seed_failed_request()
        state = robot.load(self.store, self.actor, self.project['sessionId'])
        page = robot.clean_page(self.draft(1), [1], state)
        state['pages']['1'] = page
        robot.save(self.store, self.actor, state)
        self.answers = [{'pages': [self.draft(1)]}]
        self.turn(numbers=[1, 2], request='retry-lines')
        context = json.loads(self.engine.invoke_ai_director_chat.call_args.args[1][1]['content'][0]['text'])
        self.assertEqual(context['pageNumbers'], [1])


class NumberedLayoutTests(unittest.TestCase):
    def test_four_lines_keep_order_and_punctuation(self):
        row = {'headline': '春、夏、秋、冬。', 'composition': {'headlineLines': ['春、', '夏、', '秋、', '冬。']}}
        prompt = 'Japanese headline: “春、” on the first line, “夏、” on the second line, “秋、” on the third line and “冬。” on the fourth line. Keep light.'
        self.assertEqual(recipe.normalize_headline(prompt, row), 'Japanese Headline: 春、夏、秋、冬。. Keep light.')
        for changed in (prompt.replace('fourth', 'third'), prompt.replace('冬。', '冬'), prompt.replace('headline:', 'evidence:')):
            self.assertEqual(recipe.normalize_headline(changed, row), changed)
