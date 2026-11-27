from copy import deepcopy
import json
import unittest
from unittest.mock import patch
from sku_board import backend, jp25_continuous
from sku_board.tests.test_jp25_continuous_director import pages, record, LONG_COPY, brief_payload


def repeated_pages():
    result = [deepcopy(pages()[0]) for _ in range(3)]
    for n,p in enumerate(result,1): p['page'] = n
    result[1]['role']='卖点原理'; result[2]['role']='卖点对比'
    return result


def routes():
    return [{'page':n,'visualForm':form,'composition':composition,'headlineIdea':headline}
        for n,form,composition,headline in [(1,'editorial','Full-length walking portrait.',LONG_COPY),
            (2,'construction','Product-only close view of the elastic and joined fabric.','広いゴムでやさしくフィット'),
            (3,'comparison','Two matched waist-level photographs in relaxed and seated states.','座るときも、心地よく')]]


class SuiteDirectionTests(unittest.TestCase):
    def test_same_author_declares_whole_suite_before_following_batches_and_frees_extension_copy(self):
        calls=[];page_requests=[]
        def invoke(config,messages):
            calls.append(deepcopy(messages))
            q=json.loads(messages[-1]['content'].split('\n',1)[1])
            if q.get('creativeBriefOnly'):
                return json.dumps(brief_payload(repeated_pages()),ensure_ascii=False),1
            if q.get('contractRepair'):
                # After authoring, the suite contract is re-audited and only the
                # named pages are rewritten. The fixture cannot satisfy the
                # source-driven gates, so one round is expected.
                payload={'pages':[]}
                for n in q['requestedPageNumbers']:
                    r=record(n); r['sourcePointIndex']=1
                    headline=routes()[n-1]['headlineIdea']
                    r['approvedCopy']['headline']=headline
                    r['imagePrompt']=r['imagePrompt'].replace(LONG_COPY,headline)
                    payload['pages'].append(r)
                return json.dumps(payload,ensure_ascii=False),1
            self.assertIn('needsSuiteDirections',q)
            if q.get('suiteDirectionOnly'):
                # The map arrives in its own small turn, so a full first batch of
                # prompts can never truncate it away.
                self.assertTrue(q['needsSuiteDirections'])
                self.assertEqual(sorted(q['requestedPageNumbers']),[1,2,3])
                return json.dumps({'pageDirections':routes()},ensure_ascii=False),1
            page_requests.append(q)
            self.assertFalse(q['needsSuiteDirections'])
            self.assertEqual(q['assignedPageDirections'][0]['visualForm'],routes()[len(page_requests)-1]['visualForm'])
            self.assertTrue(any(m['role']=='assistant' and 'Product-only close view' in m['content'] for m in messages))
            payload={}
            payload['pages']=[]
            for n in q['requestedPageNumbers']:
                r=record(n); r['sourcePointIndex']=1
                headline=routes()[n-1]['headlineIdea']
                r['approvedCopy']['headline']=headline
                r['imagePrompt']=r['imagePrompt'].replace(LONG_COPY,headline)
                payload['pages'].append(r)
            return json.dumps(payload,ensure_ascii=False),1
        original=repeated_pages()
        with patch.object(backend,'invoke_ai_director_chat',side_effect=invoke):
            analysis,_=backend.refine_ai_director_page_visuals({'model':'fixture','_jp25ContinuousAuthor':True,
                '_jp25SuiteDirection':True,'_jp25AuthorBatchSize':1},original,{},backend.AI_IMAGE_LANDING_SUITE_KEY,'JP',{})
        applied=backend.apply_ai_director_visual_enhancements(original,analysis)
        self.assertEqual(len(calls),6)
        self.assertTrue(backend.ai_image_jp_company_prompt_status(applied,3)['ready'])
        self.assertEqual(applied[0]['headline'],LONG_COPY)
        self.assertNotEqual(applied[1]['headline'],LONG_COPY)
        self.assertEqual(applied[1]['jp25PageDirection']['visualForm'],'construction')
        restored=backend.normalize_ai_image_suite_plan(applied,3)
        self.assertTrue(backend.ai_image_jp_company_prompt_status(restored,3)['ready'])
        self.assertEqual(restored[1]['jp25PageDirection'],applied[1]['jp25PageDirection'])
        self.assertEqual(original,repeated_pages())

    def test_a_truncated_map_is_completed_by_a_map_only_turn(self):
        calls=[]
        def invoke(messages):
            q=json.loads(messages[-1]['content'].split('\n',1)[1]);calls.append(q)
            if q.get('creativeBriefOnly'):
                return brief_payload(repeated_pages()),1
            if q.get('suiteDirectionOnly'):
                self.assertIn('No imagePrompt',q['instruction'])
                pending=q['requestedPageNumbers']
                # First reply is cut short and only covers page 1, like a
                # truncated response. The host must top up instead of failing.
                return {'pageDirections':routes()[:1] if len(pending)==3
                    else [r for r in routes() if r['page'] in pending]},1
            return {'pages':[{**record(n),'sourcePointIndex':1} for n in q['requestedPageNumbers']]},1
        draft,_=jp25_continuous.author(repeated_pages(),{'_jp25SuiteDirectionRequired':True},invoke)
        self.assertEqual(len(draft['pageDirections']),3)
        self.assertEqual(len(draft['records']),3)
        self.assertFalse(draft['errors'])
        self.assertEqual([c['requestedPageNumbers'] for c in calls if c.get('suiteDirectionOnly')],[[1,2,3],[2,3]])

    def test_an_unfinishable_map_stops_before_spending_page_authoring(self):
        page_requests=[]
        def invoke(messages):
            q=json.loads(messages[-1]['content'].split('\n',1)[1])
            if q.get('creativeBriefOnly'):
                return brief_payload(repeated_pages()),1
            if q.get('suiteDirectionOnly'):
                return {'pageDirections':routes()[:1]},1
            page_requests.append(q)
            return {'pages':[]},1
        draft,_=jp25_continuous.author(repeated_pages(),{'_jp25SuiteDirectionRequired':True},invoke)
        self.assertEqual(page_requests,[])
        self.assertTrue(draft['errors'])
        self.assertIn('整套画面安排仍缺',draft['errors'][0]['details'][0]['error'])

    def test_new_derived_copy_is_allowed_but_saved_literal_headline_is_exact(self):
        p={**pages()[0],'jp25CopyAuthority':'director-derived'}
        r=record(1); r['approvedCopy']['headline']='広いゴムでやさしくフィット'
        r['imagePrompt']=r['imagePrompt'].replace(LONG_COPY,r['approvedCopy']['headline'])
        jp25_continuous.validate(p,r)
        p['userAdjustments']={'headline':'この文をそのまま'}
        with self.assertRaises(ValueError): jp25_continuous.validate(p,r)
        p.pop('userAdjustments');p.pop('jp25CopyAuthority')
        with self.assertRaises(ValueError): jp25_continuous.validate(p,r)

    def test_incomplete_direction_map_never_reports_a_ready_suite(self):
        def invoke(config,messages):
            rows=[{**record(n),'sourcePointIndex':1} for n in (1,2,3)]
            return json.dumps({'pageDirections':routes()[:1],'pages':rows},ensure_ascii=False),1
        with patch.object(backend,'invoke_ai_director_chat',side_effect=invoke):
            analysis,_=backend.refine_ai_director_page_visuals({'model':'fixture','_jp25ContinuousAuthor':True,
                '_jp25SuiteDirection':True},repeated_pages(),{},backend.AI_IMAGE_LANDING_SUITE_KEY,'JP',{})
        self.assertFalse(analysis['_creativePassStats']['complete'])

    def test_missing_saved_map_cannot_reuse_ready_records_or_render_them(self):
        analysis={'_jp25SuiteDirectionRequired':True}
        def invoke(messages):
            q=json.loads(messages[-1]['content'].split('\n',1)[1])
            if q.get('creativeBriefOnly'):
                return brief_payload(repeated_pages()),1
            return {'pageDirections':routes(),'pages':[{**record(n),'sourcePointIndex':1}
                for n in q['requestedPageNumbers']]},1
        draft,_=jp25_continuous.author(repeated_pages(),analysis,invoke)
        damaged=deepcopy(draft);damaged.pop('pageDirections')
        applied=jp25_continuous.apply(repeated_pages(),{**analysis,'_jp25ContinuousDraft':damaged})
        self.assertTrue(all(p['jp25AuthoringStatus']=='pending' for p in applied))
        seen=[]
        def resume(messages):
            seen.append(messages)
            return invoke(messages)
        repaired,_=jp25_continuous.author(repeated_pages(),analysis,resume,previous=damaged)
        self.assertTrue(seen)
        self.assertEqual(len(repaired['pageDirections']),3)
        seen.clear()
        restored,_=jp25_continuous.author(repeated_pages(),analysis,resume,previous=repaired)
        self.assertFalse(seen,'A valid persisted map and prompts resume without another call')

    def test_changed_model_or_reference_replaces_the_saved_suite_map(self):
        requests=[]
        def invoke(messages):
            q=json.loads(messages[-1]['content'].split('\n',1)[1]);requests.append(q)
            if q.get('creativeBriefOnly'):
                return brief_payload(repeated_pages()),1
            return {'pageDirections':routes(),'pages':[{**record(n),'sourcePointIndex':1}
                for n in q['requestedPageNumbers']]},1
        analysis={'_jp25SuiteDirectionRequired':True,'_jp25AuthorModelKey':'model-a',
            '_jp25AuthorReferenceKey':'original-image-and-roles'}
        draft,_=jp25_continuous.author(repeated_pages(),analysis,invoke)
        for field,value in [('_jp25AuthorModelKey','model-b'),('_jp25AuthorReferenceKey','new-image-or-role')]:
            requests.clear()
            rebuilt,_=jp25_continuous.author(repeated_pages(),{**analysis,field:value},invoke,previous=draft)
            self.assertTrue(any(r.get('needsSuiteDirections') for r in requests))
            self.assertNotEqual(rebuilt['key'],draft['key'])

    def test_source_rebinding_keeps_the_actual_authored_headline(self):
        from sku_board.tests.test_jp25_prompt_contract_regressions import Jp25PromptContractRegressionTests as F
        suite=backend.build_ai_image_suite_plan(F.PRODUCT_PROMPT,F.five_point_brief(),'1500x2000')
        rows={}
        for p in suite:
            p['textPolicy']='minimal'
            rows[str(p['page'])]={**record(p['page']),'sourcePointIndex':p.get('sourcePointIndex',0)}
        directions={str(p['page']):{'page':p['page'],'visualForm':'editorial',
            'composition':'Source fixture photograph.','headlineIdea':p.get('headline','')} for p in suite}
        applied=jp25_continuous.apply(suite,{'_jp25SuiteDirectionRequired':True,
            '_jp25ContinuousDraft':{'records':rows,'pageDirections':directions}})
        locked=backend.lock_ai_image_jp_source_point_coverage(applied,F.PRODUCT_PROMPT,F.five_point_brief())
        for p in locked:
            self.assertEqual(p['headline'],p['visualEnhancement']['approvedCopy']['headline'])


if __name__=='__main__': unittest.main()
