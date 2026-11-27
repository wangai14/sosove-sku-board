from copy import deepcopy
import json
import unittest
from sku_board import robot_analysis_report as reports, design_robot as robot
from sku_board.tests import test_design_robot as fixtures


def report():
    return {'briefSummary':'先明确圆领结构，再展示日常穿搭。',
        'audienceInsights':['日常搭配是设计假设，具体年龄待确认'],
        'sellingPointInsights':[{'point':'绿色圆领','buyerQuestion':'领口如何搭配？','factIndexes':[1],
            'sourceIndexes':[1,99],'basis':'visible','scene':'早晨整理衣领','demonstration':'手轻触领缘','copyAngle':'以可见领型讲穿搭'}],
        'sceneIdeas':[{'scene':'书店入口','action':'取下外套露出领口','featureInFrame':'圆领边缘','composition':'上身中景','whyDifferent':'与静态细节页不同'}],
        'referenceLessons':[{'sourceIndexes':[1],'borrow':'借鉴留白','avoid':'忽略原图促销文字'}],
        'conflicts':[{'input':'若旧需求写成阔腿裤','visibleEvidence':'原图圆领短袖','suggestion':'确认商品品类','sourceIndexes':[1]}],
        'promptGuidance':{'mainVisual':'一张图一个领口展示动作','sceneAction':'用动作解释卖点','typography':'主标题先读','lighting':'侧光看领缘','consistency':'原图绿色不变'},
        'missingInputs':['真实面料与尺码资料待确认']}


class AnalysisReportTests(unittest.TestCase):
    def state(self):
        return {'requirements':'绿色圆领短袖，做日本通勤图','market':'JP','language':'Japanese',
                'analysis':fixtures.analysis(),'references':[{'index':1,'role':'product','hash':'abc'}]}

    def test_report_keeps_inferences_separate_from_original_facts_and_filters_sources(self):
        state=self.state();before=deepcopy(state);cleaned=reports.clean(report(),state)
        self.assertEqual(cleaned['sellingPointInsights'][0]['sourceIndexes'],[1])
        state['designAnalysisReport']=cleaned;shown=reports.public(state)
        self.assertEqual(shown['facts'],before['analysis']['facts'])
        self.assertEqual(shown['status'],'ready')
        self.assertEqual(shown['interpretation']['sellingPointInsights'][0]['status'],'design_proposal')
        self.assertEqual(before['analysis'],state['analysis'])

    def test_unbacked_claim_does_not_gain_visible_fact_authority(self):
        state=self.state();raw=report();raw['sellingPointInsights'][0].update(point='抗皱100%',sourceIndexes=[99],factIndexes=[99])
        cleaned=reports.clean(raw,state)
        self.assertEqual(cleaned['sellingPointInsights'][0]['basis'],'unverified')
        self.assertNotIn('抗皱100%',state['analysis']['facts'])

    def test_legacy_and_partial_reports_are_nonblocking_and_honest(self):
        state=self.state();shown=reports.public(state)
        self.assertEqual(shown['status'],'missing');self.assertFalse(shown['interpretation'])
        cleaned=reports.clean({'sellingPointInsights':{'point':'圆领','sourceIndexes':'bad'},'sceneIdeas':[None]},state)
        self.assertIsInstance(cleaned,dict)
        self.assertTrue(cleaned['warnings'])

    def test_changed_source_or_brief_marks_report_stale_and_excludes_context(self):
        state=self.state();state['designAnalysisReport']=reports.clean(report(),state)
        self.assertTrue(reports.context(state))
        state['requirements']='商品需求已变化'
        self.assertEqual(reports.public(state)['status'],'stale')
        self.assertEqual(reports.context(state),{})

    def test_actual_manifest_hash_change_invalidates_report_without_changing_observations(self):
        state=self.state();state['designAnalysisReport']=reports.clean(report(),state)
        state['references'][0]['hash']='replacement-product-digest'
        self.assertEqual(reports.public(state)['status'],'stale')
        self.assertEqual(reports.context(state),{})

    def test_optional_malformed_fields_do_not_fail_product_analysis(self):
        state=self.state();raw=report();raw['sellingPointInsights'][0]['basis']={'type':'visible'}
        self.assertEqual(reports.clean(raw,state)['sellingPointInsights'][0]['basis'],'unverified')
        state['designAnalysisReport']='malformed historical addition'
        self.assertEqual(reports.public(state)['status'],'missing')

    def test_fresh_initial_report_takes_precedence_over_stale_supplement(self):
        state=self.state();state['designAnalysisReport']=reports.clean(report(),state)
        state['requirements']='新的商品简报'
        state['analysis']['designBrief']=reports.clean(report(),state)
        self.assertEqual(reports.public(state)['status'],'ready')


class AnalysisReportWorkflowTests(unittest.TestCase):
    invoke=fixtures.DesignRobotTests.invoke
    turn=fixtures.DesignRobotTests.turn
    def setUp(self):fixtures.DesignRobotTests.setUp(self)

    def test_supplement_rereads_images_but_preserves_signed_plan_acceptance_and_renders(self):
        self.project=self.turn(numbers=[1]);p=self.project['pages'][0]
        robot.accept(self.store,self.actor,{'sessionId':self.project['sessionId'],'page':1,'specHash':p['specHash']})
        before=robot.load(self.store,self.actor,self.project['sessionId']);before['renders']['old']={'page':1,'jobId':'existing'};robot.save(self.store,self.actor,before)
        self.answers=[report()]
        result=self.turn('analyze_brief',numbers=[],request='supplement-1',message='补充图片与卖点分析报告，保留方案')
        after=robot.load(self.store,self.actor,self.project['sessionId'])
        for key in ('analysis','blueprint','blueprintVersion','pages','accepted','renders'):self.assertEqual(after[key],before[key],key)
        self.assertEqual(result['designAnalysisReport']['status'],'ready')
        messages=self.engine.invoke_ai_director_chat.call_args.args[1]
        self.assertEqual(json.loads(messages[1]['content'][0]['text'])['tool'],'analyze_brief')
        self.assertTrue(any(c['type']=='image_url' for c in messages[1]['content']))
        calls=self.engine.invoke_ai_director_chat.call_count
        robot.turn(self.engine,self.store,self.actor,{'sessionId':self.project['sessionId'],'revision':before['revision'],'requestId':'supplement-1','action':'analyze_brief','pageNumbers':[],'message':'补充图片与卖点分析报告，保留方案'})
        self.assertEqual(self.engine.invoke_ai_director_chat.call_count,calls)
        self.engine.start_ai_image_job.assert_not_called()

    def test_initial_analysis_can_carry_optional_report_and_next_plan_receives_proposals(self):
        a=fixtures.analysis();a['designBrief']=report();self.answers=[a]
        self.project=self.turn('analyze_images',numbers=[],request='new-analysis')
        self.assertEqual(self.project['designAnalysisReport']['status'],'ready')
        self.project=self.turn('plan_storyboard',numbers=[],request='new-plan')
        contexts=[json.loads(c.args[1][1]['content'][0]['text']) for c in self.engine.invoke_ai_director_chat.call_args_list]
        self.assertTrue(any(c.get('designBriefInsights',{}).get('sellingPointInsights') for c in contexts if c['tool']=='plan_storyboard'))
