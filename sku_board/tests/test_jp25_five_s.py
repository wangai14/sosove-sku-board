from copy import deepcopy
import json
import unittest
from sku_board import backend,jp25_art_direction,jp25_creative,jp25_visual_brief,jp25_semantic
from sku_board.tests import test_jp25_direct_prompt as fixtures


class FiveSTests(unittest.TestCase):
    def test_elastic_waist_is_a_mechanism_closeup_not_a_full_silhouette(self):
        direction=jp25_art_direction.evidence_direction({'role':'卖点2主图','focusTitle':'腰部弹力','jp25ProductFamily':'apparel'})
        self.assertIn('dominant close-up',direction)
        self.assertNotIn('real silhouette',direction)

    def test_five_s_guidance_reaches_planner_and_actual_page_author_without_new_output_fields(self):
        page=fixtures.DirectPromptTests().page();page.update({'focusTitle':'防滑握柄','role':'卖点主图'})
        plan=jp25_creative.build_photography_plan_messages([page],{})
        context=json.loads(plan[1]['content'].split('\n',1)[1])
        self.assertIn('visualDecisionGuide',context['pages'][0])
        self.assertIn('FIVE-S VISUAL DECISIONS',plan[0]['content'])
        shape=context['responseShape']['pages'][0]
        self.assertNotIn('fiveS',shape)
        request=backend.build_ai_director_page_refinement_messages([page],{},backend.AI_IMAGE_LANDING_SUITE_KEY,'JP',{})
        text=json.dumps(request,ensure_ascii=False)
        self.assertIn('visualDecisionGuide',text)
        self.assertIn('FIVE-S VISUAL DECISIONS',text)
        self.assertIn('contact',text)

    def test_optional_reference_clues_survive_but_do_not_become_product_facts(self):
        source=[{'index':1,'role':'styleset','layout':'Offset headline over quiet wall',
            'useAs':'art-direction-only','exclude':'Reference garment and claims',
            'visualClues':{'subject':'One standing model','style':'Soft natural daylight',
                'shot':'Waist-height full body','setting':'Pale living room','lighting':'Side window reveals cloth folds'}}]
        result=backend.normalize_ai_director_reference_breakdown(source)
        self.assertEqual(result[0].get('visualClues'),source[0]['visualClues'])
        self.assertEqual(result[0]['product'],'')
        self.assertEqual(result[0]['useAs'],'art-direction-only')
        self.assertNotIn('visualClues',backend.normalize_ai_director_reference_breakdown([{'index':1,'role':'person','layout':'Portrait'}])[0])

    def test_final_image_prompt_does_not_print_internal_decision_metadata(self):
        page=fixtures.DirectPromptTests().page();page['visualDecisionGuide']={'focus':'INTERNAL_GUIDE_ONLY'}
        before=deepcopy(page)
        prompt=backend.ai_image_jp_company_remote_authored_execution_prompt(page,'Kettle',25)
        self.assertNotIn('INTERNAL_GUIDE_ONLY',prompt)
        self.assertEqual(page,before)

    def test_guidance_transfers_across_categories_and_respects_page_jobs(self):
        for title,family in [('腰部弹力','apparel'),('防滑握柄','appliance'),('取り外せる台座','appliance'),('幅広の持ち手と滑りにくいグリップ','bag')]:
            page={'role':'卖点主图','focusTitle':title,'jp25ProductFamily':family}
            guide=jp25_visual_brief.page_guidance(page)
            self.assertEqual(guide['evidenceKind'],'mechanism')
            if family!='apparel':
                self.assertNotIn('waist',str(guide))
                self.assertNotIn('sleeve',str(guide))
        for role,kind in [('品牌首屏','hero'),('本土场景1','lifestyle'),('痛点2','painSolution')]:
            guide=jp25_visual_brief.page_guidance({'role':role,'focusTitle':'腰部弹力'})
            self.assertEqual(guide['evidenceKind'],kind)
            self.assertNotIn('dominant close-up',guide['priority'])

    def test_photography_repair_shape_includes_existing_storyboard(self):
        page=fixtures.DirectPromptTests().page()
        request=jp25_semantic.messages('photography',[page],{},[{}],{})
        context=json.loads(request[1]['content'].split('\n',1)[1])
        self.assertIn('storyboard',context['responseShape']['pages'][0]['corrected'])


if __name__=='__main__':unittest.main()
