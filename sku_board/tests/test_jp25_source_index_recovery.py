"""Source-less suite pages must not make the author guess their source IDs."""
from copy import deepcopy
import json
import unittest

from sku_board import backend,jp25_continuous,jp25_suite_direction
from sku_board.tests.test_jp25_continuous_director import record, brief_payload
from sku_board.tests.test_jp25_suite_direction import routes


class SourceIndexRecoveryTests(unittest.TestCase):
    def test_single_page_objects_accumulate_without_discarding_other_requested_pages(self):
        pages=[{'page':n,'sourcePointIndex':n,'textPolicy':'minimal'} for n in (1,2,3)]
        requests=[]
        def invoke(messages):
            q=json.loads(messages[-1]['content'].split('\n',1)[1])
            if q.get('creativeBriefOnly'):
                return brief_payload(pages),1
            requests.append(q['requestedPageNumbers'])
            return record(q['requestedPageNumbers'][0]),1
        draft,_=jp25_continuous.author(pages,{},invoke)
        self.assertFalse(draft['errors'])
        self.assertEqual(sorted(draft['records']),['1','2','3'])
        self.assertEqual(requests,[[1,2,3],[2,3],[3]])

    def test_invalid_suite_form_feedback_identifies_the_page_value_and_allowed_forms(self):
        directions=[{'page':n,'visualForm':'editorial','composition':'A clear product photograph.','headlineIdea':''} for n in range(1,26)]
        directions[-1]['visualForm']='closing'
        with self.assertRaisesRegex(ValueError,'第25页.*closing.*editorial'):
            jp25_suite_direction.normalize(directions,set(range(1,26)))

    def test_unlabeled_complete_marketing_blocks_keep_their_source_boundaries(self):
        blocks=[f'{title}\n（ターゲットの悩み：毎日の使いやすさ）\nキャッチコピー\n{copy}\n商品特長\n{detail}\nLPビジュアル提案\n{scene}'
            for title,copy,detail,scene in [('持ちやすい','手にやさしく','幅広の持ち手','持ち手の近接写真'),
                                          ('収納しやすい','掛けて収納','持ち手に吊り下げ穴','フックに掛ける写真')]]
        brief='White kitchen tool.\n\n'+'\n\n'.join(blocks)
        points=backend.extract_ai_image_jp_source_points('',brief)
        self.assertEqual([p['title'] for p in points],['持ちやすい','収納しやすい'])
        self.assertEqual([p['sourceVerbatim'] for p in points],blocks)
        suite=backend.build_ai_image_suite_plan('White kitchen tool.',brief,'1500x2000')
        self.assertEqual({p['sourcePointIndex'] for p in suite if p.get('sourcePointIndex')},{1,2})
        self.assertEqual(backend.extract_ai_image_jp_source_points('',
            'Explain キャッチコピー, 商品特長 and LPビジュアル提案.\n\nNo product claims supplied.'),[])

    def test_author_can_echo_explicit_zero_for_pages_without_a_source(self):
        pages=[{'page':n,'role':'品牌首屏','textPolicy':'minimal'} for n in (1,2,3)]
        inputs=[]
        def invoke(messages):
            context=json.loads(messages[1]['content'].split('\n',1)[1]);inputs.append(context)
            request=json.loads(messages[-1]['content'].split('\n',1)[1])
            if request.get('creativeBriefOnly'):
                return brief_payload(pages),1
            by_page={p['page']:p for p in context['pages']}
            rows=[]
            for n in request['requestedPageNumbers']:
                row=record(n)
                # Real failing responses guessed 1,2,3 because these IDs were absent.
                row['sourcePointIndex']=by_page[n].get('sourcePointIndex',n)
                rows.append(row)
            return {'pageDirections':routes(),'pages':rows},1
        draft,_=jp25_continuous.author(pages,{'_jp25SuiteDirectionRequired':True},invoke)
        self.assertFalse(draft['errors'],str(draft['errors']))
        self.assertEqual(len(draft['records']),3)
        self.assertEqual([p['sourcePointIndex'] for p in inputs[0]['pages']],[0,0,0])
        self.assertNotIn('sourcePointIndex',pages[0],'Do not mutate the stored page')

    def test_explicit_wrong_source_remains_rejected(self):
        page={'page':1,'sourcePointIndex':2,'textPolicy':'minimal'}
        row=record(1)
        with self.assertRaisesRegex(ValueError,'来源'):
            jp25_continuous.validate_record(page,row)

    def test_retry_supplies_the_correct_source_and_keeps_valid_earlier_pages(self):
        pages=[{'page':n,'sourcePointIndex':source,'textPolicy':'minimal'} for n,source in ((1,2),(2,0),(3,4))]
        requests=[]
        def invoke(messages):
            request=json.loads(messages[-1]['content'].split('\n',1)[1])
            if request.get('creativeBriefOnly'):
                return brief_payload(pages),1
            requests.append(request)
            sources={p['page']:p['sourcePointIndex'] for p in request['assignedSourcePointIndexes']}
            rows=[]
            for n in request['requestedPageNumbers']:
                row=record(n);row['sourcePointIndex']=2 if n==2 and len(requests)==1 else sources[n];rows.append(row)
            return {'pages':rows},1
        draft,_=jp25_continuous.author(pages,{},invoke)
        self.assertEqual(sorted(draft['records']),['1','2','3'])
        self.assertEqual(requests[1]['requestedPageNumbers'],[2])
        self.assertEqual(requests[1]['assignedSourcePointIndexes'],[{'page':2,'sourcePointIndex':0}])
        self.assertIn('必须为0',requests[1]['formatFeedback'][0]['error'])

    def test_current_batch_repeats_the_exact_required_headline_next_to_its_page(self):
        from sku_board.tests.test_jp25_continuous_director import pages,LONG_COPY
        requests=[]
        def invoke(messages):
            request=json.loads(messages[-1]['content'].split('\n',1)[1])
            if request.get('creativeBriefOnly'):
                return brief_payload(pages()),1
            requests.append(request)
            row=record(1);row['imagePrompt']='Create a Japanese product photograph.'
            for item in request.get('requiredHeadlines',[]):
                row['imagePrompt']+=' Place the complete headline at upper left: "'+item['text']+'".'
            return {'pages':[row]},1
        draft,_=jp25_continuous.author(pages()[:1],{},invoke)
        self.assertEqual(len(requests),1)
        self.assertEqual(requests[0]['requiredHeadlines'][0]['text'],LONG_COPY)
        self.assertIn('1',draft['records'])


if __name__=='__main__':unittest.main()
