from copy import deepcopy
import json
import unittest
from sku_board import backend, jp25_creative, jp25_semantic, jp25_photography_batches
from sku_board.tests import test_jp25_creative_integration as integration_fixtures
from sku_board.tests import test_jp25_direct_prompt as prompt_fixtures

CASTING='The selected woman has shoulder-length dark brown waves and a side part.'


class SubjectHandoffTests(unittest.TestCase):
    def analysis(self):
        a=integration_fixtures.Jp25CreativeIntegrationTests.analysis()
        a['referenceBreakdown']=[{'index':6,'role':'person','product':'Woman portrait','personIdentity':CASTING},
            {'index':11,'role':'person','product':'Other portrait','personIdentity':'UNSELECTED_PIXIE_HAIR'},
            {'index':5,'role':'scene','layout':'Room','personIdentity':'SCENE_PERSON_MUST_NOT_TRANSFER'}]
        a['_jp25PhotographyPlan']['visualBible']['casting']=CASTING
        return a

    def test_person_observations_survive_only_the_person_role(self):
        rows=backend.normalize_ai_director_reference_breakdown(self.analysis()['referenceBreakdown'])
        self.assertEqual(next(r for r in rows if r['index']==6).get('personIdentity'),CASTING)
        self.assertNotIn('personIdentity',next(r for r in rows if r['role']=='scene'))

    def test_casting_survives_plan_normalization_and_reaches_every_author(self):
        a=self.analysis();pages=integration_fixtures.Jp25CreativeIntegrationTests.pages()
        normalized=jp25_creative.normalize_photography_plan(a['_jp25PhotographyPlan'],pages)
        self.assertEqual(normalized['visualBible'].get('casting'),CASTING)
        for p in [pages[0],pages[23]]:
            request=backend.build_ai_director_page_refinement_messages([p],a,backend.AI_IMAGE_LANDING_SUITE_KEY,'JP')
            body=json.dumps(request,ensure_ascii=False)
            self.assertIn(CASTING,body)
            self.assertIn('[Shared subject identity]',body)

    def test_shared_casting_reaches_render_without_forcing_a_face_into_product_only_crop(self):
        a=self.analysis();pages=integration_fixtures.Jp25CreativeIntegrationTests.pages()
        planned=jp25_creative.apply_photography_plan(pages,a['_jp25PhotographyPlan'])
        self.assertEqual(planned[0].get('renderPersonIdentity'),CASTING)
        p=prompt_fixtures.DirectPromptTests().page();p['renderPersonIdentity']=CASTING;p['hasHuman']=True
        before=deepcopy(p)
        prompt=backend.ai_image_jp_company_remote_authored_execution_prompt(p,'Kettle',25)
        self.assertIn(CASTING,prompt)
        self.assertIn('If face or hair is visible',prompt)
        self.assertEqual(p,before)
        restored=backend.normalize_ai_image_suite_plan([{**p,'page':1,'role':'detail',
            'focus':'Detachable kettle','composition':'Close-up','headline':'毎日、使いやすく'}],1)[0]
        self.assertEqual(restored.get('renderPersonIdentity'),CASTING)
        p['hasHuman']=False
        self.assertNotIn(CASTING,backend.ai_image_jp_company_remote_authored_execution_prompt(p,'Kettle',25))

    def test_planner_and_reviewer_get_same_primary_person_without_guessing_unknown_hair(self):
        a=self.analysis();p=integration_fixtures.Jp25CreativeIntegrationTests.pages()[0]
        request=jp25_creative.build_photography_plan_messages([p],a)
        context=json.loads(request[1]['content'].split('\n',1)[1])
        subject=context['sharedSubjects']['person']
        self.assertEqual(subject['referenceIndex'],6)
        self.assertEqual(subject['observedAppearance'],CASTING)
        self.assertNotIn('UNSELECTED_PIXIE_HAIR',json.dumps(subject))
        request=jp25_semantic.messages('photography',[p],a,[{}])
        context=json.loads(request[1]['content'].split('\n',1)[1])
        self.assertEqual(context['sharedSubjects']['person'],subject)
        legacy=deepcopy(a);legacy['referenceBreakdown'][0].pop('personIdentity')
        legacy['_jp25PhotographyPlan']['visualBible'].pop('casting')
        request=jp25_creative.build_photography_plan_messages([p],legacy)
        context=json.loads(request[1]['content'].split('\n',1)[1])
        self.assertEqual(context['sharedSubjects']['person']['observedAppearance'],'')

    def test_explicit_single_page_envelope_keeps_model_content_without_guessing_page_ids(self):
        record={'page':4,'visualEnhancement':{'imagePrompt':'Create the actual authored frame.'}}
        self.assertEqual(backend.ai_director_refinement_records(record,{4}),[record])
        self.assertEqual(backend.ai_director_refinement_records(record,{1}),[])
        self.assertEqual(backend.ai_director_refinement_records(record,{1,4}),[])
        self.assertEqual(backend.ai_director_refinement_records({'visualEnhancement':record['visualEnhancement']},{4}),[])
        self.assertEqual(backend.ai_director_refinement_records({'page':4,'error':'failed'},{4}),[])
        self.assertEqual(backend.ai_director_refinement_records({'pages':[record]},{4}),[record])

    def test_composition_and_later_photography_batches_keep_the_same_observed_casting(self):
        pages=integration_fixtures.Jp25CreativeIntegrationTests.pages()[:6]
        analysis=self.analysis();contexts=[]
        routes=[{'page':p['page'],**{k:'Source-bound visual route' for k in jp25_creative.SHOT_ROUTE_FIELDS}} for p in pages]
        def invoke(messages):
            context=json.loads(messages[1]['content'].split('\n',1)[1]);contexts.append(context)
            self.assertEqual(context['sharedSubjects']['person']['observedAppearance'],CASTING)
            if context['requestedPageNumbers']:
                self.assertEqual(context['lockedVisualBible']['casting'],CASTING)
            payload=integration_fixtures.Jp25CreativeIntegrationTests.photography_plan()
            payload['visualBible']['casting']=CASTING
            payload['shotRoutes']=routes
            payload['pages']=[r for r in payload['pages'] if r['page'] in context['requestedPageNumbers']]
            return json.dumps(payload),1
        result,_=jp25_photography_batches.plan(pages,analysis,invoke,json.loads,workers=1)
        self.assertEqual(len(contexts),3)
        self.assertEqual(result['visualBible']['casting'],CASTING)

    def test_changed_person_authority_cannot_reuse_an_old_semantic_pass(self):
        a=self.analysis();p=integration_fixtures.Jp25CreativeIntegrationTests.pages()[0]
        prior=jp25_semantic._fingerprint('photography',p,a,{'scene':'Existing frame'})
        a['referenceBreakdown'][0]['personIdentity']='A newly corrected appearance observation.'
        self.assertNotEqual(prior,jp25_semantic._fingerprint('photography',p,a,{'scene':'Existing frame'}))


if __name__=='__main__':unittest.main()
