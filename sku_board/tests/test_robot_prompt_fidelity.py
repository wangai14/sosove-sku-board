"""Execution-boundary regressions: no network, migrations or live image jobs."""
from copy import deepcopy
import json
import unittest

from sku_board import robot_detail_policy as policy, robot_prompt_compiler as compiler, robot_visual_rhythm as rhythm
from sku_board.tests import test_robot_prompt_optimization as fixtures
from sku_board.tests import test_design_robot as robot_fixtures
from sku_board import design_robot as robot


class PromptFidelityTests(unittest.TestCase):
    def fixture(self):
        helper = fixtures.PromptOptimizationTests()
        state, row = helper.state(), helper.row()
        state['analysis']['images'].append({
            **deepcopy(state['analysis']['images'][1]), 'index': 8, 'role': 'detail'})
        state['analysis']['skuVariants'][0]['sourceIndexes'].append(8)
        row['mustPreserve'] = ['严格对齐原图1、2、8的裤身结构']
        row['composition'].update(subjectPlacement='原图8的局部位于右下角')
        row['imagePrompt'] = 'Use Image 1. Exact copy 自然な一着 日常に.'
        return state, row

    def test_complete_citation_groups_select_and_map_same_sku_originals(self):
        state, row = self.fixture()
        before = deepcopy((state, row))
        refs, _ = policy.compile_references(state, row, {'productReferenceIndexes': [1, 2]})
        self.assertIn(8, [r['sourceIndex'] for r in refs])
        text = compiler.compile_prompt(state, row, refs)
        self.assertIn('严格对齐Image 1, Image 2, Image 3的裤身结构', text)
        self.assertIn('Subject placement: Image 3的局部位于右下角', text)
        self.assertNotIn('原Image', text)
        self.assertEqual((state, row), before)

    def test_citation_group_remapping_protects_copy_camera_and_page_numbers(self):
        text = '原图1、2、8；Images 1, 2 and 8; 主图8; 详情图8; Image 8, 50mm; 标题“图8”'
        out = policy.remap_prompt(text, {1: 1, 2: 2, 8: 3}, ['图8'])
        self.assertIn('Image 1, Image 2, Image 3', out)
        self.assertIn('主图8', out)
        self.assertIn('详情图8', out)
        self.assertIn('Image 3, 50mm', out)
        self.assertIn('标题“图8”', out)

    def test_grouped_cross_sku_or_unselected_identity_citation_is_not_promoted(self):
        state, row = self.fixture()
        for evidence in ['Image 1、3', 'Image 1、5', 'Image 1、99']:
            with self.subTest(evidence=evidence):
                row['mustPreserve'] = [evidence]
                with self.assertRaises(ValueError):
                    policy.compile_references(state, row, {'productReferenceIndexes': [1, 2]})

    def test_global_identity_uses_upload_number_and_copy_is_unchanged(self):
        state, row = self.fixture()
        state['blueprint']['globalStyle']['person'] = '成年模特，面容锚定原图4'
        refs, _ = policy.compile_references(state, row, {'productReferenceIndexes': [1, 2, 8]})
        # Put the identity first to exercise a non-identity permutation.
        refs = [next(r for r in refs if r['role'] == 'person')] + [r for r in refs if r['role'] != 'person']
        refs = [{**r, 'index': n} for n, r in enumerate(refs, 1)]
        text = compiler.compile_prompt(state, row, refs)
        self.assertIn('Series model direction: 成年模特，面容锚定Image 1', text)
        self.assertIn('Identity reference: Image 1', text)
        self.assertNotIn('原图4', text)
        self.assertIn('Headline: '+row['headline'], text)

    def test_panel_layout_and_optics_survive_explicit_composition(self):
        state, row = self.fixture()
        row['layout'] = '左侧坐姿大图与右侧站立小图并置，标题纵向排布'
        row['shot'] = '50mm，平视自然透视，f/5.6，保留环境'
        row['composition'].update(subjectPlacement='左侧大图占60%', crop='完整头顶至鞋底', textZone='顶部横向标题')
        refs, _ = policy.compile_references(state, row, {'productReferenceIndexes': [1, 2, 8]})
        text = compiler.compile_prompt(state, row, refs)
        self.assertIn('左侧坐姿大图与右侧站立小图并置', text)
        self.assertIn('50mm', text)
        self.assertIn('f/5.6', text)
        self.assertNotIn('标题纵向排布', text)
        self.assertIn('顶部横向标题', text)
        self.assertIn('layout_text_flow', [f['code'] for f in compiler.audit_page(state, row)])

    def test_realism_scope_follows_visible_content_not_human_boolean_alone(self):
        cases = [
            ('腰腹上身特写', '腰节上5cm至大腿中部，舍去人脸头部', '', 'garment', '[GARMENT ON BODY]', '[HUMAN REALISM]'),
            ('模特腰腹特写', '纵向取自胸下10cm至膝盖上方', '', 'garment', '[GARMENT ON BODY]', '[HUMAN REALISM]'),
            ('模特腰腹特写', '下胸围至大腿中部，左上嵌入全身站姿定位缩略小图', '', 'person', '[HUMAN REALISM]', '[NO HUMAN]'),
            ('静物台上平展长裤', '腰头至裤脚完整展现', '手部指尖轻搭裤腿边线', 'hands', '[HANDS REALISM]', '[HUMAN REALISM]'),
            ('静物台上平展长裤', '腰头至裤脚完整展现，无手部', '', 'none', '[NO HUMAN]', '[HUMAN REALISM]'),
            ('模特全身与右侧配饰平铺区', '头顶至鞋底', '', 'person', '[HUMAN REALISM]', '[NO HUMAN]'),
        ]
        for scene, crop, action, scope, include, exclude in cases:
            with self.subTest(scope=scope):
                state, row = self.fixture()
                row.update(scene=scene, shot='', visualMechanism={'physicalAction': action})
                row['composition'].update(crop=crop, subjectPlacement='主体居中')
                refs, _ = policy.compile_references(state, row, {'productReferenceIndexes': [1, 2, 8]})
                text = compiler.compile_prompt(state, row, refs)
                self.assertEqual(compiler.human_scope(row), scope)
                self.assertIn(include, text)
                self.assertNotIn(exclude, text)
                if scope != 'person':
                    self.assertNotIn('Series model direction:', text)
                    self.assertNotIn('Identity reference:', text)

    def test_suite_flags_repeated_proof_across_different_layouts_without_mutation(self):
        _, row = self.fixture()
        row['visualMechanism'] = {'buyerQuestion': '腰头褶裥与轮廓的关系是什么？',
                                  'demonstration': '站立状态下近距离展示前褶自然垂落的阴影'}
        second = {**deepcopy(row), 'page': 7, 'scene': '咖啡馆', 'layoutFamily': 'editorial_spread'}
        row.update(page=2, scene='办公室', layoutFamily='locator_macro')
        board = {'pages': [row, second]}; before = deepcopy(board)
        findings = rhythm.review(board)['warnings']
        self.assertTrue(any(f['code']=='buyer_proof_reuse' and f['pages']==[2,7] for f in findings))
        self.assertEqual(board, before)
        second['visualMechanism']['demonstration'] = '俯拍平铺正面与侧身局部位置，用定位线解释口袋开口与前褶的不同结构'
        self.assertFalse(any(f['code']=='buyer_proof_reuse' for f in rhythm.review(board)['warnings']))

    def test_public_workflow_submits_the_preserved_brief_with_signed_originals(self):
        harness = robot_fixtures.DesignRobotTests()
        harness.setUp(); self.addCleanup(harness.doCleanups)
        board = robot_fixtures.board()
        board['pages'][0].update(layout='左侧坐姿大图与右侧站立小图并置', shot='50mm自然透视，f/5.6',
            composition={'subjectPlacement': '左大右小', 'crop': '完整头顶至鞋底', 'textZone': '顶部横向标题', 'headlineLines': []})
        harness.answers = [robot_fixtures.analysis(), board, {'pages': [robot_fixtures.page(1)]}]
        result = harness.turn(numbers=[1]); row = result['pages'][0]
        self.assertIn('左侧坐姿大图与右侧站立小图并置', row['resolvedPrompt'])
        self.assertIn('50mm自然透视，f/5.6', row['resolvedPrompt'])
        ctx = json.loads(harness.engine.invoke_ai_director_chat.call_args.args[1][1]['content'][0]['text'])
        self.assertIn('completedPageMap', ' '.join(ctx['promptRecipeGuidance']['steps']))
        harness.engine.start_ai_image_job.assert_not_called()
        request = {'sessionId': result['sessionId'], 'page': 1, 'specHash': row['specHash'], 'requestId': 'fidelity-test-render'}
        robot.accept(harness.store, harness.actor, request)
        robot.render(harness.engine, harness.store, harness.actor, request)
        args = harness.engine.start_ai_image_job.call_args.args
        self.assertEqual(args[1]['prompt'], row['resolvedPrompt'])
        self.assertEqual([f.file.read() for f in args[3].values()], [b'original-product-bytes'])


if __name__ == '__main__':
    unittest.main()
