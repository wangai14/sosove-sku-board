from copy import deepcopy
import json
from sku_board import design_robot as robot, robot_main_panel as bridge
from sku_board.tests import test_design_robot as fixtures
from sku_board.tests.test_robot_main_panel import MainPanelBridgeTests


class RobotListRecoveryTests(fixtures.DesignRobotTests):
    def test_single_string_list_and_null_optional_do_not_stop_three_page_compilation(self):
        self.turn('plan_storyboard',[],request='map')
        state=robot.load(self.store,self.actor,self.project['sessionId'])
        self.project=robot.public(state)
        rows=[fixtures.page(n) for n in (1,2,3)]
        rows[1]['mustPreserve']='原图圆领和绿色'
        rows[1]['onlyChange']=None
        self.answers=[{'reply':'本批三页','pages':rows}]
        result=self.turn('write_page_prompts',[1,2,3],request='scalar-list')
        self.assertEqual([p['page'] for p in result['pages']],[1,2,3])
        self.assertEqual(result['pages'][1]['mustPreserve'],['原图圆领和绿色'])
        self.assertEqual(result['pages'][1]['onlyChange'],[])

    def test_invalid_required_list_reports_exact_page_and_field(self):
        self.project=self.turn('plan_storyboard',[],request='map')
        row=fixtures.page(2);row['mustPreserve']={'unexpected':'shape'}
        state=robot.load(self.store,self.actor,self.project['sessionId'])
        with self.assertRaisesRegex(ValueError,r'第2页.*mustPreserve'):
            robot.clean_page(row,[2],state)

    def test_list_normalization_never_splits_copy_or_truncates_items(self):
        self.assertEqual(robot.page_strings('日本語、句読点 / 保持原文',2,'labels',8,300),['日本語、句読点 / 保持原文'])
        with self.assertRaisesRegex(ValueError,r'第2页.*sellingPoints'):
            robot.page_strings(['a','b','c'],2,'sellingPoints',2,600)
        with self.assertRaisesRegex(ValueError,r'第2页.*mustPreserve'):
            robot.page_strings(None,2,'mustPreserve',12,600)


class BridgeRepairTests(MainPanelBridgeTests):
    def test_repair_is_next_bounded_step_only_for_failed_page(self):
        self.setup_binding();self.advance('analysis');self.advance('storyboard')
        rows=[fixtures.page(n) for n in (1,2,3)];rows[1]['mustPreserve']={'unexpected':'shape'}
        self.answers=[{'pages':rows}]
        p=self.advance('bad-list');self.assertFalse(p['error']);self.assertTrue(p['repairPending'])
        self.assertEqual([r['page'] for r in p['suitePages']],[1,3])
        preserved={r['page']:r['robotSpecHash'] for r in p['suitePages']}
        before=self.engine.invoke_ai_director_chat.call_count
        self.advance('bad-list');self.assertEqual(before,self.engine.invoke_ai_director_chat.call_count)
        p=self.advance('repair');self.assertTrue(p['ready'])
        context=json.loads(self.engine.invoke_ai_director_chat.call_args.args[1][1]['content'][0]['text'])
        self.assertEqual(context['tool'],'write_page_prompts');self.assertEqual(context['pageNumbers'],[2])
        self.assertIn('mustPreserve',context['previousValidationErrors']['2'])
        self.assertEqual(context['previousInvalidDrafts'][0]['page'],2)
        self.assertTrue(all(preserved[r['page']]==r['robotSpecHash'] for r in p['suitePages'] if r['page'] in preserved))
        self.engine.start_ai_image_job.assert_not_called()

    def test_persistent_bad_page_has_bounded_automatic_repairs(self):
        self.setup_binding();self.advance('analysis');self.advance('storyboard')
        for attempt in range(3):
            nums=(1,2,3) if attempt==0 else (2,)
            rows=[fixtures.page(n) for n in nums]
            next(row for row in rows if row['page']==2)['mustPreserve']={'invalid':'shape'}
            self.answers=[{'pages':rows}];p=self.advance('invalid-'+str(attempt))
            if attempt<2:self.assertTrue(p['repairPending']);self.assertFalse(p['error'])
        self.assertIn('mustPreserve',p['error']);self.assertFalse(p['ready'])
        self.assertEqual([row['page'] for row in p['suitePages']],[1,3])
        self.engine.start_ai_image_job.assert_not_called()
