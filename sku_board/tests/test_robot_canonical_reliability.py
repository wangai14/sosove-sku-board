"""Real saved-plan compilation should not depend on a second prose transcript."""
from copy import deepcopy
from unittest.mock import patch

from sku_board import design_robot as robot, robot_prompt_compiler as compiler, robot_main_panel as bridge
from sku_board.visual_agents import failures
from sku_board.tests import test_design_robot as fixtures


class CanonicalReliabilityTests(fixtures.DesignRobotTests):
    def plan(self):
        board = fixtures.board()
        board['pages'][0].update(subtitle='毎日の装い。', sellingModules=[
            {'title': '丸い襟', 'description': '自然な首まわり。', 'icon': 'collar'}])
        self.answers = [fixtures.analysis(), board]
        self.project = self.turn('plan_storyboard', [], request='map')
        return robot.load(self.store, self.actor, self.project['sessionId'])

    def test_duplicate_prose_cannot_block_or_change_approved_final_copy(self):
        state = self.plan()
        raw = fixtures.page(1)
        raw['imagePrompt'] = raw['imagePrompt'].replace('自然な一着', '自然な / 一着')
        self.answers = [{'pages': [raw]}]
        result = self.turn(numbers=[1], request='canonical')
        page = result['pages'][0]
        for exact in ('Headline: 自然な一着', 'Subtitle: 毎日の装い。', 'Module: 丸い襟 — 自然な首まわり。', 'Label: 日常に'):
            self.assertIn(exact, page['resolvedPrompt'])
        self.assertNotIn('自然な / 一着', page['resolvedPrompt'])
        self.assertIn('Garment authority: Image 1.', page['resolvedPrompt'])
        self.assertEqual(page['planSource'], 'saved-creative-plan')
        self.assertTrue(page['draftDiagnostics'])
        self.assertEqual(page['sourceImagePrompt'], raw['imagePrompt'])

    def test_missing_preservation_uses_source_rule_without_inventing_product_facts(self):
        self.plan()
        raw = fixtures.page(1); raw['mustPreserve'] = None; raw['imagePrompt'] = ''
        self.answers = [{'pages': [raw]}]
        page = self.turn(numbers=[1], request='preservation')['pages'][0]
        self.assertTrue(page['mustPreserve'])
        self.assertIn('Garment authority: Image 1.', page['resolvedPrompt'])
        self.assertNotIn('elastic', page['resolvedPrompt'].lower())
        self.assertEqual(page['sourceImagePrompt'], '')

    def test_explicit_bad_boundary_and_wrong_product_source_still_fail(self):
        state = self.plan()
        for change in ({'mustPreserve': {'not': 'a constraint'}}, {'productReferenceIndexes': [99]}, {'imagePrompt': {}}):
            with self.subTest(change=change):
                raw = fixtures.page(1); raw.update(change)
                with self.assertRaises(ValueError):robot.clean_page(raw, [1], state)

    def test_actual_renderer_copy_is_validated_not_blindly_trusted(self):
        self.plan(); self.answers = [{'pages': [fixtures.page(1)]}]
        with patch.object(compiler, 'compile_prompt', return_value='Missing all approved copy'):
            with self.assertRaisesRegex(ValueError, '实际提交提示词.*文案'):
                self.turn(numbers=[1], request='broken-compiler')
        saved = robot.load(self.store, self.actor, self.project['sessionId'])
        self.assertFalse(saved['pages'])
        self.assertTrue(saved['blueprint'])

    def test_legacy_inline_revision_still_requires_its_copy(self):
        self.plan(); self.answers = [{'pages': [fixtures.page(1)]}]
        self.project = self.turn(numbers=[1], request='first')
        state = robot.load(self.store, self.actor, self.project['sessionId'])
        state['blueprint']['schemaVersion']='legacy-inline'
        raw = fixtures.page(1); raw['imagePrompt'] = raw['imagePrompt'].replace('自然な一着', 'wrong')
        with self.assertRaisesRegex(ValueError, '逐字文案'):
            robot.clean_page(raw, [1], state)

    def test_modern_revision_uses_structured_copy_and_keeps_saved_preservation(self):
        self.plan(); self.answers = [{'pages': [fixtures.page(1)]}]
        self.project = self.turn(numbers=[1], request='first-modern')
        state = robot.load(self.store, self.actor, self.project['sessionId'])
        previous = state['pages']['1']
        raw = fixtures.page(1)
        raw.update(subtitle=previous['subtitle'],sellingModules=previous['sellingModules'],mustPreserve=None)
        raw['imagePrompt']=raw['imagePrompt'].replace('自然な一着','自然な / 一着')
        updated=robot.clean_page(raw,[1],state)
        self.assertIn('Headline: 自然な一着',updated['resolvedPrompt'])
        self.assertIn('Module: 丸い襟 — 自然な首まわり。',updated['resolvedPrompt'])
        self.assertEqual(updated['mustPreserve'],previous['mustPreserve'])
        self.assertNotIn('自然な / 一着',updated['resolvedPrompt'])

    def test_missing_copy_in_saved_plan_still_fails(self):
        state = self.plan(); state['blueprint']['pages'][0]['headline'] = ''
        with self.assertRaises(ValueError):robot.clean_page(fixtures.page(1), [1], state)

    def test_local_compiler_error_never_retries_the_ai_writer(self):
        state = self.plan()
        error = ValueError('实际提交提示词缺少已确认文案字段：headline')
        state['pageErrors'] = {'1': str(error)}
        self.assertIsNone(bridge.recover_checkpoint({}, state, 'write_page_prompts', [1], error))
        self.assertIn('local_compilation', failures.describe(error)['codes'])


class FullMainPanelReliabilityTests(fixtures.DesignRobotTests):
    def test_fifteen_page_plan_accept_signed_render_and_retry_chain(self):
        from sku_board import prompt_agent
        bound = bridge.create(self.store, self.actor, {
            'suiteKey': 'jp-landing-page-25', 'clientKey': 'complete-suite',
            'suiteBrief': '日本绿色圆领短袖，仅展示已观察的结构，不新增功能。',
            'mainCount': 10, 'detailCount': 5, 'size': '1500x2000',
            'referenceBindings': [{'index': 1, 'role': 'product'}]}, self.images)
        sid = bound['project']['sessionId']
        def director(settings, messages):
            context = __import__('json').loads(messages[1]['content'][0]['text'])
            if context['tool'] == 'analyze_images': result = fixtures.analysis()
            elif context['tool'] == 'plan_storyboard':
                result = fixtures.board(15)
                result['pages'] = [r for r in result['pages'] if r['page'] in context['pageNumbers']]
            else:
                pages = [fixtures.page(n) for n in context['pageNumbers']]
                for row in pages:
                    # Repeated prose can vary, but approved structured copy and
                    # original-reference constraints must reach every render.
                    row['imagePrompt'] = row['imagePrompt'].replace('自然な一着', '自然な / 一着')
                    if row['page'] % 2: row['mustPreserve'] = None
                    if row['page'] % 3 == 0: row['imagePrompt'] = ''
                result = {'pages': pages}
            return __import__('json').dumps(result, ensure_ascii=False), 1
        self.engine.invoke_ai_director_chat.side_effect = director
        for step in range(20):
            result = bridge.step(self.engine, self.store, self.actor, {
                'sessionId': sid, 'signature': bound['binding']['signature'], 'requestId': 'step-'+str(step)})
            self.assertFalse(result.get('error'), result.get('error'))
            if result['ready']: break
        self.assertTrue(result['ready'])
        self.assertEqual(len(result['suitePages']), 15)
        self.assertEqual(len([e for e in result['project']['events'] if e['tool']=='write_page_prompts']), 5)
        self.assertFalse(any(e['status']=='failed' for e in result['project']['events']))
        submissions = []
        def paid_boundary(mode, fields, actor, files):
            uploads = [(v.filename, v.file.read(), 'image/png') for v in files.values()]
            ticket = prompt_agent.verify_ticket(self.store, actor, fields, fields['prompt'], uploads)
            self.assertEqual(uploads[0][1], b'original-product-bytes')
            self.assertIn('Headline: 自然な一着', fields['prompt'])
            self.assertNotIn('自然な / 一着', fields['prompt'])
            submissions.append(ticket['page'])
            return {'ok': True, 'pending': True, 'jobId': 'AIJ-FIXTURE-'+str(ticket['page'])}
        self.engine.start_ai_image_job.side_effect = paid_boundary
        for row in result['suitePages']:
            query = {'sessionId': sid, 'page': row['page'], 'specHash': row['robotSpecHash'],
                     'requestId': 'render-'+str(row['page']), 'model': 'gpt-image-2.5-sunburst'}
            robot.accept(self.store, self.actor, query)
            first = robot.render(self.engine, self.store, self.actor, query)
            second = robot.render(self.engine, self.store, self.actor, query)
            self.assertEqual(first['jobId'], second['jobId'])
        self.assertEqual(submissions, list(range(1,16)))
        saved = robot.load(self.store, self.actor, sid)
        self.assertEqual(len(saved['renders']), 15)
        self.assertEqual(len(saved['accepted']), 15)
        self.assertTrue(all(r.get('jobId') for r in saved['renders'].values()))
