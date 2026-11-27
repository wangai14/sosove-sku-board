from copy import deepcopy
import json
import unittest

from sku_board import design_robot as robot, robot_detail_policy as policy
from sku_board.tests import test_design_robot as fixtures


class StoryboardSourceRepairTests(unittest.TestCase):
    setUp = fixtures.DesignRobotTests.setUp
    invoke = fixtures.DesignRobotTests.invoke
    turn = fixtures.DesignRobotTests.turn

    def test_manifest_does_not_mutate_or_guess_unconfirmed_sku_sources(self):
        s={'analysis':{'images':[{'index':1,'role':'usage','observations':['black']}],
                      'skuVariants':[{'id':'check','status':'unconfirmed','sourceIndexes':[1]}]}}
        progress={'invalidDrafts':{'21':{'variantIds':['check'],'evidence':'原图1'}}}
        before=deepcopy((s,progress))
        self.assertEqual(policy.storyboard_source_repairs(s,progress,[21]),{})
        self.assertEqual((s,progress),before)

    def test_retry_gets_field_specific_allowed_sources_and_preserves_valid_siblings(self):
        self.images.append(('check.png',b'checked-garment-original','image/png'))
        self.project=robot.create(self.store,self.actor,{'requestId':'two-skus','mainCount':2,'detailCount':1},self.images)
        # Historical projects keep their global-number checkpoint protocol.
        # This test deliberately exercises its field-specific repair guidance.
        legacy=robot.load(self.store,self.actor,self.project['sessionId'])
        legacy.pop('sourceScopePolicyVersion');robot.save(self.store,self.actor,legacy)
        a=fixtures.analysis()
        a['images'].append({**deepcopy(a['images'][0]),'index':2,'observations':['灰底白线格纹裙背面','黑色针织腰部拼接']})
        a['skuVariants']=[{'id':'solid','name':'纯色','status':'observed','sourceIndexes':[1],'trim':'纯色'},
                          {'id':'check','name':'格纹','status':'observed','sourceIndexes':[2],'trim':'白线格纹'}]
        b=fixtures.board()
        for r in b['pages']:r['variantIds']=['solid']
        b['pages'][1].update(variantIds=['check'],evidence='原图1、2可见腰部拼接',sellingPoints=['腰部拼接'])
        self.answers=[a,b]
        with self.assertRaisesRegex(ValueError,'待补页 2.*配色冲突'):
            self.turn('plan_storyboard',numbers=[],request='source-repair')
        before=robot.load(self.store,self.actor,self.project['sessionId'])
        saved=deepcopy(before['storyboardProgress']['pages'])
        fixed=deepcopy(b['pages'][1]);fixed['evidence']='原图2可见格纹款的背面腰部拼接'
        self.answers=[{'pages':[fixed]}]
        result=self.turn('plan_storyboard',numbers=[],request='source-repair')
        context=json.loads(self.engine.invoke_ai_director_chat.call_args.args[1][1]['content'][0]['text'])
        repair=context['sourceRepairPlans']['2']
        self.assertEqual(context['pageNumbers'],[2])
        self.assertEqual(repair['selectedVariantIds'],['check'])
        self.assertEqual(repair['allowedProductSources'],[2])
        self.assertEqual(repair['conflicts'][0]['field'],'evidence')
        self.assertEqual(repair['conflicts'][0]['invalidOriginalImages'],[1])
        self.assertIn('灰底白线格纹裙背面',repair['sourceFacts'][0]['observations'])
        self.assertTrue(repair['retainSelectedVariantScope'])
        self.assertIn('Do not simply replace',repair['instruction'])
        for key in ['1','3']:
            self.assertEqual(result['blueprint']['pages'][int(key)-1],saved[key])
        self.engine.start_ai_image_job.assert_not_called()


if __name__=='__main__':unittest.main()
