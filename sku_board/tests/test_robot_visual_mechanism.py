from copy import deepcopy
import json
import unittest
from sku_board import design_robot as robot, robot_visual_rhythm as rhythm
from sku_board.tests import test_design_robot as fixtures


MECHANISM = {
    'buyerQuestion': '怎样看清领口与整件的关系？',
    'demonstration': 'Image 1整件与同图领口特写对应，细线止于真实领边',
    'frameStructure': '左侧完整单品，右侧两处局部切片，禁止重复全身站姿',
    'readingPath': '标题→整体位置→领口切片→简短说明',
    'avoid': ['无关全身人像', '未经实测的品质印章']}


class VisualMechanismTests(fixtures.DesignRobotTests):
    def plan(self):
        b = fixtures.board(); b['pages'][0]['visualMechanism'] = deepcopy(MECHANISM)
        self.answers = [fixtures.analysis(), b, {'pages': [fixtures.page(1)]}]
        return self.turn(numbers=[1])

    def test_saved_mechanism_reaches_signed_prompt_and_exact_submission(self):
        result = self.plan(); row = result['pages'][0]
        self.assertEqual(row.get('visualMechanism'), MECHANISM)
        self.assertEqual(row['designContract']['visualMechanism'], MECHANISM)
        self.assertEqual(row['promptRecipe']['visualMechanism'], MECHANISM)
        self.assertIn('[VISUAL MECHANISM]', row['resolvedPrompt'])
        self.assertIn(MECHANISM['frameStructure'], row['resolvedPrompt'])
        q = {'sessionId': result['sessionId'], 'page': 1, 'specHash': row['specHash'], 'requestId': 'visual-mechanism'}
        robot.accept(self.store, self.actor, q)
        robot.render(self.engine, self.store, self.actor, q)
        self.assertEqual(self.engine.start_ai_image_job.call_args.args[1]['prompt'], row['resolvedPrompt'])

    def test_omitted_mechanism_is_seeded_from_page_specific_rhythm(self):
        result = self.turn(numbers=[1]); outline = result['blueprint']['pages'][0]
        self.assertTrue(outline.get('visualMechanism', {}).get('demonstration'))
        self.assertEqual(result['pages'][0]['visualMechanism'], outline['visualMechanism'])
        context = json.loads(self.engine.invoke_ai_director_chat.call_args.args[1][1]['content'][0]['text'])
        self.assertIn('visualMechanism', context['outputSchema']['pages'][0])

    def test_local_revision_omission_preserves_mechanism_but_explicit_edit_replaces_it(self):
        result = self.plan(); state = robot.load(self.store, self.actor, result['sessionId'])
        before = deepcopy(state)
        raw = fixtures.page(1)
        revised = robot.clean_page(raw, [1], state)
        self.assertEqual(revised['visualMechanism'], MECHANISM)
        raw['visualMechanism'] = {**MECHANISM, 'frameStructure': '上下双联，整体在上、领口在下'}
        self.assertEqual(robot.clean_page(raw, [1], state)['visualMechanism']['frameStructure'], raw['visualMechanism']['frameStructure'])
        self.assertEqual(state, before)

    def test_white_overrides_requested_mechanism(self):
        b = fixtures.board(); w = b['pages'][0]
        w.update(kind='white', hasHuman=False, headline='', labels=[], subtitle='', sellingModules=[], visualMechanism=MECHANISM)
        raw = fixtures.page(1)
        raw['imagePrompt'] = 'Create an isolated complete green round-neck garment from Image 1 on pure white, no people, no text, preserve original neckline and short sleeves.'
        self.answers = [fixtures.analysis(), b, {'pages': [raw]}]
        row = self.turn(numbers=[1])['pages'][0]
        self.assertEqual(row.get('visualMechanism'), {})
        self.assertEqual(row['visualDesign'].get('visualMechanism'), {})
        self.assertNotIn('[VISUAL MECHANISM]', row['resolvedPrompt'])
        self.assertNotIn('无关全身人像', row['resolvedPrompt'])

    def test_reading_historical_page_never_backfills_mechanism(self):
        result = self.plan(); state = robot.load(self.store, self.actor, result['sessionId'])
        for row in state['blueprint']['pages'] + list(state['pages'].values()):
            row.pop('visualMechanism', None)
        robot.save(self.store, self.actor, state); before = deepcopy(state)
        public = robot.read(self.store, self.actor, result['sessionId'])
        self.assertNotIn('visualMechanism', public['pages'][0])
        self.assertEqual(robot.load(self.store, self.actor, result['sessionId']), before)

    def test_mechanism_source_citations_are_remapped_to_actual_uploads(self):
        from sku_board import robot_prompt_recipe as recipe
        state = {'analysis': {'images': []}}
        row = {**fixtures.page(1), 'kind': 'editorial', 'visualMechanism': {
            **MECHANISM, 'demonstration': 'Image 7整体与图7领口对应'}}
        out = recipe.build(state, row, [{'index': 1, 'sourceIndex': 7, 'role': 'product'}])
        self.assertEqual(out.get('visualMechanism', {}).get('demonstration'), 'Image 1整体与Image 1领口对应')
        self.assertEqual(row['visualMechanism']['demonstration'], 'Image 7整体与图7领口对应')

    def test_custom_mechanism_is_the_same_in_all_saved_execution_layers(self):
        result = self.plan(); row = result['blueprint']['pages'][0]
        self.assertEqual(row['visualDesign'].get('visualMechanism'), MECHANISM)

    def test_bad_optional_shape_is_clear_and_never_changes_existing_state(self):
        from sku_board import robot_visual_mechanism as mechanism
        for raw in [[], {'avoid': [123]}, {'frameStructure': 'x'*901}]:
            with self.subTest(raw=type(raw).__name__):
                with self.assertRaises(ValueError):
                    mechanism.clean(raw, {'kind': 'editorial'})

    def test_mechanism_selects_its_saved_detail_source_without_cross_sku_references(self):
        from sku_board import robot_detail_policy as policy
        from sku_board.tests.test_robot_execution_contract import ExecutionContractTests
        state = ExecutionContractTests().state()
        row = {**fixtures.page(1), 'kind': 'editorial', 'variantIds': ['beige'],
               'visualMechanism': {**MECHANISM, 'demonstration': 'Image 2腰头实拍特写'}}
        refs, _ = policy.compile_references(state, row, {'productReferenceIndexes': [1]})
        self.assertIn(2, [r['sourceIndex'] for r in refs])
        row['visualMechanism']['demonstration'] = 'Image 3黑色腰头'
        with self.assertRaisesRegex(ValueError, '配色|冲突'):
            policy.validate_plan_sources(state, row)


class VisualMechanismRhythmTests(unittest.TestCase):
    def test_representative_preview_includes_material_and_color_not_six_similar_portraits(self):
        state = {'totalCount': 10, 'mainCount': 10, 'analysis': fixtures.analysis(),
                 'sourceSlots': [{'page': n, 'kind': kind} for n, kind in enumerate(
                     ['hero', 'benefit', 'styling', 'usage', 'details', 'pain', 'comparison', 'material', 'colors', 'white'], 1)]}
        preview = rhythm.preview(state)['pages']
        self.assertIn(8, [r['page'] for r in preview])
        self.assertIn(9, [r['page'] for r in preview])
        self.assertEqual(len(preview), 6)
        self.assertGreaterEqual(len({r['layoutFamily'] for r in preview}), 5)

    def test_color_outfit_lineup_only_recommended_when_each_confirmed_sku_has_worn_source(self):
        state = {'totalCount': 1, 'mainCount': 1, 'sourceSlots': [{'page': 1, 'kind': 'colors'}],
                 'analysis': {**fixtures.analysis(), 'skuVariants': [
                     {'id': 'green', 'status': 'observed', 'sourceIndexes': [1]},
                     {'id': 'blue', 'status': 'observed', 'sourceIndexes': [2]}]}}
        first = rhythm.allocate(state)['pages'][0]
        self.assertEqual(first.get('presentationMode'), 'product_lineup')
        state['analysis']['images'] = [{'index': 1, 'role': 'usage'}, {'index': 2, 'role': 'usage'}]
        second = rhythm.allocate(state)['pages'][0]
        self.assertEqual(second.get('presentationMode'), 'worn_lineup')
        self.assertIn('穿搭', second['visualMechanism']['frameStructure'])
        state['analysis']['images'][1]['role'] = 'person'
        self.assertEqual(rhythm.allocate(state)['pages'][0].get('presentationMode'), 'product_lineup')

    def test_family_specific_mechanism_is_coherent_not_random_action_plus_crop(self):
        state = {'totalCount': 6, 'mainCount': 6, 'analysis': fixtures.analysis(),
                 'sourceSlots': [{'page': n, 'kind': kind} for n, kind in enumerate(
                     ['structure', 'material', 'colors', 'usage', 'styling', 'white'], 1)]}
        rows = rhythm.allocate(state)['pages']
        self.assertTrue(all(r.get('visualMechanism', {}).get('demonstration') for r in rows[:-1]))
        self.assertIn('静物', rows[1]['action'])
        self.assertIn('坐', rows[3]['visualMechanism']['demonstration'])
        self.assertIn('已确认', rows[2]['visualMechanism']['demonstration'])
        self.assertEqual(rows[-1].get('visualMechanism'), {})
        self.assertEqual(len({r['visualMechanism']['frameStructure'] for r in rows[:-1]}), 5)

    def test_adjacent_repetition_warns_without_mutation_or_blocking(self):
        row = {**fixtures.board()['pages'][0], 'visualMechanism': deepcopy(MECHANISM)}
        board = {'pages': [{**deepcopy(row), 'page': n} for n in [1, 2]]}; before = deepcopy(board)
        warnings = rhythm.review(board)['warnings']
        self.assertTrue(any(w['code'] == 'adjacent_visual_reuse' and w['pages'] == [1, 2] for w in warnings))
        self.assertEqual(board, before)
        board['pages'][1].update(shot='微距', action='静物', visualMechanism={**MECHANISM, 'frameStructure': '顶部标题与下方三联'})
        self.assertFalse(any(w['code'] == 'adjacent_visual_reuse' for w in rhythm.review(board)['warnings']))

    def test_incomplete_legacy_fields_and_white_interruption_do_not_fake_similarity_scores(self):
        self.assertFalse(rhythm.review({'pages': [{'page': 1}, {'page': 2}]})['warnings'])
        row = {**fixtures.board()['pages'][0], 'visualMechanism': MECHANISM}
        board = {'pages': [{**row, 'page': 1}, {'page': 2, 'kind': 'white'}, {**row, 'page': 3}]}
        self.assertFalse(any(w['code'] == 'adjacent_visual_reuse' for w in rhythm.review(board)['warnings']))


if __name__ == '__main__':
    unittest.main()
