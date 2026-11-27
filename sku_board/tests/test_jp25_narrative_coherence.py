"""Replay cross-layer review failures at the real semantic review boundary."""
from copy import deepcopy
import json
from pathlib import Path
import unittest
import contextvars
import threading
from unittest.mock import patch

from sku_board import backend, jp25_semantic, jp25_render, jp25_coherence


def coherent_checks(candidate):
    layers = candidate['companyPromptLayers']
    pairs = jp25_coherence.evidence_fields(candidate)
    def value(path):
        return layers[path.split('.')[1]] if '.' in path else candidate[path]
    return {name: {'status': 'pass', 'reason': 'The quoted instructions describe the same supported finished image.',
        'evidence': [{'field': path, 'quote': value(path)[:160]} for path in paths]}
        for name, paths in pairs.items()}


class NarrativeCoherenceTests(unittest.TestCase):
    def test_headline_and_support_quotes_from_one_field_are_valid_when_both_required_fields_are_covered(self):
        decision=self.decision()
        evidence=decision['coherenceChecks']['copyAlignment']['evidence']
        evidence.insert(1,{'field':'companyPromptLayers.layoutAndCopy',
            'quote':self.candidate['companyPromptLayers']['layoutAndCopy'][-100:]})
        _,report,_=self.check(decision)
        self.assertEqual(report['passedPages'],[24])
        decision['coherenceChecks']['copyAlignment']['evidence']=[deepcopy(evidence[0]),deepcopy(evidence[1])]
        _,report,_=self.check(decision)
        self.assertEqual(report['blockedPages'],[24],'Multiple quotes must still cover both required fields')

    def setUp(self):
        data = json.loads(Path(__file__).with_name('fixtures').joinpath('jp25-narrative-conflict.json').read_text(encoding='utf-8'))
        self.page, self.analysis, self.candidate = data['page'], data['analysis'], data['candidate']

    def decision(self, candidate=None):
        candidate = candidate or self.candidate
        return {'page': 24, 'sourcePointIndex': 5, 'status': 'pass', 'issues': [],
                'baselineQuote': 'compares a skirt spread on the bed with the two blouses in her hands, frowning in indecision',
                'coherenceChecks': coherent_checks(candidate)}

    def check(self, decision, previous=None):
        return jp25_semantic.check('prompt', [self.page], self.analysis, [self.candidate],
            lambda _: ({'pages': [decision]}, 1), previous)

    def test_explicit_scope_conflict_cannot_be_overruled_by_outer_pass(self):
        decision = self.decision()
        decision['coherenceChecks']['targetScope'].update(status='conflict',
            reason='Ordinary separates on the left contradict the instruction to wear the target in both panels.')
        _, report, _ = self.check(decision)
        self.assertEqual(report['passedPages'], [])
        self.assertEqual(report['blockedPages'], [24])
        self.assertIn('targetScope', ' '.join(report['failures']['24']))

    def test_pass_needs_all_four_checks_and_real_candidate_quotes(self):
        for change in ('missing', 'invented', 'unrelated'):
            with self.subTest(change=change):
                decision = self.decision()
                if change == 'missing': decision.pop('coherenceChecks')
                elif change == 'invented': decision['coherenceChecks']['copyAlignment']['evidence'][0]['quote'] = 'An absent matching label'
                else: decision['coherenceChecks']['targetScope']['evidence'][0]['field'] = 'companyPromptLayers.colorScheme'
                _, report, _ = self.check(decision)
                self.assertEqual(report['blockedPages'], [24])

    def test_review_receives_frozen_shot_and_exact_print_request(self):
        messages = jp25_semantic.messages('prompt', [self.page], self.analysis, [self.candidate])
        data = json.loads(messages[1]['content'].split('\n', 1)[1])
        record = data['pages'][0]
        self.assertNotIn('localizedHeadline', record['candidate'])
        self.assertNotIn('actionDirection', record['candidate'])
        self.assertEqual(record['photographyPlan'], self.analysis['_jp25PhotographyPlan']['pages'][0])
        prompt = jp25_render.compile_prompt(self.page, self.candidate, 25,
            identity=self.page['productIdentityContract'], global_requirements=self.page.get('renderGlobalRequirements', ''))
        self.assertEqual(record['compiledImagePrompt'], prompt)

    def test_panel_uses_reviewed_final_scene_and_storyboard_instead_of_stale_draft(self):
        page = deepcopy(self.page)
        final = deepcopy(self.candidate)
        final['storyboard'] = {**self.analysis['_jp25PhotographyPlan']['pages'][0]['storyboard'],
                               'visibleProof': '先展示选择上下装的犹豫，再展示一件穿好的状态'}
        analysis = {**deepcopy(self.analysis), 'pageVisualEnhancements': {'24': final},
                    '_jp25PromptReview': {'version': jp25_semantic.VERSION, 'passedPages': [24]}}
        result = backend.apply_ai_director_visual_enhancements([page], analysis)[0]
        self.assertEqual(result['scene'], final['companyPromptLayers']['visualNarrative'])
        self.assertEqual(result['visualEnhancement']['storyboard'], final['storyboard'])

    def test_bad_review_response_can_retry_format_without_reauthoring_candidate(self):
        count = 0
        def invoke(messages):
            nonlocal count
            count += 1
            if count == 1:
                return {'pages': [{'page': 24, 'sourcePointIndex': 5, 'status': 'repair', 'issues': ['Repair scope'],
                    'corrected': {'hardConstraints': 'One version', 'companyPromptLayers': {'hardConstraints': 'Conflicting version'}}}]}, 1
            self.assertIn('审核响应格式须修正', messages[1]['content'])
            return {'pages': [self.decision()]}, 1
        _, report, _ = jp25_semantic.check('prompt', [self.page], self.analysis, [self.candidate], invoke)
        self.assertEqual(count, 2)
        self.assertEqual(report['passedPages'], [24])

    def test_prompt_pass_invalidates_when_approved_photography_changes(self):
        decision = self.decision()
        _, report, _ = self.check(decision)
        changed = deepcopy(self.analysis)
        changed['_jp25PhotographyPlan']['pages'][0]['action'] = 'A different still action, with a different jacket state.'
        calls = []
        jp25_semantic.check('prompt', [self.page], changed, [self.candidate],
            lambda messages: (calls.append(messages) or {'pages': [decision]}, 1), report)
        self.assertEqual(len(calls), 1)

    def test_old_version_pass_is_not_migrated_into_coherence_pass(self):
        old = {'version': 'jp25-source-semantic-v3-print-evidence', 'stage': 'prompt',
               'records': {'24': jp25_semantic._fingerprint('prompt', self.page, self.analysis, self.candidate,
                    version='jp25-source-semantic-v3-print-evidence')}}
        decision = self.decision()
        decision.pop('coherenceChecks')
        _, report, _ = self.check(decision, old)
        self.assertEqual(report['passedPages'], [])

    def test_repaired_actual_candidate_needs_a_new_independent_review(self):
        corrected = deepcopy(self.candidate)
        corrected['actionDirection'] = 'Left: she holds two blouses, hesitating. Right: she walks out in the jumpsuit, jacket over her arm.'
        layers = corrected['companyPromptLayers']
        layers['taskAnchor'] = 'Show morning outfit indecision resolved by a single jumpsuit.'
        layers['visualNarrative'] = 'Left: she compares a skirt spread on the bed with the two blouses in her hands, frowning in indecision. Right: she walks out in the white jumpsuit, jacket over her arm, calm.'
        layers['hardConstraints'] = 'Freeze the white jumpsuit in the right solution panel only. Keep the same person and fair lighting.'
        layers['layoutAndCopy'] = 'Headline: 「朝のコーデ迷いゼロへ」. Left/right difficulty-to-solution panels, with no office/holiday labels.'
        corrected['approvedCopy']['labels'] = []
        calls = []
        def invoke(messages):
            data = json.loads(messages[1]['content'].split('\n', 1)[1])
            actual = data['pages'][0]['candidate']
            calls.append(actual)
            if len(calls) == 1:
                decision = {'page': 24, 'sourcePointIndex': 5, 'status': 'repair', 'issues': ['Unify the comparison and scope.'],
                    'corrected': {'companyPromptLayers': layers, 'actionDirection': corrected['actionDirection'],
                                  'approvedCopy': corrected['approvedCopy']}}
            else:
                decision = self.decision(actual)
            return {'pages': [decision]}, 1
        result, report, _ = jp25_semantic.check('prompt', [self.page], self.analysis, [self.candidate], invoke)
        self.assertEqual(len(calls), 2)
        self.assertEqual(report['passedPages'], [24])
        self.assertEqual(result[0]['approvedCopy']['labels'], [])
        self.assertEqual(set(report['coherenceChecks']['24']), set(coherent_checks(corrected)))

    def test_same_checks_apply_to_bag_and_tool_baselines_without_garment_rules(self):
        for identity, baseline, target in (
            ('Black commuter bag', 'an ordinary cluttered bag', 'the target bag with its documented organizer'),
            ('Wide-grip opener', 'an ordinary narrow handle', 'the target wide handle'),
        ):
            page = {'page': 14, 'role': '对比', 'sourcePointIndex': 1, 'jp25RenderContractVersion': jp25_render.VERSION}
            narrative = f'Matched panels: left shows {baseline}; right shows {target} in the same use situation.'
            candidate = {'approvedCopy': {'headline': '使いやすさを比較', 'labels': []},
                'companyPromptLayers': {k: narrative for k in jp25_render.LAYERS}}
            candidate['companyPromptLayers']['layoutAndCopy'] = 'Headline 「使いやすさを比較」 at top; labels absent.'
            candidate['companyPromptLayers']['hardConstraints'] = f'Keep {identity} identical in target views only; the ordinary baseline remains different.'
            decision = {'page': 14, 'sourcePointIndex': 1, 'status': 'pass', 'issues': [], 'coherenceChecks': coherent_checks(candidate)}
            _, report, _ = jp25_semantic.check('prompt', [page], {}, [candidate], lambda _: ({'pages': [decision]}, 1))
            self.assertEqual(report['passedPages'], [14])

    def test_cached_complete_task_enters_new_review_without_reanalysing_product(self):
        cached = {**deepcopy(self.analysis), '_jp25RenderContractRequired': True,
                  '_jp25PrintEditorKey': 'existing-copy-review',
                  '_creativePassStats': {'companyPromptComplete': True, 'companyPromptPages': 25},
                  '_jp25PromptReview': {'version': 'jp25-source-semantic-v3-print-evidence'}}
        settings = {'enabled': True, 'baseUrl': 'https://example.invalid/v1', 'apiKey': 'test-only',
                    'model': 'fixture', 'visionEnabled': False, 'openImagePromptsEnabled': False}
        pages = backend.build_ai_image_suite_plan('White jumpsuit', '白い連体パンツ')
        with patch.object(backend, 'load_ai_director_settings', return_value=settings), \
             patch.object(backend, 'get_ai_director_cached_analysis', return_value=cached), \
             patch.object(backend, 'put_ai_director_cached_analysis'), \
             patch.object(backend, 'invoke_ai_director_chat', side_effect=AssertionError('Do not rerun first-pass product analysis')), \
             patch.object(backend, 'refine_ai_director_page_visuals', side_effect=ValueError('New coherence review reached')) as review:
            backend.refine_ai_image_suite_plan_with_director(pages, 'White jumpsuit', '白い連体パンツ',
                backend.AI_IMAGE_LANDING_SUITE_KEY, 'JP', company_effect_mode=True)
        self.assertEqual(review.call_count, 1)
        self.assertEqual(review.call_args.args[2]['_jp25ProductProfile'], cached['_jp25ProductProfile'])
        self.assertEqual(review.call_args.args[2]['_jp25PhotographyPlan'], cached['_jp25PhotographyPlan'])

    def test_parallel_review_preserves_task_context_and_isolates_failed_group(self):
        context = contextvars.ContextVar('review-test-context', default='missing')
        token = context.set('current task')
        barrier = threading.Barrier(2)
        pages = [{'page': n, 'sourcePointIndex': n} for n in range(1, 7)]
        def invoke(messages):
            self.assertEqual(context.get(), 'current task')
            data = json.loads(messages[1]['content'].split('\n', 1)[1])
            numbers = [p['contentContract']['page'] for p in data['pages']]
            barrier.wait(timeout=2)
            if numbers[0] == 4: raise ValueError('One group unavailable')
            return {'pages': [{'page': n, 'sourcePointIndex': n, 'status': 'pass', 'issues': []} for n in numbers]}, 1
        try:
            _, report, _ = jp25_semantic.check_batches('prompt', pages, {}, [{} for _ in pages], invoke)
        finally:
            context.reset(token)
        self.assertEqual(report['passedPages'], [1, 2, 3])
        self.assertEqual(report['blockedPages'], [4, 5, 6])

    def test_empty_optional_layer_patch_does_not_discard_real_storyboard_repair(self):
        board = {**self.analysis['_jp25PhotographyPlan']['pages'][0]['storyboard'], 'visibleProof': '普通搭配犹豫与一件穿好的状态形成对照'}
        calls = 0
        def invoke(messages):
            nonlocal calls
            calls += 1
            candidate = json.loads(messages[1]['content'].split('\n', 1)[1])['pages'][0]['candidate']
            decision = ({'page': 24, 'sourcePointIndex': 5, 'status': 'repair', 'issues': ['Sync storyboard'],
                         'corrected': {'storyboard': board, 'companyPromptLayers': {}}}
                        if calls == 1 else self.decision(candidate))
            return {'pages': [decision]}, 1
        result, report, _ = jp25_semantic.check('prompt', [self.page], self.analysis, [self.candidate], invoke)
        self.assertEqual(result[0].get('storyboard'), board)
        self.assertEqual(report['passedPages'], [24])


if __name__ == '__main__':
    unittest.main()
