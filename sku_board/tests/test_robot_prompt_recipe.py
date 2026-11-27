"""Exercise saved plans -> renderer prompt -> signed image submission, not an LLM mock's prose."""
from copy import deepcopy
import json
import unittest
from sku_board import design_robot as robot
from sku_board import robot_prompt_recipe as recipe, robot_detail_policy as policy
from sku_board.tests import test_design_robot as fixtures


class PromptRecipeTests(fixtures.DesignRobotTests):
    def test_new_compilation_expands_realism_and_reference_permissions(self):
        result = self.turn(numbers=[1])
        row = result['pages'][0]
        self.assertIn('promptRecipe', row)
        self.assertIn('[HUMAN REALISM]', row['resolvedPrompt'])
        self.assertIn('individual hair strands', row['resolvedPrompt'])
        self.assertIn('Japanese kanji', row['resolvedPrompt'])
        self.assertNotIn('no Chinese characters', row['resolvedPrompt'])
        recipe = row['promptRecipe']
        self.assertEqual(recipe['referenceBindings'][0]['rendererImageIndex'], 1)
        self.assertEqual(recipe['referenceBindings'][0]['role'], 'product')
        self.assertFalse(recipe['identity']['hasIdentityReference'])
        self.assertIn('not guaranteed', recipe['identity']['rule'])
        self.engine.start_ai_image_job.assert_not_called()

    def test_saved_composition_and_exact_line_breaks_go_into_signed_prompt(self):
        b = fixtures.board()
        b['pages'][0]['composition'] = {
            'subjectPlacement': '右侧人物', 'subjectScale': '主体约60%',
            'crop': '头顶到鞋底完整，留边', 'textZone': '左侧40%，横排',
            'headlineLines': ['自然な', '一着']}
        self.answers = [fixtures.analysis(), b, {'pages': [fixtures.page(1)]}]
        result = self.turn(numbers=[1]); row = result['pages'][0]
        self.assertEqual(row.get('composition'), b['pages'][0]['composition'])
        self.assertEqual(row['promptRecipe']['composition']['crop'], '头顶到鞋底完整，留边')
        self.assertIn('自然な\n一着', row['resolvedPrompt'])
        self.assertIn('左侧40%', row['resolvedPrompt'])
        self.project = result
        q = {'sessionId': result['sessionId'], 'page': 1, 'specHash': row['specHash'], 'requestId': 'recipe-render'}
        robot.accept(self.store, self.actor, q)
        robot.render(self.engine, self.store, self.actor, q)
        args = self.engine.start_ai_image_job.call_args.args
        self.assertEqual(args[1]['prompt'], row['resolvedPrompt'])

    def test_reading_legacy_page_keeps_bytes_signature_and_acceptance(self):
        result = self.turn(numbers=[1]); state = robot.load(self.store, self.actor, result['sessionId'])
        state['pages']['1'].pop('promptRecipe', None)
        state['accepted']['1'] = state['pages']['1']['specHash']
        robot.save(self.store, self.actor, state)
        before = deepcopy(robot.load(self.store, self.actor, result['sessionId']))
        exposed = robot.read(self.store, self.actor, result['sessionId'])
        self.assertIn('promptRecipeVersion', exposed)
        self.assertNotIn('promptRecipe', exposed['pages'][0])
        self.assertEqual(robot.load(self.store, self.actor, result['sessionId']), before)

    def test_white_compilation_has_no_identity_realism_or_text_directives(self):
        b = fixtures.board(); w = b['pages'][0]
        w.update(kind='white', hasHuman=False, headline='', labels=[], subtitle='', sellingModules=[])
        raw = fixtures.page(1)
        raw['imagePrompt'] = 'Create a complete isolated garment photograph from Image 1 on pure white, no text, no people, preserve the original neckline and green color.'
        self.answers = [fixtures.analysis(), b, {'pages': [raw]}]
        row = self.turn(numbers=[1])['pages'][0]
        self.assertIn('promptRecipe', row)
        self.assertEqual(row['promptRecipe']['mode'], 'product_only')
        self.assertNotIn('[HUMAN REALISM]', row['resolvedPrompt'])
        self.assertEqual(row['promptRecipe']['exactCopy'], [])

    def test_bad_headline_line_breaks_are_rejected_before_saving_plan(self):
        b = fixtures.board(); b['pages'][0]['composition'] = {'headlineLines': ['捏造した文案']}
        self.answers = [fixtures.analysis(), b]
        with self.assertRaisesRegex(ValueError, '断行'):
            self.turn(numbers=[1])

    def test_claim_badges_without_source_are_rejected(self):
        for claim in ['人気No.1', 'デザイナー監修', '30日間返品保証', '透け防止テスト済']:
            with self.subTest(claim=claim):
                b = fixtures.board(); b['pages'][0]['labels'] = [claim]
                state = robot.load(self.store, self.actor, self.project['sessionId'])
                state['analysis'] = fixtures.analysis()
                with self.assertRaisesRegex(ValueError, '依据|资料'):
                    robot.clean_board(b, state)

    def test_writer_context_teaches_complete_independent_prompt_recipe(self):
        self.turn(numbers=[1])
        messages = self.engine.invoke_ai_director_chat.call_args.args[1]
        ctx = json.loads(messages[1]['content'][0]['text'])
        self.assertIn('promptRecipeGuidance', ctx)
        self.assertIn('composition', ctx['outputSchema']['pages'][0])

    def test_recipe_uses_selected_upload_order_not_archive_image_number(self):
        from sku_board.tests.test_robot_execution_contract import ExecutionContractTests
        state = ExecutionContractTests().state()
        row = {**fixtures.page(1), 'kind': 'editorial', 'variantIds': ['black']}
        row['imagePrompt'] = 'Use the exact black trousers from Image 3 with the woman from Image 4.'
        refs, _ = policy.compile_references(state, row, {'productReferenceIndexes': [3], 'personReferenceIndex': 4})
        result = recipe.build(state, row, refs)
        self.assertEqual([(r['rendererImageIndex'], r['role']) for r in result['referenceBindings']], [(1, 'usage'), (2, 'person')])
        self.assertEqual(result['identity']['rendererImageIndex'], 2)
        self.assertEqual([e['rendererImageIndex'] for e in result['sourceEvidence']], [1])
        self.assertNotIn('legibleSourceText', result['referenceBindings'][1])

    def test_source_notes_distinguish_archival_citations_from_upload_indexes(self):
        state = {'analysis': {'images': [{'index': 7, 'role': 'product',
                 'observations': ['Image 7 has a visible waist seam; 图9 is another source.'],
                 'textInventory': ['図7']}], 'unknowns': []}}
        row = {**fixtures.page(), 'kind': 'editorial'}
        built = recipe.build(state, row, [{'index': 1, 'sourceIndex': 7, 'role': 'product'}])
        note = built['sourceEvidence'][0]['observations'][0]
        self.assertIn('upload Image 1', note)
        self.assertIn('not uploaded', note)
        self.assertNotIn('Image 7', note)
        self.assertEqual(built['sourceEvidence'][0]['legibleSourceText'], ['図7'])

    def test_large_analysis_is_bounded_not_repeated_wholesale_in_each_prompt(self):
        state = {'analysis': {'images': [{'index': 7, 'role': 'product',
                 'observations': ['观察'*250]*12, 'textInventory': ['原文'*200]*35}], 'unknowns': ['未知'*250]*20}}
        row = {**fixtures.page(), 'kind': 'editorial'}
        built = recipe.build(state, row, [{'index': 1, 'sourceIndex': 7, 'role': 'product'}])
        self.assertLess(len(recipe.render(built, 'Japanese')), 8000)
        self.assertEqual(len(state['analysis']['images'][0]['textInventory']), 35)

    def test_sourced_badges_are_allowed_but_uncertain_metrics_still_rejected(self):
        state = robot.load(self.store, self.actor, self.project['sessionId'])
        state['analysis'] = fixtures.analysis()
        state['requirements'] = '已提供服务条款：30日間返品保証'
        b = fixtures.board(); b['pages'][0]['labels'] = ['30日間返品保証']
        self.assertEqual(robot.clean_board(b, state)['pages'][0]['labels'], ['30日間返品保証'])
        state['analysis']['unknowns'] = ['5cm视觉改善待确认']
        b['pages'][0]['headline'] = '脚長+5cm'
        with self.assertRaisesRegex(ValueError, '待确认'):
            robot.clean_board(b, state)

    def test_badge_marked_unknown_is_not_promoted_by_a_user_mention(self):
        state = robot.load(self.store, self.actor, self.project['sessionId'])
        state['analysis'] = fixtures.analysis()
        state['requirements'] = '公司示例有人気No.1，尚未有本商品排名依据'
        state['analysis']['unknowns'] = ['人気No.1待确认，缺少销量来源']
        b = fixtures.board(); b['pages'][0]['labels'] = ['人気No.1']
        with self.assertRaisesRegex(ValueError, '待确认'):
            robot.clean_board(b, state)

    def test_local_revision_omitting_optional_composition_preserves_saved_crop(self):
        b = fixtures.board()
        b['pages'][0]['composition'] = {'crop': '完整头顶至鞋底', 'textZone': '左侧40%'}
        self.answers = [fixtures.analysis(), b, {'pages': [fixtures.page(1)]}]
        result = self.turn(numbers=[1])
        state = robot.load(self.store, self.actor, result['sessionId'])
        old = deepcopy(state['pages']['1']['composition'])
        raw = fixtures.page(1); raw['scene'] = '只调整背景为摄影棚，其余保持。'
        revised = robot.clean_page(raw, [1], state)
        self.assertEqual(revised['composition'], old)
        self.assertEqual(revised['promptRecipe']['composition']['crop'], '完整头顶至鞋底')
        self.assertEqual(state['pages']['1']['composition'], old)

    def test_approved_headline_line_breaks_compile_without_changing_printed_characters(self):
        for separator in ['\n', '\r\n', '\\n', '\\r\\n']:
            with self.subTest(separator=repr(separator)):
                b = fixtures.board(); b['pages'][0]['composition'] = {'headlineLines': ['自然な', '一着']}
                state = robot.load(self.store, self.actor, self.project['sessionId'])
                state.update(analysis=fixtures.analysis(), blueprintVersion=1)
                state['blueprint'] = robot.clean_board(b, state)
                raw = fixtures.page(1)
                raw['imagePrompt'] = raw['imagePrompt'].replace('自然な一着', separator.join(['自然な', '一着']))
                row = robot.clean_page(raw, [1], state)
                self.assertIn('自然な一着', row['imagePrompt'])
                self.assertEqual(row['headline'], '自然な一着')
                self.assertEqual(row['composition']['headlineLines'], ['自然な', '一着'])
                self.assertIn('自然な\n一着', row['resolvedPrompt'])

    def test_unapproved_duplicate_punctuation_never_enters_actual_renderer_copy(self):
        b = fixtures.board(); b['pages'][0]['composition'] = {'headlineLines': ['自然な', '一着']}
        state = robot.load(self.store, self.actor, self.project['sessionId'])
        state.update(analysis=fixtures.analysis(), blueprintVersion=1)
        state['blueprint'] = robot.clean_board(b, state)
        raw = fixtures.page(1); raw['imagePrompt'] = raw['imagePrompt'].replace('自然な一着', '自然な\\n一着！')
        # The changed punctuation must not be treated as the approved headline.
        raw['imagePrompt'] = raw['imagePrompt'].replace('自然な\\n一着！', '自然な！\\n一着')
        page=robot.clean_page(raw, [1], state)
        self.assertIn('Headline: 自然な一着',page['resolvedPrompt'])
        self.assertNotIn('自然な！',page['resolvedPrompt'])
        self.assertTrue(page['draftDiagnostics'])


if __name__ == '__main__':
    unittest.main()
