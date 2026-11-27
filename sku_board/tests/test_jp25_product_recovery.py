"""Recovery at the actual product extraction/audit boundary, without images."""
from copy import deepcopy
import unittest
import json
from unittest.mock import patch

from sku_board import backend, jp25_product, jp25_semantic, jp25_creative, jp25_render
from sku_board.tests.test_jp25_narrative_coherence import coherent_checks


BRIEF = '黒いナイロンバッグ。ファスナー付き。'


def profile():
    return {'category': 'commuter bag', 'family': 'accessory',
            'identity': 'Black nylon bag', 'sourceQuote': '黒いナイロンバッグ',
            'features': [{'part': 'closure', 'description': 'top zipper',
                          'basis': 'brief', 'sourceQuote': 'ファスナー付き'}],
            'unknowns': []}


class ProductRecoveryTests(unittest.TestCase):
    def test_translated_source_quotes_are_repaired_together_without_accepting_them(self):
        brief = '这是优雅收腰V领气质女装连体裤产品，白色为主色。一体裤为阔腿长裤。'
        correct = {'category': 'jumpsuit', 'family': 'apparel', 'identity': 'White V-neck jumpsuit',
            'sourceQuote': '优雅收腰V领气质女装连体裤产品', 'unknowns': [],
            'features': [
                {'part': 'neckline', 'description': 'V-neck', 'basis': 'brief', 'sourceQuote': 'V领气质女装连体裤'},
                {'part': 'category', 'description': 'one-piece trousers', 'basis': 'brief', 'sourceQuote': '女装连体裤'}]}
        invalid = deepcopy(correct)
        invalid['sourceQuote'] = '優雅収腰V領気質女装連体裤产品'
        invalid['features'][0]['sourceQuote'] = 'V領気質女装連体裤'
        invalid['features'][1]['sourceQuote'] = '女装連体裤'
        invalid['designChoices'] = [{'part': 'waistband', 'appearance': 'A' * 165}]
        with self.assertRaises(ValueError):
            jp25_product.normalize(invalid, brief, [], text_design=True)
        calls = []
        def invoke(messages):
            calls.append(deepcopy(messages))
            if len(calls) == 1:
                return invalid, 1
            repair = messages[-1]['content']
            if all(field in repair for field in ('sourceQuote', 'features[0].sourceQuote', 'features[1].sourceQuote', 'designChoices[0].appearance')) \
                    and '优雅收腰V领气质女装连体裤' in repair:
                return correct, 1
            return invalid, 1
        actual, elapsed = jp25_product.extract([], {'photographyGlobalRequirements': brief}, [], invoke)
        self.assertEqual(actual['sourceQuote'], correct['sourceQuote'])
        self.assertEqual(len(calls), 2, 'One correction must report every invalid quote rather than chase one per request')
        self.assertEqual(elapsed, 2)
        self.assertEqual(invalid['features'][0]['sourceQuote'], 'V領気質女装連体裤')

    def test_intent_quote_guidance_stays_in_the_assigned_source(self):
        value = {'sourcePointIndex': 2, 'sourceQuote': 'other product has a zipper',
            'customerProblem': 'none', 'mechanism': 'none', 'observableOutcome': 'none', 'baseline': 'none'}
        with self.assertRaises(ValueError) as error:
            jp25_product.normalize_intent(value, 'Current product has a button.')
        self.assertIn('sourceQuote', str(error.exception))
        self.assertNotIn('zipper" is valid', str(error.exception))

    def test_photography_format_repair_does_not_consume_independent_review(self):
        page = {'page': 6, 'sourcePointIndex': 2}
        calls = []
        def invoke(messages):
            calls.append(deepcopy(messages))
            if len(calls) == 1:
                return {'photographyPlan': []}, 1
            if len(calls) == 2:
                repair = '\n'.join(m['content'] for m in messages if isinstance(m['content'], str))
                self.assertIn('语义检查未返回逐页结果', repair)
                self.assertIn('sourcePointIndex', repair)
                return {'pages': [{'page': 6, 'sourcePointIndex': 2, 'status': 'repair',
                    'issues': ['Adjust action'], 'corrected': {'scene': 'The corrected supported product view.'}}]}, 1
            return {'pages': [{'page': 6, 'sourcePointIndex': 2, 'status': 'pass', 'issues': []}]}, 1
        result, report, elapsed = jp25_semantic.check('photography', [page], {}, [{'scene': 'Original view'}], invoke)
        self.assertEqual(report['passedPages'], [6])
        self.assertEqual(result[0]['scene'], 'The corrected supported product view.')
        self.assertEqual(len(calls), 3)
        self.assertEqual(elapsed, 3)

    def test_repeated_wrong_review_shape_stays_blocked_and_bounded(self):
        calls = []
        def invoke(messages):
            calls.append(messages)
            return {'photographyPlan': []}, 1
        with self.assertRaisesRegex(ValueError, '逐页结果'):
            jp25_semantic.check('photography', [{'page': 6}], {}, [{'scene': 'Original view'}], invoke)
        self.assertEqual(len(calls), 2)

    def test_truncated_global_plan_gets_one_larger_compact_retry(self):
        calls = []
        def invoke(runtime, messages):
            content = messages[1]['content']
            if '[JP25 CURRENT PRODUCT EXTRACTION]' in content: return json.dumps(profile()), 1
            if '[JP25 PRODUCT CONSISTENCY]' in content: return json.dumps({'status': 'pass'}), 1
            calls.append((deepcopy(runtime), deepcopy(messages)))
            if len(calls) == 1:
                raise ValueError('AI 导演方案正文被输出额度截断，未返回完整 JSON')
            raise ValueError('stop after compact retry')
        with patch.object(backend, 'invoke_ai_director_chat', side_effect=invoke):
            with self.assertRaisesRegex(ValueError, 'stop after compact retry'):
                backend.refine_ai_director_page_visuals({'model': 'fixture', '_jp25QualityGate': True, '_jp25CreativePlanning': True},
                    [{'page': 1, 'jp25ReferenceMode': 'textDesign'}], {'photographyGlobalRequirements': BRIEF},
                    backend.AI_IMAGE_LANDING_SUITE_KEY, 'JP', {})
        self.assertEqual(len(calls), 2)
        self.assertGreater(calls[1][0]['_maxOutputTokens'], calls[0][0]['_maxOutputTokens'])
        for _, messages in calls:
            self.assertEqual(json.loads(messages[1]['content'].split('\n', 1)[1])['requestedPageNumbers'], [1])

    def test_transient_520_retries_once_but_does_not_retry_authentication_errors(self):
        runtime = {'model': 'fixture', '_singleModel': True, 'timeout': 30, '_totalTimeout': 60}
        with patch.object(backend, 'invoke_ai_director_chat_once', side_effect=[
                ValueError('AI 导演返回错误（HTTP 520）：<!DOCTYPE html>'), ('{"ok":true}', 1)]) as invoke, \
             patch.object(backend.time, 'sleep'):
            content, _ = backend.invoke_ai_director_chat(runtime, [{'role': 'user', 'content': 'Return JSON.'}])
        self.assertEqual(content, '{"ok":true}')
        self.assertEqual(invoke.call_count, 2)
        with patch.object(backend, 'invoke_ai_director_chat_once', side_effect=ValueError('HTTP 401 invalid key')) as invoke:
            with self.assertRaisesRegex(ValueError, '401'):
                backend.invoke_ai_director_chat(runtime, [{'role': 'user', 'content': 'Return JSON.'}])
        self.assertEqual(invoke.call_count, 1)

    def test_pending_correction_key_changes_with_source_shot_or_manual_adjustment(self):
        page = {'page': 1, 'sourcePointVerbatim': 'Black bag'}
        analysis = {'_jp25PhotographyPlan': {'pages': [{'page': 1, 'scene': 'Front product view'}]}}
        key = jp25_semantic.pending_key(page, analysis)
        for changed in ({**page, 'sourcePointVerbatim': 'Red kettle'}, {**page, 'userAdjustments': {'headline': '別の見出し'}}):
            self.assertNotEqual(key, jp25_semantic.pending_key(changed, analysis))
        changed = deepcopy(analysis)
        changed['_jp25PhotographyPlan']['pages'][0]['scene'] = 'Interior product detail'
        self.assertNotEqual(key, jp25_semantic.pending_key(page, changed))

    def test_prompt_review_receives_exact_machine_validation_error(self):
        page = {'page': 1, 'jp25RenderContractVersion': jp25_render.VERSION}
        candidate = {'approvedCopy': {'headline': 'バッグ', 'labels': []},
                     'companyPromptLayers': {k: 'One product photo.' for k in jp25_render.LAYERS}}
        candidate['companyPromptLayers']['layoutAndCopy'] = 'Print headline "バッグ" at top.'
        candidate['companyPromptLayers']['hardConstraints'] = 'Also print 未承認の文言.'
        message = jp25_semantic.messages('prompt', [page], {}, [candidate])
        data = json.loads(message[1]['content'].split('\n', 1)[1])
        self.assertIn('未批准', ' '.join(data['pages'][0]['renderContractErrors']))

    def test_pending_repaired_prompt_is_reviewed_again_without_losing_or_reauthoring_it(self):
        page = {'page': 1, 'role': '品牌首屏', 'focusSlot': 'hero', 'jp25ReferenceMode': 'textDesign',
                'headline': 'バッグ', 'textPolicy': 'requested'}
        photo = {'page': 1, **{f: 'One product photo.' for f in jp25_creative.PHOTOGRAPHY_FIELDS},
                 'hasHuman': False, 'storyboard': {'pageType': 'hero', **{k: '展示当前商品' for k in
                     ('conversionGoal', 'customerQuestion', 'visibleProof', 'emotion', 'readingOrder')}}}
        layers = {k: 'One product photo.' for k in jp25_render.LAYERS}
        layers['layoutAndCopy'] = 'Print headline "バッグ" at top.'
        resumed = False
        authors = []
        def invoke(runtime, messages):
            content = messages[1]['content']
            if '[JP25 CURRENT PRODUCT EXTRACTION]' in content: return json.dumps(profile()), 1
            if '[JP25 PRODUCT CONSISTENCY]' in content: return json.dumps({'status': 'pass'}), 1
            if '[JP25 GLOBAL PHOTOGRAPHY PLAN]' in content:
                return json.dumps({'visualBible': {'mood': 'calm', 'lighting': 'window', 'palette': '#e5e8ef'}, 'pages': [photo]}), 1
            if '[JP25 PRINT COPY EDITOR]' in content: return json.dumps({'replacements': []}), 1
            if '[JP25 SEMANTIC REVIEW]' in content:
                data = json.loads(content.split('\n', 1)[1])
                repair = data['stage'] == 'prompt' and not resumed
                return json.dumps({'pages': [{'page': 1, 'sourcePointIndex': 0,
                    **({'coherenceChecks': coherent_checks(data['pages'][0]['candidate'])} if data['stage'] == 'prompt' else {}),
                    'status': 'repair' if repair else 'pass', 'issues': ['Refine photo'] if repair else [],
                    **({'corrected': {'companyPromptLayers': {'visualNarrative': 'The corrected target bag is shown frontally.'}, 'imagePrompt': 'Create a Japanese e-commerce hero image. The corrected target bag is shown frontally. Text overlay: \"バッグ\".'}} if repair else {})}]}), 1
            authors.append(1)
            return json.dumps({'pages': [{'page': 1, 'visualEnhancement': {'companyPromptLayers': layers,
                               'imagePrompt': 'Create a Japanese e-commerce hero image. The target bag is shown frontally. Text overlay: \"バッグ\".',
                               'approvedCopy': {'headline': 'バッグ', 'labels': []}}}]}), 1
        settings = {'model': 'fixture', '_jp25QualityGate': True, '_jp25CreativePlanning': True}
        with patch.object(backend, 'invoke_ai_director_chat', side_effect=invoke):
            first, _ = backend.refine_ai_director_page_visuals(settings, [page], {'photographyGlobalRequirements': BRIEF},
                backend.AI_IMAGE_LANDING_SUITE_KEY, 'JP', {})
            self.assertFalse(first['_creativePassStats']['companyPromptComplete'])
            self.assertNotIn('1', first['pageVisualEnhancements'])
            resumed = True
            final, _ = backend.refine_ai_director_page_visuals(settings, [page], first,
                backend.AI_IMAGE_LANDING_SUITE_KEY, 'JP', {})
        self.assertTrue(final['_creativePassStats']['companyPromptComplete'])
        self.assertEqual(len(authors), 1)
        self.assertEqual(final['pageVisualEnhancements']['1']['companyPromptLayers']['visualNarrative'],
                         'The corrected target bag is shown frontally.')

    def test_final_review_correction_is_saved_pending_a_separate_pass(self):
        page = {'page': 14, 'sourcePointIndex': 1, 'role': '结构与工艺'}
        calls = []
        def invoke(messages):
            calls.append(messages)
            return {'pages': [{'page': 14, 'sourcePointIndex': 1, 'status': 'repair',
                'issues': ['Keep scene and layout consistent'],
                'corrected': {'scene': 'First correction' if len(calls) == 1 else 'Final corrected matched product scene'}}]}, 1
        checked, report, _ = jp25_semantic.check('photography', [page], {}, [{'scene': 'Original scene'}], invoke)
        self.assertEqual(checked[0]['scene'], 'Final corrected matched product scene')
        self.assertEqual(report['blockedPages'], [14])
        self.assertEqual(report['passedPages'], [])
        self.assertNotIn('14', report['records'])
        resumed, passed, _ = jp25_semantic.check('photography', [page], {}, checked,
            lambda _: ({'pages': [{'page': 14, 'sourcePointIndex': 1, 'status': 'pass', 'issues': []}]}, 1), report)
        self.assertEqual(passed['passedPages'], [14])
        self.assertEqual(resumed[0]['scene'], checked[0]['scene'])

    def test_first_pass_failure_handler_keeps_the_completed_second_pass_checkpoint(self):
        saved = {}
        settings = {'enabled': True, 'apiKey': 'fixture-only', 'baseUrl': 'https://example.invalid/v1',
                    'model': 'fixture', 'fallbackModels': [], 'timeout': 120,
                    'visionEnabled': False, 'openImagePromptsEnabled': False}
        pages = backend.build_ai_image_suite_plan('bag', BRIEF)
        for page in pages:
            page['jp25ReferenceMode'] = 'textDesign'
        def put(key, analysis):
            saved[key] = deepcopy(analysis)
        def fail_later(runtime, page_list, analysis, *args, **kwargs):
            checkpoint = {**analysis, '_jp25ProductProfile': jp25_product.normalize(profile(), BRIEF, [], text_design=True),
                          '_jp25ProductProfileKey': 'current-product'}
            put(runtime['_jp25CacheKey'], checkpoint)
            raise ValueError('photography model unavailable')
        response = {'productSummary': 'Black nylon bag', 'mainSellingPoints': [],
                    'pages': [{'page': p['page'], 'focusTitle': p['focusTitle']} for p in pages]}
        with patch.object(backend, 'load_ai_director_settings', return_value=settings), \
             patch.object(backend, 'get_ai_director_cached_analysis', side_effect=lambda k: deepcopy(saved.get(k))), \
             patch.object(backend, 'put_ai_director_cached_analysis', side_effect=put), \
             patch.object(backend, 'invoke_ai_director_chat', return_value=(json.dumps(response), 1)), \
             patch.object(backend, 'refine_ai_director_page_visuals', side_effect=fail_later) as refine:
            _, metadata = backend.refine_ai_image_suite_plan_with_director(pages, 'bag', BRIEF,
                backend.AI_IMAGE_LANDING_SUITE_KEY, 'JP', company_effect_mode=True)
        refine.assert_called_once()
        self.assertIn('photography model unavailable', metadata['creativePassWarning'])
        self.assertEqual(len(saved), 1)
        self.assertEqual(next(iter(saved.values()))['_jp25ProductProfileKey'], 'current-product')

    def test_image_gateway_list_errors_keep_the_real_message(self):
        actual = backend.chatgpt2api_task_error({'status': 'failed', 'error': [
            {'message': 'remote account quota exhausted'}, '', {'detail': ['temporary upstream failure']} ]})
        self.assertEqual(actual, 'remote account quota exhausted；temporary upstream failure')

    def test_valid_product_is_checkpointed_before_later_photography_failure(self):
        page = {'page': 1, 'jp25ReferenceMode': 'textDesign'}
        settings = {'model': 'fixture', '_jp25QualityGate': True, '_jp25CreativePlanning': True,
                    '_jp25CacheKey': 'fixture-current-task'}
        snapshots = []
        def invoke(settings, messages):
            content = messages[1]['content']
            if '[JP25 CURRENT PRODUCT EXTRACTION]' in content:
                return json.dumps(profile()), 1
            if '[JP25 PRODUCT CONSISTENCY]' in content:
                return json.dumps({'status': 'pass'}), 1
            raise ValueError('photography model unavailable')
        with patch.object(backend, 'invoke_ai_director_chat', side_effect=invoke), \
             patch.object(backend, 'put_ai_director_cached_analysis', side_effect=lambda k,a: snapshots.append(deepcopy(a))):
            with self.assertRaisesRegex(ValueError, 'photography model unavailable'):
                backend.refine_ai_director_page_visuals(settings, [page], {'photographyGlobalRequirements': BRIEF},
                    backend.AI_IMAGE_LANDING_SUITE_KEY, 'JP', {})
        self.assertTrue(snapshots, 'save completed product stage before calling photography')
        self.assertEqual(snapshots[-1]['_jp25ProductProfile']['identity'], 'Black nylon bag')
        self.assertTrue(snapshots[-1]['_jp25ProductAuditKey'])

    def test_invalid_output_has_a_bounded_retry_and_never_truncates_or_defaults(self):
        invalid = profile()
        invalid['identity'] = 'Z' * 401
        calls = []
        def invoke(messages):
            calls.append(messages)
            return invalid, 1
        with self.assertRaisesRegex(ValueError, 'identity'):
            jp25_product.extract([], {'photographyGlobalRequirements': BRIEF}, [], invoke)
        self.assertEqual(len(calls), jp25_product.FORMAT_ATTEMPTS)
        self.assertEqual(len(invalid['identity']), 401)

    def test_format_repair_uses_all_invalid_fields_and_keeps_valid_source_evidence(self):
        invalid = profile()
        invalid['identity'] = 'Black nylon commuter bag with top zipper. ' * 12
        invalid['features'][0]['description'] = 'The bag has a top zipper closure. ' * 8
        calls = []

        def invoke(messages):
            calls.append(deepcopy(messages))
            if len(calls) == 1:
                return invalid, 1
            repair = messages[-1]['content']
            # Repair both independent invalid fields in one model request.
            if 'features[0].description' in repair and 'identity' in repair:
                return profile(), 1
            return invalid, 1

        actual, elapsed = jp25_product.extract([], {'photographyGlobalRequirements': BRIEF}, [], invoke)
        self.assertEqual(actual['identity'], 'Black nylon bag')
        self.assertEqual(actual['features'][0]['sourceQuote'], 'ファスナー付き')
        self.assertEqual(elapsed, 2)
        self.assertEqual(len(calls), 2)

    def test_normalized_whitespace_does_not_count_as_product_description(self):
        candidate = profile()
        candidate['identity'] = 'Black' + ' \n ' * 150 + 'nylon bag'
        actual = jp25_product.normalize(candidate, BRIEF, [], text_design=True)
        self.assertEqual(actual['identity'], 'Black nylon bag')

    def test_auditor_repairs_invalid_field_before_accepting_corrected_profile(self):
        original = jp25_product.normalize(profile(), BRIEF, [], text_design=True)
        invalid = profile()
        invalid['identity'] = 'Black nylon commuter bag with top zipper. ' * 12
        replies = [({'status': 'repair', 'correctedProfile': invalid}, 1),
                   ({'status': 'repair', 'correctedProfile': profile()}, 1),
                   ({'status': 'pass'}, 1)]
        actual, elapsed = jp25_product.audit(original, [], {'photographyGlobalRequirements': BRIEF}, [],
            lambda _: replies.pop(0))
        self.assertEqual(actual['identity'], original['identity'])
        self.assertEqual(elapsed, 3)


if __name__ == '__main__':
    unittest.main()
