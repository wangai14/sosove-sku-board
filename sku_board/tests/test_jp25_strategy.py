import json
import unittest
from copy import deepcopy
from unittest.mock import patch

from sku_board import backend, jp25_continuous as director, jp25_workbench as wb
from sku_board import jp25_strategy as strategy
from sku_board.tests import test_jp25_continuous_director as fixture
from sku_board.tests import test_jp34_slots as apparel


def example():
    return {'audience':{'profile':'Japanese urban women aged 20-35', 'motivation':'Versatile daily outfits',
                        'concerns':['Fit when seated','Which color to choose']},
            'globalStyle':{'aesthetic':'Japanese editorial', 'colorMood':'Neutral low saturation',
                'emotionalTone':'Relaxed confidence', 'casting':'Use the selected identity, current brief age',
                'outfit':'Source-appropriate short top and shoes', 'lighting':'Soft side daylight',
                'typography':'Clear headline, proof labels, readable explanation', 'informationDensity':'Standard'},
            'mainStrategy':{'objective':'MAIN_STRATEGY hook and overview',
                'sequence':['Silhouette','Visible construction','Daily styling','Documented colors'],
                'proofMethods':['Wearing view','Observed detail']},
            'detailStrategy':{'objective':'DETAIL_STRATEGY resolve purchase concerns',
                'sequence':['Concern','Visible construction','Observed fabric','Color selection'],
                'proofMethods':['Anchored close-up','Three-scene use matrix']}}


class StrategyTests(unittest.TestCase):
    def test_normalization_is_bounded_whitelisted_and_idempotent(self):
        raw=example(); raw['secret']='drop'; raw['audience']['profile']='x'*2000
        result=strategy.normalize(raw)
        self.assertNotIn('secret',result)
        self.assertLess(len(result['audience']['profile']),2000)
        self.assertEqual(strategy.normalize(result),result)

    def test_legacy_briefs_stay_valid_and_partial_strategy_is_not_a_false_pass(self):
        old=wb.normalize_brief(fixture.brief_payload(),[1,2])
        self.assertNotIn('strategy',old)
        self.assertTrue(wb.brief_report(old)['ready'])
        self.assertFalse(strategy.report({})['complete'])
        partial=strategy.normalize({'audience':{'profile':'Current product customer'},'mainStrategy':[]})
        self.assertEqual(strategy.report(partial)['missingBlocks'],['audience','globalStyle','mainStrategy','detailStrategy'])
        self.assertNotIn('[]',json.dumps(partial))

    def test_new_brief_preserves_strategy_and_reports_all_four_blocks(self):
        brief=wb.normalize_brief({**fixture.brief_payload(),'strategy':example()},[1,2])
        self.assertTrue(strategy.report(brief['strategy'])['complete'])
        self.assertTrue(wb.brief_report(brief)['strategy']['complete'])

    def test_section_selection_uses_actual_section_not_hardcoded_ten_or_twenty(self):
        s=strategy.normalize(example())
        self.assertIn('MAIN_STRATEGY',strategy.prompt_block(s,'main'))
        self.assertNotIn('DETAIL_STRATEGY',strategy.prompt_block(s,'main'))
        self.assertIn('DETAIL_STRATEGY',strategy.prompt_block(s,'detail'))
        brief=wb.normalize_brief({**fixture.brief_payload(),'strategy':example()},[1,2])
        self.assertIn('DETAIL_STRATEGY',wb.brief_prompt_block(2,brief,section='detail'))
        self.assertNotIn('MAIN_STRATEGY',wb.brief_prompt_block(2,brief,section='detail'))

    def test_schema_is_requested_in_same_existing_brief_turn(self):
        q=director._brief_request(apparel.Apparel34Tests().plan())
        self.assertTrue(q['creativeBriefOnly'])
        self.assertEqual(set(q['strategySchema']),{'audience','globalStyle','mainStrategy','detailStrategy'})
        self.assertIn('not measured research',q['instruction'])
        self.assertIn('strategyVersion',director._context(fixture.pages(),{}))

    def test_complete_strategy_reuses_existing_turn_and_reaches_page_author(self):
        calls=[]
        def invoke(messages):
            q=json.loads(messages[-1]['content'].split('\n',1)[1]); calls.append(q)
            if q.get('creativeBriefOnly'):
                return {**fixture.brief_payload(),'strategy':example()},1
            self.assertEqual(q['creativeBrief']['strategy']['audience']['profile'],example()['audience']['profile'])
            return {'pages':[fixture.record(n) for n in q['requestedPageNumbers']]},1
        draft,_=director.author(fixture.pages(),{},invoke)
        self.assertEqual(len(calls),2,'One brief turn and one existing page batch only')
        self.assertEqual(len(draft['records']),2)
        self.assertTrue(draft['creativeBriefReport']['strategy']['complete'])
        self.assertTrue(director.cached_policy_current({'_jp25ContinuousDraft':draft}))
        old=deepcopy(draft)
        context=json.loads(old['messages'][1]['content'].split('\n',1)[1]);context.pop('strategyVersion')
        old['messages'][1]['content']='[COMPLETE SUITE INPUT]\n'+json.dumps(context)
        self.assertFalse(director.cached_policy_current({'_jp25ContinuousDraft':old}))

    def test_identical_main_and_detail_strategies_are_reported_not_silently_complete(self):
        value=example();value['detailStrategy']=deepcopy(value['mainStrategy'])
        result=strategy.report(value)
        self.assertFalse(result['complete'])
        self.assertTrue(result['duplicateSectionStrategies'])

    def test_actual_apply_and_backend_roundtrip_keep_main_detail_guidance(self):
        pages=apparel.Apparel34Tests().plan()
        brief=wb.normalize_brief({**fixture.brief_payload(pages),'strategy':example()})
        authored=apparel.Apparel34Tests().authored()
        records={str(p['page']):{'page':p['page'],'sourcePointIndex':p.get('sourcePointIndex',0),
            'hasHuman':p['hasHuman'],'scene':p['scene'],
            **deepcopy(p['visualEnhancement'])} for p in authored}
        analysis={'_jp25ContinuousDraft':{'creativeBrief':brief,'direction':{},'records':records}}
        applied=director.apply(pages,analysis)
        self.assertIn('MAIN_STRATEGY',applied[16]['modelPrompt'])
        self.assertIn('DETAIL_STRATEGY',applied[20]['modelPrompt'])
        restored=backend.normalize_ai_image_suite_plan(json.dumps(applied),34)
        self.assertIn('DETAIL_STRATEGY',restored[20]['jp25CreativeDirection'])
        self.assertTrue(strategy.report(restored[0]['jp25CreativeBrief']['strategy'])['complete'])
        self.assertNotIn('Strategy audience',restored[17]['modelPrompt'])

    def test_public_plan_result_exposes_strategy_to_the_panel(self):
        pages=apparel.Apparel34Tests().authored()
        pages[0]['jp25CreativeBrief']=wb.normalize_brief({**fixture.brief_payload(pages),'strategy':example()})
        with patch.object(backend,'shared_ai_director_enabled',return_value=True), patch.object(
                backend,'refine_ai_image_suite_plan_with_director',return_value=(pages,{'status':'ok'})):
            result=backend.plan_ai_image_suite({'suiteKey':backend.AI_IMAGE_LANDING_SUITE_KEY,
                'prompt':'女士阔腿裤','suiteBrief':apparel.BRIEF,'suiteCount':34,'useDirector':True}, {'role':'admin'})
        self.assertEqual(result['director']['creativeBrief']['strategy']['audience']['profile'],
                         example()['audience']['profile'])
        self.assertTrue(result['director']['creativeBriefReport']['strategy']['complete'])


if __name__=='__main__':unittest.main()
