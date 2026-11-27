from copy import deepcopy
import unittest

from sku_board import robot_prompt_compiler as compiler
from sku_board.tests.test_design_robot import page
from sku_board.tests.test_robot_execution_contract import ExecutionContractTests
from sku_board.tests import test_design_robot as fixtures
from sku_board import design_robot as robot


class PromptOptimizationTests(unittest.TestCase):
    def state(self):
        state=ExecutionContractTests().state()
        state['language']='Japanese';state['size']='1500x2000'
        state['blueprint']={'globalStyle':{'aesthetic':'自然纪实','person':'同一成年模特','colorTone':'灰白中性色'},'pages':[]}
        state['analysis']['images'][1]['textInventory']=['广告中文','WEEKEND HUB','51%棉 49%莱赛尔']
        return state

    def row(self):
        return {**page(1),'kind':'editorial','variantIds':['beige'],
            'visualMechanism':{'buyerQuestion':'腰头结构如何？','demonstration':'转身时展示腰头位置',
                'frameStructure':'整体与局部双联','readingPath':'整体到局部','avoid':['遮挡腰头']},
            'composition':{'crop':'完整头顶至鞋底','headlineLines':['自然な','一着']},
            'referenceRoles':[{'index':1,'sourceIndex':1,'role':'product'},{'index':2,'sourceIndex':2,'role':'detail'}]}

    def test_single_render_text_retains_exact_copy_not_audit_json_or_source_ocr(self):
        s=self.state();r=self.row();before=deepcopy((s,r))
        text=compiler.compile_prompt(s,r,r['referenceRoles'])
        for value in ['自然な一着','日常に','自然な\n一着','转身时展示腰头位置','整体与局部双联','1500x2000','Image 2']:
            self.assertIn(value,text)
        for value in ['legibleSourceText','广告中文','WEEKEND HUB','51%棉 49%莱赛尔','AUTHORITATIVE PER-IMAGE DESIGN CONTRACT']:
            self.assertNotIn(value,text)
        self.assertEqual(text.count('[HUMAN REALISM]'),1)
        self.assertEqual((s,r),before)

    def test_page_specific_visual_and_crop_precede_shared_style_without_new_claims(self):
        s=self.state();r=self.row()
        s['designAnalysisReport']={'copyAngle':'FAKE 100% RESULT'}
        text=compiler.compile_prompt(s,r,r['referenceRoles'])
        sections=['[REFERENCE AUTHORITY]','[THIS IMAGE]','[VISUAL MECHANISM]','[COMPOSITION]','[ART DIRECTION]','[EXACT COPY]','[HUMAN REALISM]']
        positions=[text.index(x) for x in sections]
        self.assertEqual(positions,sorted(positions))
        self.assertNotIn('FAKE 100% RESULT',text)
        compiler.validate_copy(r,text)

    def test_only_hands_get_local_realism_and_white_has_no_human_or_copy(self):
        s=self.state();r=self.row();r['composition']['crop']='仅手部与面料，不露脸'
        text=compiler.compile_prompt(s,r,r['referenceRoles'])
        self.assertIn('[HANDS REALISM]',text);self.assertNotIn('individual hair strands',text)
        self.assertNotIn('同一成年模特',text);self.assertIn('do not add a face',text)
        r.update(kind='white',hasHuman=False,headline='',labels=[],subtitle='',sellingModules=[])
        text=compiler.compile_prompt(s,r,r['referenceRoles'])
        self.assertIn('Pure white',text);self.assertNotIn('[EXACT COPY]',text)
        self.assertNotIn('[HUMAN REALISM]',text);self.assertNotIn('[HANDS REALISM]',text)

    def test_badges_are_reviewed_and_explicit_label_repairs_are_traceable(self):
        s=self.state();r=self.row();r['labels']=['2024 COLLECTION','全4色展開・実物撮影','BARREL SLACKS']
        findings=compiler.audit_page(s,r)
        self.assertTrue({'unsupported_year','synthetic_photo_claim'}<={x['code'] for x in findings})
        fixed,changes=compiler.repair_labels(s,r)
        self.assertEqual(r['labels'],['2024 COLLECTION','全4色展開・実物撮影','BARREL SLACKS'])
        self.assertEqual(fixed['labels'],['全4色展開','BARREL SLACKS'])
        self.assertEqual(fixed['headline'],r['headline']);self.assertEqual(len(changes),2)
        s['requirements']='指定2024 COLLECTION标签';fixed,_=compiler.repair_labels(s,r)
        self.assertIn('2024 COLLECTION',fixed['labels'])

    def test_material_scope_stays_bound_to_sku_not_all_colorways(self):
        s=self.state();r=self.row();r['variantIds']=['beige','black'];r['labels']=['51% COTTON / 49% LYOCELL']
        self.assertIn('material_scope',[f['code'] for f in compiler.audit_page(s,r)])
        r['variantIds']=['beige']
        self.assertNotIn('material_scope',[f['code'] for f in compiler.audit_page(s,r)])

    def test_suite_review_reports_strategy_drift_and_repeated_material_chapter(self):
        s=self.state();s['blueprint']['globalStyle']['mainStrategy']='P1 四色选色；P2 面料肌理'
        first={**self.row(),'title':'面料微距','goal':'观察纹理','layoutFamily':'material_closeup'}
        second={**deepcopy(first),'page':2,'title':'面料特写'}
        s['pages']={'1':first,'2':second};s['blueprint']['pages']=[first,second]
        result=compiler.review(s)
        codes={x['code'] for x in result['warnings']}
        self.assertIn('strategy_drift',codes);self.assertIn('adjacent_material',codes)
        self.assertIn('identity_missing',{x['code'] for x in result['pages'][0]['findings']})

    def test_identity_reference_never_becomes_product_authority(self):
        s=self.state();r=self.row();refs=[{'index':1,'sourceIndex':4,'role':'product'}]
        with self.assertRaises(ValueError):compiler.compile_prompt(s,r,refs)

    def test_recompile_does_not_remap_the_already_numbered_old_renderer_text(self):
        s=self.state();r=self.row();r['resolvedPrompt']='Old upload Image 99, not an original source citation.'
        r['imagePrompt']='Old authoring draft citing Image 98.'
        text=compiler.compile_prompt(s,r,r['referenceRoles'])
        self.assertNotIn('Image 99',text);self.assertNotIn('Image 98',text)

    def test_optional_physical_direction_reaches_execution_and_invalid_types_fail(self):
        from sku_board import robot_visual_mechanism as mechanism
        s=self.state();r=self.row()
        physical={'physicalAction':'向前迈一步后停下','materialResponse':'裤脚随重心变化形成自然褶皱','lightInteraction':'左侧窗光在折痕处形成细小阴影'}
        r['visualMechanism']=mechanism.clean({**r['visualMechanism'],**physical},r)
        text=compiler.compile_prompt(s,r,r['referenceRoles'])
        for value in physical.values():self.assertIn(value,text)
        with self.assertRaises(ValueError):mechanism.clean({'physicalAction':[]},r)




class PromptRecompileTests(fixtures.DesignRobotTests):
    def test_explicit_recompile_keeps_other_pages_archives_old_and_never_renders(self):
        result=self.turn(numbers=[1,2]);s=robot.load(self.store,self.actor,result['sessionId'])
        s['pages']['1'].pop('rendererCompilerVersion',None)
        s['pages']['1']['labels'].append('2024 COLLECTION')
        s['blueprint']['pages'][0]['labels'].append('2024 COLLECTION')
        s['accepted']['1']=s['pages']['1']['specHash'];robot.save(self.store,self.actor,s)
        before=deepcopy(s);calls=self.engine.invoke_ai_director_chat.call_count
        payload={'sessionId':s['sessionId'],'revision':s['revision'],'requestId':'compact1','pageNumbers':[1],'repairLabels':True}
        new=robot.recompile(self.store,self.actor,payload)
        self.assertEqual(new['pages'][1],before['pages']['2'])
        self.assertNotIn('2024 COLLECTION',new['pages'][0]['labels'])
        self.assertNotIn('1',new['accepted'])
        self.assertNotEqual(new['pages'][0]['specHash'],before['pages']['1']['specHash'])
        self.assertEqual(robot.load(self.store,self.actor,s['sessionId'])['promptArchives'][-1]['pages']['1'],before['pages']['1'])
        self.assertEqual(robot.recompile(self.store,self.actor,payload),new)
        self.assertEqual(self.engine.invoke_ai_director_chat.call_count,calls)
        self.engine.start_ai_image_job.assert_not_called()

    def test_read_only_review_does_not_change_page_signatures_or_adoption(self):
        result=self.turn(numbers=[1]);s=robot.load(self.store,self.actor,result['sessionId'])
        s['accepted']['1']=s['pages']['1']['specHash'];robot.save(self.store,self.actor,s)
        before=deepcopy(s);exposed=robot.read(self.store,self.actor,s['sessionId'])
        self.assertEqual(exposed['promptQualityReview']['version'],compiler.VERSION)
        self.assertEqual(robot.load(self.store,self.actor,s['sessionId']),before)

if __name__=='__main__':unittest.main()
