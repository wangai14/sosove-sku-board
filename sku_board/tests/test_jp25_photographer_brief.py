"""Exercise real prompt compilation and page routing, not aesthetic scores."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from sku_board import backend, jp25_creative, jp25_product, jp25_render
from sku_board.tests import test_jp25_text_design as text_design_fixtures
from sku_board.tests.test_jp25_workbench import image, upload


class PhotographerBriefTests(unittest.TestCase):
    def profile(self):
        return {'category':'Electric kettle','family':'appliance','identity':'Stainless electric kettle',
            'referenceMode':'textDesign','features':[
                {'part':'base','description':'Detachable base with a 75 cm cord'},
                {'part':'handle','description':'Closed black handle'}],
            'designChoices':[{'part':'lid','appearance':'A plain round lid without a decorative finial'}],
            'unknowns':['UNVERIFIED_HEATING_SPEED'],'sellingPointIntents':[]}

    def page(self):
        page=jp25_product.apply([{'page':4,'textPolicy':'requested','hasHuman':True}],
            {'_jp25ProductProfile':self.profile(),'_jp25RenderContractRequired':True})[0]
        page['visualEnhancement']={'approvedCopy':{'headline':'毎日、使いやすく','labels':['75cmコード']},
            'companyPromptLayers':dict(zip(jp25_render.LAYERS,[
                'Show the detachable-base benefit.', 'A calm daily task.',
                'Hands lift the kettle from its base beside a kitchen sink; side daylight reveals the metal.',
                'Headline 「毎日、使いやすく」 above the photograph; 「75cmコード」 points to the cord.',
                '#E5E8EF copy area; charcoal type.', 'Real documentary photography with readable Japanese.',
                'Keep the exact kettle and handle; do not invent a heating-speed claim.']))}
        return page

    def test_compiler_emits_photographic_prose_and_preserves_every_authored_layer(self):
        page=self.page();before=deepcopy(page)
        prompt=backend.ai_image_jp_company_remote_authored_execution_prompt(page,'Stainless kettle',25)
        self.assertIn('[JP25 PHOTOGRAPHER BRIEF v2]',prompt)
        self.assertIn('[AUTHORED PHOTOGRAPH AND LAYOUT]',prompt)
        for value in page['visualEnhancement']['companyPromptLayers'].values():self.assertIn(value,prompt)
        self.assertNotIn('"visualNarrative":',prompt)
        for string in ['毎日、使いやすく','75cmコード']:self.assertIn(string,prompt)
        self.assertEqual(page,before)

    def test_compact_identity_preserves_parts_dimensions_and_shared_design_without_audit_boilerplate(self):
        page=self.page()
        prompt=backend.ai_image_jp_company_remote_authored_execution_prompt(page,'Stainless kettle',25)
        for phrase in ['Stainless electric kettle','Detachable base with a 75 cm cord','Closed black handle',
                       'A plain round lid without a decorative finial']:self.assertIn(phrase,prompt)
        for excluded in ['Unknown features are not product facts','UNVERIFIED_HEATING_SPEED',
                         'In textDesign, unspecified geometry']:self.assertNotIn(excluded,prompt)
        self.assertLess(len(prompt),2300)

    def test_normalizer_retains_compact_identity_for_saved_plans(self):
        page=self.page()
        page['renderProductIdentity']+=' Extra documented structural detail.'*28+' IDENTITY_TAIL'
        pages=[{**original,**page,'page':original['page'],'headline':'毎日、使いやすく'}
               for original in text_design_fixtures.TextDesignTests().pages()]
        normalized=backend.normalize_ai_image_suite_plan(pages)
        self.assertTrue(normalized[0].get('renderProductIdentity'))
        self.assertEqual(normalized[0]['renderProductIdentity'],page['renderProductIdentity'])

    def test_tool_human_flag_matches_real_body_parts_and_product_only_pages(self):
        for has_human in (True,False):
            page=self.page();page['hasHuman']=has_human
            prompt=backend.ai_image_jp_company_remote_authored_execution_prompt(page,'Stainless kettle',25)
            self.assertEqual(backend.ai_image_prompt_has_human(prompt),has_human)

    def test_current_page_and_all_suite_context_expose_presentation_choices_without_other_claims(self):
        pages=[{'page':7,'sourcePointIndex':5,'role':'卖点5主图','focus':'Switching between two uses'},
               {'page':8,'sourcePointIndex':5,'role':'本土场景1','focus':'Use at work'}]
        context=json.loads(jp25_creative.build_photography_plan_messages(pages,{})[1]['content'].split('\n',1)[1])
        self.assertIn('presentationOptions',context['pages'][0])
        self.assertIn('comparison', ' '.join(context['pages'][0]['presentationOptions']))
        self.assertIn('interaction',' '.join(context['pages'][1]['presentationOptions']))
        self.assertEqual(context['pages'][0]['copyAuthority']['wording'],'draft')

    def test_real_dispatch_has_one_mapping_and_keeps_identity_and_layout_roles_distinct(self):
        factory=text_design_fixtures.TextDesignTests();pages=factory.pages()
        for p in pages:
            p['jp25RenderContractVersion']=jp25_render.VERSION
            p['renderProductIdentity']='White V-neck jumpsuit with 10 cm waistband and two separate wide legs.'
            v=p['visualEnhancement'];v['approvedCopy']={'headline':p['headline'],'labels':[]}
            v['companyPromptLayers']['layoutAndCopy']='Japanese headline 「'+p['headline']+'」 at upper left.'
        with patch.object(backend,'chatgpt2api_image_tasks_enabled',return_value=True),patch.object(
            backend,'generate_images_via_chatgpt2api_tasks',return_value={'outputs':[{'index':0,'image':(image(),'image/png')}],
                'errors':[],'pending':[],'taskIds':[],'timedOut':False}) as provider,patch.object(
            backend,'save_ai_image_outputs',return_value=([{'id':'fixture','name':'fixture.png'}],['preview'])),patch.object(
            backend,'ai_image_programmatic_typography_enabled',return_value=False):
            files={'reference0':upload(image()),'reference1':upload(image())}
            files['reference0'].filename='grey-trousers.png';files['reference1'].filename='person.png'
            result=backend.generate_ad_launch_ai_image_edit(factory.fields(pages),files,{'role':'admin'})
        prompt=provider.call_args.kwargs['prompts'][0]
        self.assertEqual(prompt.count('[REFERENCE MAP]'),1)
        self.assertNotIn('[JP25 TEXT-DESIGNED PRODUCT]',prompt)
        self.assertNotIn('[REFERENCE-ONLY ORIGINALS]',prompt)
        self.assertIn('identity only',prompt)
        self.assertIn('Image 1=person',prompt)
        self.assertIn('Image 2=layout',prompt)
        self.assertEqual([r[0] for r in provider.call_args.kwargs['reference_images_by_page'][0]],
                         ['person.png','grey-trousers.png'])
        self.assertIn('White V-neck jumpsuit',prompt)
        self.assertEqual(result['materials'][0]['referenceCount'],2)


if __name__=='__main__':unittest.main()
