from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from sku_board import backend, jp25_render, jp25_continuous, jp25_workbench

LONG_COPY = '10cm幅の極上ウエストストレッチ。しっかりクビレるのに、締め付け感ゼロ！'


def pages():
    return [{'page': n, 'role': '商品特写', 'focus': 'Source-specific waistband proof', 'composition': 'Detail', 'sourcePointIndex': n,
             'sourcePointVerbatim': 'キャッチコピー（微調整版） ' + LONG_COPY + '\n商品特長 幅広10cmのゴム。',
             'jp25ReferenceMode': 'textDesign', 'textPolicy': 'minimal'} for n in (1, 2)]


def record(n, *, human=True):
    return {'page': n, 'sourcePointIndex': n, 'hasHuman': human,
            'scene': 'Hands pull the broad waistband in side window light.',
            'approvedCopy': {'headline': LONG_COPY, 'labels': []},
            'imagePrompt': 'Create a Japanese e-commerce image. Hands pull the white waistband in soft daylight. '
                'Text overlay in Japanese: "' + LONG_COPY + '" as the complete headline.'}


def brief_payload(page_list=None):
    """The planning artifact (steps 1-3) that precedes every page prompt."""
    numbers = [p['page'] for p in (page_list or pages())]
    return {'visualAnalysis': '白い琺瑯のケトル。マットな質感とアーチ型の取っ手が朝の台所に馴染む。',
            'visualDetails': ['白い琺瑯のマットな質感', 'アーチ型の取っ手の太さ', '細い注ぎ口',
                              '底面の滑り止めリング', '寸胴なシルエット'],
            'sellingPoints': [{'source': '握りやすい持ち手', 'scene': '朝6時、台所で片手で湯を注ぐ',
                               'metaphor': '湯気が注ぎ口から細く立ち上る', 'pages': numbers, 'role': 'Prove'}],
            'narrative': '静かな朝の光から始まり、注ぐ動作で確信を作り、最後に選択を締める。',
            'palette': {'primary': '#F5F1E8', 'secondary': '#8C8577', 'accent': '#B4672F'},
            'typeRules': '明朝体の見出し、補助は太めのゴシック'}


class ContinuousDirectorTests(unittest.TestCase):
    def test_real_entry_uses_one_author_history_without_old_reviewer_calls(self):
        original = pages(); calls = []
        def invoke(settings, messages):
            calls.append(deepcopy(messages))
            query = json.loads(messages[-1]['content'].split('\n', 1)[1])
            if query.get('creativeBriefOnly'):
                return json.dumps(brief_payload(), ensure_ascii=False), 1
            requested = query['requestedPageNumbers']
            if len(calls) == 3:
                self.assertTrue(any(m['role'] == 'assistant' and LONG_COPY in m['content'] for m in messages))
                self.assertIn('ORIGINAL_PRODUCT', json.dumps(messages))
            return json.dumps({'direction': {'productDesign': 'One connected bodice with a broad smooth elastic waist.',
                'personAppearance': '', 'palette': '#e5e8ef'}, 'pages': [record(n) for n in requested]}, ensure_ascii=False), 1
        with patch.object(backend, 'invoke_ai_director_chat', side_effect=invoke), \
             patch.object(backend.jp25_product, 'extract', side_effect=AssertionError('Old product pass')), \
             patch.object(backend.jp25_render, 'review_copy', side_effect=AssertionError('Old copy pass')), \
             patch.object(backend.jp25_semantic, 'check_batches', side_effect=AssertionError('Old semantic pass')):
            analysis, _ = backend.refine_ai_director_page_visuals(
                {'model': 'fixture', '_jp25ContinuousAuthor': True, '_jp25AuthorBatchSize': 1,
                 '_jp25QualityGate': True}, original, {'photographyGlobalRequirements': 'ORIGINAL_PRODUCT'},
                backend.AI_IMAGE_LANDING_SUITE_KEY, 'JP', {})
        self.assertEqual(len(calls), 4)
        result = backend.apply_ai_director_visual_enhancements(original, analysis)
        self.assertTrue(backend.ai_image_jp_company_prompt_status(result, 2)['ready'])
        self.assertNotIn('jp25SemanticStatus', result[0])
        self.assertNotIn('companyPromptLayers', result[0]['visualEnhancement'])
        self.assertIn(LONG_COPY, result[0]['modelPrompt'])
        self.assertEqual(original, pages())
        restored = backend.normalize_ai_image_suite_plan(result, 2)
        self.assertTrue(backend.ai_image_jp_company_prompt_status(restored, 2)['ready'])

    def test_resume_only_missing_pages_and_changed_input_discards_author_history(self):
        from sku_board import jp25_continuous
        calls = []
        def first(messages):
            q = json.loads(messages[-1]['content'].split('\n', 1)[1]); calls.append(q)
            if q.get('creativeBriefOnly'):
                return brief_payload(pages()), 1
            if q['requestedPageNumbers'] == [2]:
                raise ValueError('Temporarily unavailable')
            return {'direction': {'productDesign': 'White kettle with a closed arched handle.'},
                    'pages': [record(n) for n in q['requestedPageNumbers']]}, 1
        draft, _ = jp25_continuous.author(pages(), {'photographyGlobalRequirements': 'KETTLE'}, first, batch_size=1)
        self.assertEqual(sorted(draft['records']), ['1'])
        resumed = []
        def second(messages):
            q = json.loads(messages[-1]['content'].split('\n', 1)[1])
            if q.get('creativeBriefOnly'):
                return brief_payload(pages()), 1
            resumed.append(q)
            return {'pages': [record(n) for n in q['requestedPageNumbers']]}, 1
        complete, _ = jp25_continuous.author(pages(), {'photographyGlobalRequirements': 'KETTLE'}, second,
            previous=draft, batch_size=1)
        self.assertEqual(resumed[0]['requestedPageNumbers'], [2])
        resumed.clear()
        jp25_continuous.author(pages(), {'photographyGlobalRequirements': 'NEW BAG'}, second,
            previous=complete, batch_size=1)
        self.assertEqual(resumed[0]['requestedPageNumbers'], [1])

    def test_assigned_pain_page_job_survives_source_lifestyle_suggestion(self):
        from sku_board import jp25_continuous
        p = pages()[0]; p['role'] = '痛点5'; p['pageArchetype'] = '单点用户痛点'
        p['sourcePointVerbatim'] += '\nLPビジュアル提案 オフィスと休日の着回し。'
        observed = []
        def invoke(messages):
            observed.extend(messages)
            return {'pages': [record(1)]}, 1
        jp25_continuous.author([p], {}, invoke)
        data = json.loads(observed[1]['content'].split('\n', 1)[1])
        self.assertEqual(data['pages'][0]['assignedPagePurpose']['pageType'], 'painSolution')

    def test_text_design_does_not_send_unrelated_layout_products_to_renderer(self):
        from sku_board import jp25_continuous
        page = {**pages()[0], 'jp25AuthoringVersion':jp25_continuous.VERSION, 'hasHuman':True}
        refs = [('layout.jpg',b'layout','image/jpeg'),('person.jpg',b'person','image/jpeg')]
        roles = [{'index':1,'role':'layout'},{'index':2,'role':'person'}]
        self.assertEqual(backend.ai_image_jp25_page_reference_indexes(page,refs,roles),[2])
        page['hasHuman'] = False
        self.assertEqual(backend.ai_image_jp25_page_reference_indexes(page,refs,roles),[])

    def test_missing_copy_is_repaired_by_original_author_and_bad_pages_stay_pending(self):
        from sku_board import jp25_continuous
        calls = []
        def invoke(messages):
            q = json.loads(messages[-1]['content'].split('\n', 1)[1])
            if q.get('creativeBriefOnly'):
                return brief_payload(pages()[:1]), 1
            calls.append(deepcopy(messages))
            r = record(1); r['imagePrompt'] = 'Create a photograph with no supplied headline.'
            return {'pages': [r]}, 1
        draft, _ = jp25_continuous.author(pages()[:1], {}, invoke, batch_size=1)
        self.assertEqual(len(calls), 2)
        self.assertEqual(draft['records'], {})
        self.assertTrue(draft['errors'])
        self.assertTrue(any(m['role'] == 'assistant' for m in calls[1]))

    def test_compiler_explicit_human_and_japanese_constraints_no_forced_person_in_product_only(self):
        from sku_board import jp25_continuous
        p = {**pages()[0], 'jp25AuthoringVersion': jp25_continuous.VERSION,
             'jp25AuthoringStatus': 'ready', 'hasHuman': True,
             'renderProductConstruction': 'A broad smooth waistband.', 'visualEnhancement': record(1)}
        prompt = backend.ai_image_jp_company_remote_authored_execution_prompt(p, 'Product', 25)
        self.assertIn('natural skin texture', prompt)
        self.assertIn('Japanese only', prompt)
        self.assertIn(LONG_COPY, prompt)
        self.assertNotIn('taskAnchor', prompt)
        p['hasHuman'] = False
        self.assertNotIn('natural skin texture', backend.ai_image_jp_company_remote_authored_execution_prompt(p, 'Product', 25))
        p['visualEnhancement']['imagePrompt'] = 'Create a photograph.'
        self.assertFalse(backend.ai_image_jp_company_prompt_status([p], 1)['ready'])

    def test_applied_user_scene_is_idempotent_and_changed_scene_blocks_old_prompt(self):
        from sku_board import jp25_continuous, jp25_workbench
        config = {'referenceMode': 'textDesign', 'pages': {'1': {'scene': 'Open door, moving outdoors.'}}}
        initial = jp25_workbench.effective_page(pages()[0], config)
        result = jp25_continuous.apply([initial], {'_jp25ContinuousDraft': {'records': {'1': record(1)}}})[0]
        restored = jp25_workbench.effective_page(result, config)
        self.assertEqual(restored['visualEnhancement']['imagePrompt'], result['visualEnhancement']['imagePrompt'])
        config['pages']['1']['scene'] = 'New scene not authored yet.'
        changed = jp25_workbench.effective_page(result, config)
        self.assertFalse(backend.ai_image_jp_company_prompt_status([changed], 1)['ready'])

    def test_duplicate_source_mismatch_and_invalid_human_cannot_become_ready(self):
        from sku_board import jp25_continuous
        for invalid in ('duplicate', 'source', 'human'):
            def invoke(messages):
                r = record(1)
                if invalid == 'source': r['sourcePointIndex'] = True
                if invalid == 'human': r['hasHuman'] = 'true'
                return {'pages': [r, r] if invalid == 'duplicate' else [r]}, 1
            draft, _ = jp25_continuous.author(pages()[:1], {}, invoke)
            self.assertFalse(draft['records'], invalid)

    def test_long_original_title_and_text_free_round_trip(self):
        from sku_board import jp25_continuous
        p = pages()[0]
        title = LONG_COPY * 3
        p['sourcePointVerbatim'] = 'キャッチコピー（微調整版） ' + title + ' 商品特長 幅広ゴム。'
        r = record(1); r['approvedCopy']['headline'] = title
        r['imagePrompt'] = 'Create a Japanese detail image. Japanese headline: "' + title + '".'
        rendered = jp25_continuous.apply([p], {'_jp25ContinuousDraft': {'records': {'1': r}}})
        restored = backend.normalize_ai_image_suite_plan(rendered, 1)
        self.assertEqual(restored[0]['visualEnhancement']['approvedCopy']['headline'], title)
        self.assertTrue(backend.ai_image_jp_company_prompt_status(restored, 1)['ready'])

    def test_literal_headline_can_wrap_without_rewording(self):
        from sku_board import jp25_continuous
        r = record(1)
        first, second = LONG_COPY.split('。', 1)
        r['imagePrompt'] = 'Create a Japanese detail. First line "' + first + '。" larger, second line "' + second + '" smaller.'
        self.assertEqual(jp25_continuous.validate(pages()[0], r)['headline'], LONG_COPY)
        r['imagePrompt'] = r['imagePrompt'].replace('締め付け感ゼロ', '締め付け感')
        with self.assertRaises(ValueError): jp25_continuous.validate(pages()[0], r)
        self.assertTrue(jp25_continuous.copy_present('朝。ジャケット1枚で「オフィス↔休日」をスイッチ',
            'First line "朝。" then "ジャケット1枚で「オフィス↔休日」をスイッチ".'))
        p = pages()[0]
        p['textPolicy'] = 'none'
        r['approvedCopy'] = {'headline': '', 'labels': []}
        r['imagePrompt'] = 'Create a product-only detail with no lettering.'
        r['hasHuman'] = False
        rendered = jp25_continuous.apply([p], {'_jp25ContinuousDraft': {'records': {'1': r}}})
        restored = backend.normalize_ai_image_suite_plan(rendered, 1)
        self.assertTrue(backend.ai_image_jp_company_prompt_status(restored, 1)['ready'])

    def test_full_planner_entry_authors_twenty_five_pages_and_reads_saved_edits(self):
        captured = []
        def invoke(settings, messages):
            self.assertTrue(settings['_jp25ContinuousAuthor'])
            context = json.loads(messages[1]['content'].split('\n', 1)[1])
            captured.append(context)
            request = json.loads(messages[-1]['content'].split('\n', 1)[1])
            source = {p['page']: p for p in context['pages']}
            if request.get('creativeBriefOnly'):
                return json.dumps(brief_payload(list(source.values())), ensure_ascii=False), 1
            rows = []
            for n in request['requestedPageNumbers']:
                p = source[n]; headline = '' if p.get('textPolicy') == 'none' else p['sourceHeadline'] or '暮らしに寄り添う'
                rows.append({'page': n, 'sourcePointIndex': p.get('sourcePointIndex', 0), 'hasHuman': False,
                    'scene': 'A kettle in natural side light.',
                    'imagePrompt': 'Create a Japanese kettle photograph.' + (' Headline "'+headline+'".' if headline else ' No lettering.'),
                    'approvedCopy': {'headline': headline, 'labels': []}})
            payload = {'direction': {'productDesign': 'A closed arched-handle kettle.'}, 'pages': rows}
            if request.get('needsSuiteDirections'):
                payload['pageDirections'] = [{'page':p['page'],'visualForm':'editorial',
                    'composition':'A useful kettle view for page '+str(p['page']), 'headlineIdea':p['requiredHeadline'] or ''}
                    for p in context['pages']]
            return json.dumps(payload, ensure_ascii=False), 1
        with patch.object(backend, 'load_ai_director_settings', return_value={'enabled':True, 'baseUrl':'https://fixture.invalid/v1',
                    'model':'fixture', 'apiKey':'fixture', 'openImagePromptsEnabled':False}), \
             patch.object(backend, 'shared_ai_director_enabled', return_value=True), \
             patch.object(backend, 'get_ai_director_cached_analysis', return_value={'productSummary':'白いケトル', '_creativePassStats':{'companyPromptComplete':False}}), \
             patch.object(backend, 'put_ai_director_cached_analysis'), \
             patch.object(backend, 'invoke_ai_director_chat', side_effect=invoke), \
             patch.object(backend.jp25_product, 'extract', side_effect=AssertionError('Old product author pass')), \
             patch.object(backend.jp25_render, 'review_copy', side_effect=AssertionError('Old copy reviewer')), \
             patch.object(backend.jp25_semantic, 'check_batches', side_effect=AssertionError('Old semantic reviewer')):
            result = backend.plan_ai_image_suite({'suiteKey':backend.AI_IMAGE_LANDING_SUITE_KEY,
                'prompt':'日本市場向けの白いケトル。握りやすい持ち手。25枚。', 'suiteCount':25, 'useDirector':True,
                'jp25Workbench': {'referenceMode':'textDesign', 'pages': {'1': {'headline':'毎朝を心地よく', 'scene':'A kettle on a breakfast table.'}}}},
                {'username':'fixture', 'role':'admin'})
        self.assertTrue(result['companyPromptStatus']['ready'], result['companyPromptStatus'])
        self.assertEqual(len(result['suitePages']),25)
        self.assertEqual(result['suitePages'][0]['headline'],'毎朝を心地よく')
        self.assertEqual(captured[0]['pages'][0]['userAdjustments']['scene'],'A kettle on a breakfast table.')
        self.assertEqual(result['director']['creativePassStats']['independentReviewUsed'],False)

    def test_suite_renderer_submits_direct_author_prose_without_legacy_layers(self):
        from sku_board import jp25_continuous
        from sku_board.tests.test_jp25_workbench import image, upload
        from sku_board.tests.test_jp25_prompt_contract_regressions import Jp25PromptContractRegressionTests as Fixture
        product, brief = Fixture.PRODUCT_PROMPT, Fixture.five_point_brief()
        suite = backend.build_ai_image_suite_plan(product, brief, '1500x2000')
        records = {}
        for p in suite:
            p.update({'textPolicy':'minimal','jp25ReferenceMode':'textDesign'})
            r = record(p['page']); r['sourcePointIndex'] = p.get('sourcePointIndex',0)
            records[str(p['page'])] = r
        suite = jp25_continuous.apply(suite, {'_jp25ContinuousDraft':{'records':records}})
        with patch.object(backend,'chatgpt2api_image_tasks_enabled',return_value=True), \
             patch.object(backend,'generate_images_via_chatgpt2api_tasks',return_value={'outputs':[{'index':0,'image':(image(),'image/png')}],
                'errors':[],'pending':[],'taskIds':[],'timedOut':False}) as transport, \
             patch.object(backend,'save_ai_image_outputs',return_value=([{'id':'fixture','name':'fixture.png'}],['fixture-preview'])), \
             patch.object(backend,'ai_image_programmatic_typography_enabled',return_value=False):
            reply = backend.generate_ad_launch_ai_image_edit({'prompt':product,
                'model':'gpt-image-2','size':'1500x2000','quality':'high','count':'1',
                'suiteKey':backend.AI_IMAGE_LANDING_SUITE_KEY,'suiteBrief':brief,
                'suitePlan':json.dumps(suite,ensure_ascii=False),'suitePageIndexes':'[1]',
                'jp25Workbench':json.dumps({'referenceMode':'textDesign'}),
                'referenceBindings':'[{"index":1,"role":"person"}]'}, {'reference0':upload(image())}, {'role':'admin'})
        submitted = transport.call_args.kwargs['prompts'][0]
        self.assertTrue(submitted.startswith(record(1)['imagePrompt']))
        self.assertIn(LONG_COPY,submitted)
        self.assertIn('natural skin texture',submitted)
        self.assertNotIn('taskAnchor',submitted)
        self.assertEqual(reply['materials'][0]['promptSource'],'remote-continuous-director')


class PromptShapeTests(unittest.TestCase):
    """A usable finished-frame description must not be lost over its packaging."""

    def test_prompt_without_the_imperative_prefix_is_accepted_and_normalized(self):
        row = record(1)
        row['imagePrompt'] = 'A Japanese e-commerce image of hands pulling the white waistband. Text: "' + LONG_COPY + '"'
        jp25_continuous.validate(pages()[0], row)
        self.assertTrue(row['imagePrompt'].startswith('Create '))
        self.assertIn(LONG_COPY, row['imagePrompt'])

    def test_prompt_under_an_alias_key_is_recovered(self):
        row = record(1); row.pop('imagePrompt')
        row['prompt'] = 'Create a Japanese e-commerce image. "' + LONG_COPY + '"'
        jp25_continuous.validate(pages()[0], row)
        self.assertIn('Create a Japanese', row['imagePrompt'])

    def test_prompt_wrapped_in_an_object_is_recovered(self):
        row = record(1); row.pop('imagePrompt')
        row['imagePrompt'] = {'text': 'Create a Japanese e-commerce image. "' + LONG_COPY + '"'}
        jp25_continuous.validate(pages()[0], row)
        self.assertIn('Create a Japanese', row['imagePrompt'])

    def test_fenced_reply_is_unwrapped_before_use(self):
        row = record(1)
        row['imagePrompt'] = '```\nCreate a Japanese e-commerce image. "' + LONG_COPY + '"\n```'
        jp25_continuous.validate(pages()[0], row)
        self.assertTrue(row['imagePrompt'].startswith('Create a Japanese'))
        self.assertNotIn('```', row['imagePrompt'])

    def test_whole_record_stuffed_into_the_prompt_field_is_reduced_to_the_prompt(self):
        row = record(1)
        row['imagePrompt'] = json.dumps({'page': 1, 'scene': 'Hands pull the waistband.',
            'imagePrompt': 'Create a Japanese e-commerce image. "' + LONG_COPY + '"'}, ensure_ascii=False)
        jp25_continuous.validate(pages()[0], row)
        self.assertTrue(row['imagePrompt'].startswith('Create a Japanese'))
        self.assertNotIn('"scene"', row['imagePrompt'])

    def test_missing_prompt_reports_what_was_actually_sent(self):
        row = record(1); row.pop('imagePrompt')
        with self.assertRaises(ValueError) as ctx:
            jp25_continuous.validate(pages()[0], row)
        self.assertIn('缺少完整生图提示词', str(ctx.exception))

    def test_over_long_prompt_is_trimmed_at_a_sentence_boundary(self):
        row = record(1)
        row['imagePrompt'] = ('Create a Japanese e-commerce image. Text "' + LONG_COPY + '". ' +
                              'Wide waistband detail. ' * 800)
        jp25_continuous.validate(pages()[0], row)
        self.assertLessEqual(len(row['imagePrompt']), jp25_continuous.PROMPT_LIMIT)
        self.assertIn(LONG_COPY, row['imagePrompt'])

    def test_prompt_that_cannot_be_trimmed_without_losing_copy_is_rejected(self):
        row = record(1)
        row['imagePrompt'] = 'Create ' + 'Wide waistband detail. ' * 800 + LONG_COPY
        with self.assertRaises(ValueError) as ctx:
            jp25_continuous.validate(pages()[0], row)
        self.assertIn('超过', str(ctx.exception))


class CreativeBriefTests(unittest.TestCase):
    def test_brief_is_planned_first_and_written_into_every_page_prompt(self):
        asked = []
        def invoke(messages):
            q = json.loads(messages[-1]['content'].split('\n', 1)[1])
            if q.get('creativeBriefOnly'):
                asked.append(q)
                return brief_payload(pages()), 1
            return {'pages': [record(n) for n in q['requestedPageNumbers']]}, 1
        draft, _ = jp25_continuous.author(pages(), {}, invoke, batch_size=2)
        self.assertTrue(asked, 'the planning steps must run before any page prompt')
        self.assertIn('visualDetails', asked[0]['instruction'])
        self.assertIn('sellingPoints', asked[0]['instruction'])
        self.assertIn('No imagePrompt', asked[0]['instruction'])
        self.assertEqual(draft['creativeBriefStatus'], 'ready')
        applied = jp25_continuous.apply(pages(), {'_jp25ContinuousDraft': draft})
        self.assertIn('[JP25 CREATIVE BRIEF — page 1]', applied[0]['modelPrompt'])
        self.assertIn('握りやすい持ち手', applied[0]['modelPrompt'])
        self.assertIn('#B4672F', applied[0]['modelPrompt'])
        self.assertEqual(applied[0]['jp25CreativeBrief']['version'], jp25_workbench.BRIEF_VERSION)
        self.assertNotIn('jp25CreativeBrief', applied[1])

    def test_a_missing_brief_does_not_block_page_authoring(self):
        def invoke(messages):
            q = json.loads(messages[-1]['content'].split('\n', 1)[1])
            if q.get('creativeBriefOnly'):
                return {'pages': []}, 1
            return {'pages': [record(n) for n in q['requestedPageNumbers']]}, 1
        draft, _ = jp25_continuous.author(pages(), {}, invoke, batch_size=2)
        self.assertEqual(draft['creativeBriefStatus'], 'missing')
        self.assertEqual(sorted(draft['records']), ['1', '2'])


if __name__ == '__main__': unittest.main()
