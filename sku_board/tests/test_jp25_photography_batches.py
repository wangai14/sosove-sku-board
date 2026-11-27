from copy import deepcopy
import json
import unittest

from sku_board import jp25_photography_batches
from sku_board.tests import test_jp25_creative_integration as fixtures


class PhotographyBatchTests(unittest.TestCase):
    def test_later_batches_receive_the_same_whole_suite_composition_routes_and_resume_them(self):
        pages = fixtures.Jp25CreativeIntegrationTests.pages()[:10]
        analysis = fixtures.Jp25CreativeIntegrationTests.analysis(with_plan=False)
        routes = [{"page": n, "setting": f"SETTING_{n}", "action": f"ACTION_{n}",
                   "framing": f"FRAME_{n}", "layout": f"LAYOUT_{n}", "evidence": f"FORM_{n}"}
                  for n in range(1, 11)]
        checkpoints = []
        contexts = []
        def invoke(messages):
            context = json.loads(messages[1]['content'].split('\n', 1)[1])
            contexts.append(context)
            if context['requestedPageNumbers']:
                self.assertEqual(context.get('lockedShotRoutes'), routes)
            plan = fixtures.Jp25CreativeIntegrationTests.photography_plan()
            plan['pages'] = [p for p in plan['pages'] if p['page'] in context['requestedPageNumbers']]
            plan['shotRoutes'] = routes
            return json.dumps(plan), 1
        result, _ = jp25_photography_batches.plan(pages, analysis, invoke, json.loads,
            checkpoint=checkpoints.append, workers=1)
        self.assertEqual(contexts[0].get('requestedShotRoutePageNumbers'),list(range(1,11)))
        self.assertEqual(result.get('shotRoutes'), routes)
        self.assertEqual(checkpoints[0]['plan'].get('shotRoutes'),routes)
        resumed=[]
        jp25_photography_batches.plan(pages, analysis,
            lambda messages: resumed.append(messages),json.loads,draft=checkpoints[-1])
        self.assertEqual(resumed,[])

    def test_common_fields_round_trip_without_shortening_sources_or_losing_page_overrides(self):
        identity = 'V领连体裤 白色/黑色/军绿色/深棕色/浅蓝色 ' * 20
        original = [{'page': 1, 'identity': identity, 'source': '保留10cm'},
                    {'page': 2, 'identity': identity, 'source': '保留3:7'}]
        context = {'pages': deepcopy(original)}
        jp25_photography_batches._compact_common_fields(context)
        expanded = [{**context.get('sharedPageFields', {}), **page} for page in context['pages']]
        self.assertEqual(expanded, original)
        self.assertEqual(context['sharedPageFields']['identity'], identity)
        self.assertNotIn('source', context['sharedPageFields'])

    def test_missing_full_suite_routes_stops_before_later_batches_and_does_not_checkpoint_fake_directions(self):
        pages=fixtures.Jp25CreativeIntegrationTests.pages()[:10]
        analysis=fixtures.Jp25CreativeIntegrationTests.analysis(with_plan=False)
        calls,checkpoints=[],[]
        def invoke(messages):
            calls.append(messages)
            plan=fixtures.Jp25CreativeIntegrationTests.photography_plan()
            plan['pages']=plan['pages'][:5]
            plan.pop('shotRoutes')
            return json.dumps(plan),1
        with self.assertRaisesRegex(ValueError,'镜头安排'):
            jp25_photography_batches.plan(pages,analysis,invoke,json.loads,checkpoint=checkpoints.append)
        self.assertEqual(len(calls),1)
        self.assertEqual(checkpoints,[])

    def test_three_page_preview_keeps_all_suite_routes_and_resumes_after_first_detail_timeout(self):
        full=fixtures.Jp25CreativeIntegrationTests.pages()
        pages=[p for p in full if p['page'] in (1,4,8)]
        analysis=fixtures.Jp25CreativeIntegrationTests.analysis(with_plan=False)
        checkpoints,calls=[],[]
        fail_details=True
        def invoke(messages):
            context=json.loads(messages[1]['content'].split('\n',1)[1])
            numbers=context['requestedPageNumbers']
            calls.append(numbers)
            plan=fixtures.Jp25CreativeIntegrationTests.photography_plan()
            if not numbers:
                self.assertEqual(context['requestedShotRoutePageNumbers'],list(range(1,26)))
            else:
                self.assertEqual(len(context['lockedShotRoutes']),25)
                if fail_details:
                    raise ValueError('detail timeout')
            plan['pages']=[p for p in plan['pages'] if p['page'] in numbers]
            return json.dumps(plan),1
        with self.assertRaisesRegex(ValueError,'detail timeout'):
            jp25_photography_batches.plan(pages,analysis,invoke,json.loads,suite_pages=full,checkpoint=checkpoints.append)
        self.assertEqual(checkpoints[-1]['plan']['pages'],[])
        self.assertEqual(len(checkpoints[-1]['plan']['shotRoutes']),25)
        calls.clear()
        fail_details=False
        result,_=jp25_photography_batches.plan(pages,analysis,invoke,json.loads,suite_pages=full,draft=checkpoints[-1])
        self.assertEqual(calls,[[1,4,8]])
        self.assertEqual(len(result['pages']),3)
        self.assertEqual(len(result['shotRoutes']),25)

    def test_failed_second_batch_resumes_only_missing_pages_with_same_bible(self):
        pages = fixtures.Jp25CreativeIntegrationTests.pages()[:10]
        analysis = fixtures.Jp25CreativeIntegrationTests.analysis(with_plan=False)
        checkpoints = []
        requested = []
        fail_second = True

        def invoke(messages):
            context = json.loads(messages[1]['content'].split('\n', 1)[1])
            numbers = context['requestedPageNumbers']
            requested.append(numbers)
            if 6 in numbers and fail_second:
                raise ValueError('AI 导演响应超时')
            plan = fixtures.Jp25CreativeIntegrationTests.photography_plan()
            plan['shotRoutes'] = [r for r in plan['shotRoutes'] if r['page'] <= len(pages)]
            plan['pages'] = [p for p in plan['pages'] if p['page'] in numbers]
            if 6 in numbers:
                self.assertEqual(context['lockedVisualBible']['mood'], plan['visualBible']['mood'])
                plan['visualBible']['mood'] = 'Unwanted replacement from a later batch'
            return json.dumps(plan), 1

        with self.assertRaisesRegex(ValueError, '响应超时'):
            jp25_photography_batches.plan(pages, analysis, invoke, json.loads, checkpoint=checkpoints.append, workers=1)
        self.assertEqual([p['page'] for p in checkpoints[-1]['plan']['pages']], list(range(1, 6)))
        fail_second = False
        requested.clear()
        result, _ = jp25_photography_batches.plan(
            pages, analysis, invoke, json.loads, draft=checkpoints[-1], checkpoint=checkpoints.append, workers=1)
        self.assertEqual(requested, [list(range(6, 11))])
        self.assertEqual([p['page'] for p in result['pages']], list(range(1, 11)))
        self.assertEqual(result['visualBible']['mood'], 'BIBLE_MOOD_MARKER: quiet confident Japanese editorial')

    def test_changed_content_invalidates_partial_photography(self):
        pages = fixtures.Jp25CreativeIntegrationTests.pages()[:5]
        analysis = fixtures.Jp25CreativeIntegrationTests.analysis(with_plan=False)
        checkpoints, requested = [], []

        def invoke(messages):
            context = json.loads(messages[1]['content'].split('\n', 1)[1])
            requested.extend(context['requestedPageNumbers'])
            plan = fixtures.Jp25CreativeIntegrationTests.photography_plan()
            plan['shotRoutes'] = [r for r in plan['shotRoutes'] if r['page'] <= len(pages)]
            plan['pages'] = plan['pages'][:5]
            return json.dumps(plan), 1

        jp25_photography_batches.plan(pages, analysis, invoke, json.loads, checkpoint=checkpoints.append)
        requested.clear()
        analysis['productSummary'] = 'Changed product: exact new identity'
        jp25_photography_batches.plan(pages, analysis, invoke, json.loads, draft=checkpoints[-1])
        self.assertEqual(requested, list(range(1, 6)))


if __name__ == '__main__':
    unittest.main()
