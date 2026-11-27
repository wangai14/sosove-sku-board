"""Verify the actual authored-prompt handoff, lettering, edits and review boundary."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch
from io import BytesIO
from PIL import Image

from sku_board import backend, jp25_coherence, jp25_render, jp25_semantic, jp25_workbench
from sku_board.tests.test_jp25_photographer_brief import PhotographerBriefTests


class DirectPromptTests(unittest.TestCase):
    def test_complete_prompt_authors_request_one_page_per_batch(self):
        pages = [{**self.page(), 'page': n} for n in (1, 2, 3)]
        batches = []
        def messages(batch, *args, **kwargs):
            batches.append([p['page'] for p in batch])
            return [{'role': 'user', 'content': json.dumps({'numbers': batches[-1]})}]
        def invoke(settings, request):
            numbers = json.loads(request[0]['content'])['numbers']
            return json.dumps({'pages': [{'page': n, 'visualEnhancement': self.page()['visualEnhancement']} for n in numbers]}), 1
        with patch.object(backend, 'build_ai_director_page_refinement_messages', side_effect=messages), \
             patch.object(backend, 'invoke_ai_director_chat', side_effect=invoke):
            actual, _ = backend.refine_ai_director_page_visuals({'model': 'fixture'}, pages,
                {'_jp25DirectPromptRequired': True}, backend.AI_IMAGE_LANDING_SUITE_KEY, 'JP', {})
        self.assertTrue(batches)
        self.assertEqual(max(map(len, batches)), 1, 'Full authored prompts must fit the configured single-call timeout')
        self.assertEqual(len(actual['pageVisualEnhancements']), 3)

    def test_text_design_author_reuses_analysis_and_renderer_references_are_not_changed(self):
        image = BytesIO(); Image.new('RGB', (8, 8), 'white').save(image, 'PNG')
        refs = [('style.png', image.getvalue(), 'image/png'), ('person.png', image.getvalue(), 'image/png')]
        original = deepcopy(refs)
        analysis = {'_jp25ProductProfile': {'family': 'home', 'category': 'kettle', 'identity': 'Written kettle',
                'features': [], 'unknowns': [], 'referenceMode': 'textDesign'},
            'referenceBreakdown': [{'index': 1, 'role': 'styleset'}, {'index': 2, 'role': 'person'}]}
        messages = backend.build_ai_director_page_refinement_messages([self.page()], analysis,
            backend.AI_IMAGE_LANDING_SUITE_KEY, 'JP', {}, reference_images=refs, reference_bindings=analysis['referenceBreakdown'])
        self.assertIsInstance(messages[1]['content'], str, 'Re-reading unrelated garments must not delay each text-design page author')
        self.assertEqual(refs, original)

    def page(self):
        page = PhotographerBriefTests().page()
        page['jp25DirectPromptVersion'] = 'jp25-direct-prompt-v1'
        page['jp25ReferenceMode'] = 'textDesign'
        page['visualEnhancement']['imagePrompt'] = (
            'Create a Japanese e-commerce detail image, 3:4 portrait.\n\n'
            'Hands lift the stainless kettle from its detachable base beside a kitchen sink. '
            'The black closed handle and plain round lid remain visible in soft window light.\n\n'
            'Text overlay in Japanese: "毎日、使いやすく" as headline at top; '
            '"75cmコード" beside the visible cord.\n\n'
            'Color scheme: #E5E8EF background, charcoal type. Style: natural editorial photography. '
            'Keep the same kettle, handle and 75 cm cord; realistic hands and sharp Japanese lettering.')
        return page

    def test_real_compiler_uses_complete_prompt_without_internal_goal_prose(self):
        page = self.page(); original = deepcopy(page)
        prompt = backend.ai_image_jp_company_remote_authored_execution_prompt(page, 'Kettle', 25)
        self.assertIn(page['visualEnhancement']['imagePrompt'], prompt)
        self.assertNotIn('Show the detachable-base benefit.', prompt)
        self.assertNotIn('A calm daily task.', prompt)
        self.assertIn('75 cm cord', prompt)
        self.assertTrue(backend.ai_image_prompt_has_human(prompt))
        self.assertEqual(page, original)

    def test_missing_complete_prompt_cannot_pass_new_page_contract(self):
        page = self.page(); page['visualEnhancement'].pop('imagePrompt')
        with self.assertRaisesRegex(ValueError, '完整.*提示词'):
            jp25_render.validate(page, page['visualEnhancement'])

    def test_normalizer_and_review_keep_actual_complete_prompt(self):
        page = self.page(); visual = backend.normalize_ai_director_visual_enhancement(page['visualEnhancement'])
        self.assertEqual(visual['imagePrompt'], page['visualEnhancement']['imagePrompt'])
        context = json.loads(jp25_semantic.messages('prompt', [page], {}, [visual])[1]['content'].split('\n', 1)[1])
        self.assertEqual(context['pages'][0]['candidate']['imagePrompt'], visual['imagePrompt'])
        self.assertIn(visual['imagePrompt'], context['pages'][0]['compiledImagePrompt'])
        for fields in jp25_coherence.evidence_fields(visual).values():
            self.assertIn('imagePrompt', fields)
            self.assertEqual(len(fields), 2)

    def test_complete_prompt_reviews_are_bounded_and_preserve_all_page_results(self):
        from sku_board.tests.test_jp25_narrative_coherence import coherent_checks
        pages = [{**self.page(), 'page': number} for number in (1, 2, 3)]
        def invoke(messages):
            context = json.loads(messages[1]['content'].split('\n', 1)[1])
            self.assertEqual(len(context['pages']), 1)
            row = context['pages'][0]
            return {'pages': [{'page': row['contentContract']['page'], 'sourcePointIndex': 0,
                'status': 'pass', 'issues': [], 'coherenceChecks': coherent_checks(row['candidate'])}]}, 1
        _, report, _ = jp25_semantic.check_batches('prompt', pages, {}, [p['visualEnhancement'] for p in pages], invoke)
        self.assertEqual(report['passedPages'], [1, 2, 3])

    def test_saved_plan_keeps_multiline_complete_prompt_and_tail_without_truncation(self):
        from sku_board.tests.test_jp25_text_design import TextDesignTests
        page = self.page()
        page['modelPrompt'] = page['visualEnhancement']['imagePrompt'] + '\n\n' + 'Source-backed detail. ' * 170 + 'FINAL_TAIL'
        saved = [{**p, **page, 'page': p['page'], 'headline': '毎日、使いやすく'} for p in TextDesignTests().pages()]
        result = backend.normalize_ai_image_suite_plan(json.loads(json.dumps(saved)))
        self.assertEqual(result[0]['modelPrompt'], page['modelPrompt'])
        self.assertEqual(result[0]['jp25DirectPromptVersion'], page['jp25DirectPromptVersion'])

    def test_copy_editor_updates_actual_prompt_together_with_internal_layers(self):
        page = self.page()
        def invoke(messages):
            return {'replacements': [{'page': 4, 'old': '毎日、使いやすく', 'new': '毎日を、軽やかに'}]}, 1
        result, _, _, _ = jp25_render.review_copy([page], {}, [page['visualEnhancement']], invoke)
        jp25_render.validate(page, result[0])
        self.assertIn('毎日を、軽やかに', result[0]['imagePrompt'])
        self.assertNotIn('毎日、使いやすく', result[0]['imagePrompt'])

    def test_inexact_review_quote_still_fails_and_gives_a_real_verbatim_excerpt(self):
        from sku_board.tests.test_jp25_narrative_coherence import coherent_checks
        candidate = self.page()['visualEnhancement']
        checks = coherent_checks(candidate)
        record = checks['sceneAction']['evidence'][-1]
        record['quote'] = 'Detail panel: Hands lift the stainless kettle from its detachable base beside a kitchen sink.'
        with self.assertRaisesRegex(ValueError, '可逐字引用的原文片段：Hands lift the stainless kettle'):
            jp25_coherence.validate(checks, candidate)

    def test_final_prompt_cannot_hide_extra_or_missing_printed_copy(self):
        for suffix, replacement in [(' "認証済み" as trust badge.', None), ('', '便利な毎日')]:
            page = self.page(); visual = page['visualEnhancement']
            if replacement: visual['imagePrompt'] = visual['imagePrompt'].replace('毎日、使いやすく', replacement)
            visual['imagePrompt'] += suffix
            with self.assertRaises(ValueError): jp25_render.validate(page, visual)

    def test_user_scene_edit_invalidates_old_final_prompt_and_headline_edit_syncs(self):
        page = self.page()
        updated = jp25_workbench.effective_page(page, {'pages': {'4': {'headline': '毎日を、軽やかに'}}})
        self.assertIn('毎日を、軽やかに', updated['visualEnhancement']['imagePrompt'])
        self.assertNotIn('毎日、使いやすく', updated['visualEnhancement']['imagePrompt'])
        updated = jp25_workbench.effective_page(page, {'pages': {'4': {'scene': 'Hands hold the kettle on a balcony.'}}})
        self.assertNotIn('imagePrompt', updated['visualEnhancement'])


if __name__ == '__main__': unittest.main()
