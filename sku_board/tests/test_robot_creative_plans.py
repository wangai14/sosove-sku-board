from copy import deepcopy
from unittest.mock import patch
import json
import unittest
from sku_board import design_robot as robot
from sku_board.tests import test_design_robot as fixtures
analysis,board,page=fixtures.analysis,fixtures.board,fixtures.page


class CreativePlanTests(fixtures.DesignRobotTests):
    # Existing regression cases deliberately inherited as well as new invariants.
    def test_full_creative_fields_exist_before_any_prompt_is_written(self):
        result=self.turn('plan_storyboard',numbers=[])
        self.assertEqual(result['blueprint']['schemaVersion'],2)
        self.assertEqual(result['creativePlanVersion'],2)
        self.assertEqual(result['pages'],[])
        self.assertTrue(all(all(k in p for k in robot.CREATIVE_FIELDS) for p in result['blueprint']['pages']))
        self.engine.start_ai_image_job.assert_not_called()

    def test_creative_plan_missing_fields_preserves_valid_siblings_and_resume(self):
        bad=board();bad['pages'][1].pop('mood');bad['pages'][2].pop('headline')
        self.answers=[analysis(),bad]
        with self.assertRaisesRegex(ValueError,'待补页 2,3'):self.turn('plan_storyboard',numbers=[])
        saved=robot.read(self.store,self.actor,self.project['sessionId'])
        self.assertEqual(list(saved['storyboardProgress']['pages']),['1'])
        before=deepcopy(saved['storyboardProgress']['pages']['1'])
        data=board();data['pages']=data['pages'][1:];self.answers=[data]
        result=self.turn('plan_storyboard',numbers=[])
        context=json.loads(self.engine.invoke_ai_director_chat.call_args.args[1][1]['content'][0]['text'])
        self.assertEqual(context['pageNumbers'],[2,3])
        self.assertEqual(result['blueprint']['pages'][0],before)
        self.assertEqual(result['storyboardProgress'],{})
        self.assertEqual(len([e for e in result['events'] if e['tool']=='analyze_images']),1)

    def test_raw_writer_drift_does_not_replace_saved_initial_plan(self):
        drift=page(1);drift.update(scene='错误重复房间',mood='错误氛围',effects='装饰粒子',sellingPoints=['未证实的功能'])
        self.answers=[analysis(),board(),{'pages':[drift]}]
        result=self.turn(numbers=[1]);p=result['pages'][0];saved=result['blueprint']['pages'][0]
        self.assertEqual(p['planSource'],'saved-creative-plan')
        for field in robot.CREATIVE_FIELDS:self.assertEqual(p[field],saved[field])
        self.assertIn('[THIS IMAGE]',p['resolvedPrompt'])
        for key in robot.CREATIVE_FIELDS:self.assertEqual(p['designContract'][key],p[key])
        self.assertIn(saved['scene'],p['resolvedPrompt'])
        self.assertIn('never on-image text',p['resolvedPrompt'])
        self.assertNotIn('错误重复房间',p['resolvedPrompt'])
        self.assertNotIn('错误重复房间',p['resolvedPrompt'])

    def test_no_silent_replacement_for_missing_exact_copy_in_renderer_prompt(self):
        wrong=page(1);wrong['imagePrompt']=wrong['imagePrompt'].replace('自然な一着','replacement')
        self.answers=[analysis(),board(),{'pages':[wrong]}]
        # The actual renderer output, not its unused prose draft, is guarded.
        with patch('sku_board.robot_prompt_compiler.compile_prompt',return_value='Missing final approved copy'):
            with self.assertRaisesRegex(ValueError,'实际提交提示词.*文案'):self.turn(numbers=[1])
        result=robot.read(self.store,self.actor,self.project['sessionId'])
        self.assertEqual(result['pages'],[])
        self.assertTrue(result['blueprint']['pages'])

    def test_duplicate_map_records_are_not_counted_as_complete(self):
        data=board();data['pages'].append(deepcopy(data['pages'][0]));self.answers=[analysis(),data]
        with self.assertRaisesRegex(ValueError,'待补页 1'):self.turn('plan_storyboard',numbers=[])
        result=robot.read(self.store,self.actor,self.project['sessionId'])
        self.assertEqual(sorted(result['storyboardProgress']['pages']),['2','3'])

    def test_white_plan_no_copy_or_human_and_required_creative_fields(self):
        data=board();p=data['pages'][0];p['kind']='white'
        with self.assertRaisesRegex(ValueError,'纯白底'):robot.clean_board(data,{'totalCount':3,'mainCount':2})
        p.update(headline='',labels=[],hasHuman=False)
        cleaned=robot.clean_board(data,{'totalCount':3,'mainCount':2})
        self.assertEqual(cleaned['pages'][0]['headline'],'')
        self.assertFalse(cleaned['pages'][0]['hasHuman'])
        p.pop('effects')
        with self.assertRaises(ValueError):robot.clean_board(data,{'totalCount':3,'mainCount':2})

    def test_diversity_report_warns_without_discarding_plan(self):
        data=board();data['pages'][1].update({k:data['pages'][0][k] for k in ('layout','shot','action')})
        cleaned=robot.clean_board(data,{'totalCount':3,'mainCount':2})
        report=robot.diversity_report(cleaned)
        self.assertEqual(report['status'],'review')
        self.assertTrue(any(w['pages']==[1,2] for w in report['warnings']))
        self.assertEqual(len(cleaned['pages']),3)

    def test_legacy_compact_board_still_compiles_and_reads(self):
        state=robot.load(self.store,self.actor,self.project['sessionId'])
        state['analysis']=analysis();state['blueprint']=board();state['blueprintVersion']=1
        for p in state['blueprint']['pages']:p['section']='main'
        raw=page(1);raw['scene']='旧版项目的新场景'
        compiled=robot.clean_page(raw,[1],state)
        self.assertEqual(compiled['scene'],'旧版项目的新场景')
        self.assertEqual(compiled['planSource'],'page-authoring')
        self.assertIn('旧版项目的新场景',compiled['resolvedPrompt'])


if __name__=='__main__':unittest.main()
