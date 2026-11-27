import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from sku_board import obsidian_knowledge as kb


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.vault = self.base / 'vault'
        self.root = self.vault / '生图策划知识库'
        self.root.mkdir(parents=True)
        data = self.base / 'data'; data.mkdir()
        (data / 'obsidian_knowledge_settings.json').write_text(json.dumps({
            'enabled': True, 'vaultPath': str(self.vault), 'folder': self.root.name}), 'utf-8')
        self.env = patch.dict(os.environ, {'SKU_BOARD_DATA_DIR': str(data)})
        self.env.start(); self.addCleanup(self.env.stop)
        self.pages = [{'page': 1, 'jp34SlotKind': 'hero'}, {'page': 16, 'jp34SlotKind': 'material'},
                      {'page': 18, 'jp34SlotKind': 'white'}]

    def note(self, name, body='Observed texture with side light.', **fields):
        meta = {'status': 'approved', 'type': 'design_rule', 'market': 'JP', 'category': 'apparel',
                'slots': 'material', 'version': '1', **fields}
        path = self.root / (name + '.md')
        path.write_text('---\n' + '\n'.join(f'{k}: {v}' for k,v in meta.items()) +
                        '\n---\n# ' + name + '\n' + body, 'utf-8')
        return path

    def test_only_approved_supported_scoped_notes_and_relevant_pages(self):
        self.note('fabric')
        self.note('pending', status='pending')
        self.note('wrong-market', market='US')
        self.note('wrong-category', category='cosmetics')
        self.note('product-facts', type='product_record')
        (self.vault / 'private.md').write_text('PRIVATE OUTSIDE FOLDER', 'utf-8')
        result = kb.retrieve(self.pages, {'productSummary': '阔腿裤'})
        self.assertEqual([s['title'] for s in result['sources']], ['fabric'])
        refs = {r['page']: r['sourceIds'] for r in result['pageSources']}
        self.assertEqual(refs[1], [])
        self.assertEqual(refs[18], [])
        self.assertEqual(len(refs[16]), 1)
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.assertNotIn(str(self.vault), json.dumps(kb.public_report(result)))

    def test_category_gate_and_fingerprint_changes_with_content(self):
        self.note('pants', category='trousers')
        self.note('tops', category='tops')
        before = kb.retrieve(self.pages, {'productSummary': '高腰阔腿裤'})
        self.assertEqual([s['title'] for s in before['sources']], ['pants'])
        self.assertEqual(before, kb.retrieve(self.pages, {'productSummary': '高腰阔腿裤'}))
        self.note('pants', body='Revised observed texture.', category='trousers')
        after = kb.retrieve(self.pages, {'productSummary': '高腰阔腿裤'})
        self.assertNotEqual(before['fingerprint'], after['fingerprint'])

    def test_secret_oversize_and_external_symlink_are_excluded(self):
        self.note('secret', body='api_key: sk-' + 'A'*40)
        self.note('large', body='x'*(kb.MAX_NOTE_BYTES + 1))
        outside = self.vault / 'outside.md'
        outside.write_text('SECRET EXTERNAL', 'utf-8')
        try:
            (self.root / 'link.md').symlink_to(outside)
        except OSError:
            pass  # Windows may not permit symlink creation for this test user.
        result = kb.retrieve(self.pages, {})
        self.assertEqual(result['sources'], [])
        self.assertNotIn('SECRET', json.dumps(result))

    def test_bounds_determinism_and_public_report_has_no_excerpts(self):
        for n in range(22):
            self.note(f'Rule{n:02}', body='Texture ' * 300)
        result = kb.retrieve(self.pages, {})
        self.assertLessEqual(len(result['sources']), kb.MAX_SOURCES)
        self.assertLessEqual(len(json.dumps(result, ensure_ascii=False)), 18000)
        self.assertEqual(result, kb.retrieve(self.pages, {}))
        report = kb.public_report(result)
        self.assertNotIn('excerpt', json.dumps(report))
        self.assertEqual(report['fingerprint'], result['fingerprint'])
        self.assertTrue(all(len(row['sourceIds']) <= 3 for row in report['pageSources']))

    def test_missing_library_is_nonblocking_and_disabled_is_explicit(self):
        with patch.dict(os.environ, {'SKU_BOARD_DATA_DIR': str(self.base / 'missing')}):
            result = kb.retrieve(self.pages, {})
            self.assertEqual(result['status'], 'disabled')
            self.assertEqual(result['sources'], [])
        self.root.rename(self.root.with_name('disconnected'))
        self.assertEqual(kb.retrieve(self.pages, {})['status'], 'unavailable')

    def test_archive_allowlists_pending_exclusive_and_no_secret_transmission(self):
        payload = {'suiteKey': 'jp-landing-page-25', 'title': '../../Case <script>',
            'evaluation': '待检查面料纹理', 'apiKey': 'DONT_COPY', 'messages': ['DONT_COPY'],
            'analysis': {'visualAnalysis': 'Confirmed garment outline', 'unknown': 'DONT_COPY'},
            'pages': [{'page': 16, 'title': '面料', 'scene': 'Side light macro',
                       'prompt': 'Create a fabric macro.', 'remoteUrl': 'DONT_COPY'}]}
        first = kb.archive(payload)
        second = kb.archive(payload)
        self.assertNotEqual(first['path'], second['path'])
        saved = (self.root / first['path']).read_text('utf-8')
        self.assertIn('status: pending', saved)
        self.assertIn('Create a fabric macro.', saved)
        self.assertNotIn('DONT_COPY', saved)
        self.assertNotIn('excerpt', saved)
        self.assertEqual(kb.retrieve(self.pages, {})['sources'], [])
        payload['pages'][0]['prompt'] = 'Bearer ' + 'S'*40
        with self.assertRaises(ValueError): kb.archive(payload)
        payload['suiteKey'] = 'other'
        with self.assertRaises(ValueError): kb.archive(payload)

    def test_real_author_pins_sources_without_extra_calls_and_roundtrips_report(self):
        from sku_board import jp25_continuous as director, backend
        from sku_board.tests import test_jp25_continuous_director as fixture
        pages = fixture.pages()
        for p in pages:
            p['jp34LayoutVersion'] = 'apparel-34-slots-v1'
            p['jp34SlotKind'] = 'material' if p['page'] == 1 else 'hero'
        self.note('material', body='Distinct side-light texture proof.')
        calls=[]
        def invoke(messages):
            calls.append(messages)
            q=json.loads(messages[-1]['content'].split('\n',1)[1])
            if q.get('creativeBriefOnly'): return fixture.brief_payload(),1
            self.assertEqual(q['knowledgePageSources'][0]['page'],1)
            self.assertEqual(len(q['knowledgePageSources'][0]['sourceIds']),1)
            self.assertEqual(q['knowledgePageSources'][1]['sourceIds'],[])
            return {'pages':[fixture.record(n) for n in q['requestedPageNumbers']]},1
        draft,_=director.author(pages,{},invoke)
        self.assertEqual(len(calls),2)
        original=json.loads(json.dumps(draft,ensure_ascii=False))
        self.note('material',body='EDIT MUST NOT RESET RESUMED PLAN')
        resumed,_=director.author(pages,{},lambda _: self.fail('Complete resume called AI'),previous=draft)
        self.assertEqual(resumed['key'],original['key'])
        self.assertEqual(resumed['knowledgeContext'],original['knowledgeContext'])
        fresh,_=director.author(pages,{},invoke)
        self.assertNotEqual(fresh['key'],original['key'])
        applied=director.apply(pages,{'_jp25ContinuousDraft':draft})
        report=applied[0]['jp25KnowledgeReport']
        self.assertNotIn('excerpt',json.dumps(report))
        normalized=backend.normalize_ai_image_suite_plan(applied,2)
        self.assertEqual(normalized[0]['jp25KnowledgeReport'],report)
        from sku_board.tests import test_jp34_slots as apparel
        published=apparel.Apparel34Tests().authored()
        published[0]['jp25KnowledgeReport']=report
        with patch.object(backend,'shared_ai_director_enabled',return_value=True),patch.object(
                backend,'refine_ai_image_suite_plan_with_director',return_value=(published,{'status':'ok'})) as refine:
            result=backend.plan_ai_image_suite({'suiteKey':'jp-landing-page-25','suiteCount':34,
                'prompt':'女士阔腿裤','suiteBrief':apparel.BRIEF,'useDirector':True,
                'knowledgeRefreshId':'action-1'}, {'role':'admin'})
        self.assertEqual(result['director']['knowledgeReport']['fingerprint'],report['fingerprint'])
        self.assertEqual(refine.call_args.kwargs['knowledge_refresh_id'],'action-1')

    def test_legacy_resume_is_preserved_and_backend_archive_is_role_checked(self):
        from sku_board import jp25_continuous as director, backend
        from sku_board.tests import test_jp25_continuous_director as fixture
        def invoke(messages):
            q=json.loads(messages[-1]['content'].split('\n',1)[1])
            return (fixture.brief_payload() if q.get('creativeBriefOnly') else
                    {'pages':[fixture.record(n) for n in q['requestedPageNumbers']]}),1
        pages=fixture.pages()
        draft,_=director.author(pages,{},invoke)
        self.assertNotIn('knowledgeContext',draft)
        with patch.object(kb,'retrieve',side_effect=AssertionError('Legacy resume must not read new notes')):
            resumed,_=director.author(pages,{},lambda _: self.fail('No new calls'),previous=draft)
        self.assertEqual(draft['key'],resumed['key'])
        with patch.object(kb,'archive') as archive:
            with self.assertRaises(PermissionError): backend.archive_ai_image_knowledge({}, {'role':'viewer'})
            archive.assert_not_called()
            archive.return_value={'path':'06-项目复盘/test.md','status':'pending'}
            self.assertTrue(backend.archive_ai_image_knowledge({}, {'role':'admin'})['ok'])

    def test_explicit_refresh_reuses_product_analysis_and_retry_is_idempotent(self):
        from copy import deepcopy
        from contextlib import ExitStack
        from sku_board import backend, jp25_continuous as director
        from sku_board.tests import test_jp34_slots as apparel
        pages=apparel.Apparel34Tests().plan()
        cached={'productSummary':'SAVED_PRODUCT_ANALYSIS', '_creativePassStats':{'companyPromptComplete':True},
            '_jp25ContinuousDraft':{'version':director.VERSION,'messages':[{'role':'user',
                'content':'[COMPLETE SUITE INPUT]\n'+json.dumps(director._context(pages,{}))}]}}
        saved=[]
        def creative(settings, rows, analysis, *args, **kwargs):
            self.assertEqual(analysis['productSummary'],'SAVED_PRODUCT_ANALYSIS')
            self.assertNotIn('_jp25ContinuousDraft',analysis)
            self.assertEqual(settings['_jp25KnowledgeRefreshId'],'action-1')
            result=deepcopy(analysis)
            result['_jp25ContinuousDraft']=deepcopy(cached['_jp25ContinuousDraft'])
            result['_creativePassStats']={'companyPromptComplete':True,'companyPromptPages':34}
            return result,1
        with ExitStack() as stack:
            stack.enter_context(patch.object(backend,'load_ai_director_settings',return_value={
                'enabled':True,'apiKey':'fixture','model':'fixture','baseUrl':'https://example.invalid/v1','visionEnabled':False}))
            get=stack.enter_context(patch.object(backend,'get_ai_director_cached_analysis',return_value=cached))
            stack.enter_context(patch.object(backend,'put_ai_director_cached_analysis',side_effect=lambda k,a:saved.append(deepcopy(a))))
            calls=stack.enter_context(patch.object(backend,'refine_ai_director_page_visuals',side_effect=creative))
            stack.enter_context(patch.object(backend,'invoke_ai_director_chat',side_effect=AssertionError('No product reanalysis/network')))
            _,metadata=backend.refine_ai_image_suite_plan_with_director(pages,'阔腿裤',apparel.BRIEF,
                'jp-landing-page-25','JP',company_effect_mode=True,knowledge_refresh_id='action-1')
            self.assertTrue(metadata['partialCacheResumed'])
            self.assertEqual(calls.call_count,1)
            self.assertEqual(saved[-1]['_jp25KnowledgeRefreshId'],'action-1')
            get.return_value=saved[-1]
            backend.refine_ai_image_suite_plan_with_director(pages,'阔腿裤',apparel.BRIEF,
                'jp-landing-page-25','JP',company_effect_mode=True,knowledge_refresh_id='action-1')
            self.assertEqual(calls.call_count,1,'Retry of a completed refresh must not reset it again')

    def test_malformed_report_is_bounded_and_never_raises(self):
        for value in (None,[],{'version':kb.VERSION,'sources':{},'pageSources':'bad'},
                      {'version':kb.VERSION,'sources':[None,{'path':'../../outside.md'}],
                       'pageSources':[{'page':1,'sourceIds':{}}]}):
            report=kb.public_report(value)
            self.assertFalse(report.get('sources'))


if __name__ == '__main__': unittest.main()
