"""Replay the actual 3/24/29 map rejection without any model/image calls."""
import json
import unittest
from copy import deepcopy
from sku_board import jp25_continuous as author, jp25_suite_direction as direction


def rejected_rows():
    return [
        {'page':3,'visualForm':'painSolution',
         'composition':'Upper panel shows a wardrobe concern; lower panel shows the same person in the confirmed garment.',
         'headlineIdea':'服選びのお悩みに'},
        {'page':24,'visualForm':'painSolution',
         'composition':'Upper frame shows a choice concern; lower frame shows the product-based solution.',
         'headlineIdea':'毎日の装いを心地よく'},
        {'page':29,'visualForm':'details',
         'composition':'Calm three-panel grid highlighting three observed construction details.',
         'headlineIdea':'細部のデザイン'},
    ]


class DirectionRecoveryTests(unittest.TestCase):
    def test_real_aliases_preserve_authored_compositions(self):
        raw = rejected_rows()
        result = direction.normalize(raw,[3,24,29],allow_partial=True)
        self.assertEqual(direction.missing_pages(result,[3,24,29]),[])
        self.assertEqual(result['3']['visualForm'],'comparison')
        self.assertEqual(result['24']['visualForm'],'comparison')
        self.assertEqual(result['29']['visualForm'],'construction')
        self.assertEqual(result['29']['composition'],raw[2]['composition'])
        self.assertEqual(raw,rejected_rows())

    def test_single_scene_pain_does_not_become_a_forced_comparison(self):
        row = {**rejected_rows()[0], 'composition':'One woman hesitates at a wardrobe in soft morning light.'}
        self.assertEqual(direction.normalize([row],[3])['3']['visualForm'],'editorial')

    def test_saved_rejected_rows_recover_without_another_map_request(self):
        saved = {str(n):{'page':n,'visualForm':'editorial','composition':f'Unique authored frame {n}.',
                          'headlineIdea':''} for n in range(1,35) if n not in (3,24,29)}
        draft = {'pageDirections':deepcopy(saved), 'messages':[
            {'role':'assistant','content':json.dumps({'pageDirections':rejected_rows()},ensure_ascii=False)}]}
        invoke = lambda _messages: self.fail('Existing authored map rows must be reused')
        author._ensure_suite_directions(draft,{n:{'page':n} for n in range(1,35)},invoke)
        self.assertEqual(len(draft['pageDirections']),34)
        for n,row in saved.items(): self.assertEqual(draft['pageDirections'][n],row)

    def test_retries_include_allowed_forms_and_specific_rejection(self):
        draft = {'messages':[],'pageDirections':{}}
        calls=[]
        def invoke(messages):
            request=json.loads(messages[-1]['content'].split('\n',1)[1]); calls.append(request)
            return {'pageDirections':[{**rejected_rows()[0], 'visualForm':'unsupported-vfx'}]},1
        author._ensure_suite_directions(draft,{3:{'page':3,'role':'用户痛点图'}},invoke,attempts=2)
        self.assertEqual(calls[0]['validVisualForms'],sorted(direction.FORMS))
        self.assertEqual(calls[1]['formatFeedback'][0]['page'],3)
        self.assertIn('unsupported-vfx',calls[1]['formatFeedback'][0]['error'])
        self.assertEqual(draft['pageDirections'],{})

    def test_invalid_content_is_still_rejected_and_explained(self):
        row={**rejected_rows()[2], 'composition':''}
        self.assertEqual(direction.normalize([row],[29],allow_partial=True),{})
        with self.assertRaises(ValueError):direction.normalize([row],[29])

    def test_partial_map_resume_keeps_records_for_unchanged_mapped_pages(self):
        from sku_board.tests.test_jp25_suite_direction import repeated_pages, routes
        from sku_board.tests.test_jp25_continuous_director import record, brief_payload
        pages = repeated_pages()
        analysis = {'_jp25SuiteDirectionRequired':True}
        def complete(messages):
            q=json.loads(messages[-1]['content'].split('\n',1)[1])
            if q.get('creativeBriefOnly'):return brief_payload(pages),1
            if q.get('suiteDirectionOnly'):return {'pageDirections':routes()},1
            return {'pages':[{**record(n),'sourcePointIndex':1} for n in q['requestedPageNumbers']]},1
        previous,_=author.author(pages,analysis,complete)
        original={k:deepcopy(v) for k,v in previous['records'].items() if k in ('1','2')}
        previous['pageDirections'].pop('3')
        previous['messages']=[m for m in previous['messages'] if m['role']!='assistant' or 'pageDirections' not in m['content']]
        def incomplete(messages):
            q=json.loads(messages[-1]['content'].split('\n',1)[1])
            self.assertEqual(q['requestedPageNumbers'],[3])
            return {'pageDirections':[]},1
        resumed,_=author.author(pages,analysis,incomplete,previous=previous)
        self.assertEqual(resumed['records'],original)
        self.assertTrue(resumed['errors'])


if __name__=='__main__':unittest.main()
