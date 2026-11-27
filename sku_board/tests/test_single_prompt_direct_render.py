from contextlib import ExitStack
from io import BytesIO
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image
from sku_board import backend


class SinglePromptDirectRenderTests(unittest.TestCase):
    def test_disabled_director_preserves_exact_text_and_reference_requests(self):
        png = BytesIO()
        Image.new('RGB', (8, 8), 'white').save(png, 'PNG')
        source = 'Create a Japanese product image.\n\nExact copy: 「暮らしに寄り添う」'
        for use_director in (False, 'false', True, None):
            for reference in (False, True):
                with self.subTest(use_director=use_director, reference=reference), ExitStack() as stack:
                    stack.enter_context(patch.object(backend, 'shared_ai_director_open_prompts_enabled', return_value=True))
                    rewrite = stack.enter_context(patch.object(backend, 'enhance_single_ai_image_prompt_with_open_prompts',
                        side_effect=lambda prompt, *args: (prompt + '\nEXTRA DIRECTOR PASS', {'used': True})))
                    stack.enter_context(patch.object(backend, 'chatgpt2api_image_tasks_enabled', return_value=True))
                    transport = stack.enter_context(patch.object(backend, 'generate_ai_image_tasks_with_transient_retry', return_value=[(png.getvalue(), 'image/png')]))
                    stack.enter_context(patch.object(backend, 'save_ai_image_outputs', return_value=([{'id': 'fixture'}], ['/fixture.png'])))
                    payload = {'prompt': source, 'model': 'gpt-image-2.5-sunburst', 'size': '1500x2000',
                        'quality': 'high', 'count': 1, 'templateKey': 'main',
                        'referenceBindings': json.dumps([{'index': 1, 'role': 'person'}])}
                    if use_director is not None:
                        payload['useDirector'] = use_director
                    actor = {'username': 'direct-render-test', 'role': 'admin'}
                    if reference:
                        upload = SimpleNamespace(filename='person.png', file=BytesIO(png.getvalue()))
                        backend.generate_ad_launch_ai_image_edit(payload, {'reference0': upload}, actor)
                    else:
                        backend.generate_ad_launch_ai_image(payload, actor)
                    enabled = use_director in (True, None)
                    self.assertEqual(rewrite.called, enabled)
                    self.assertEqual(transport.call_args.kwargs['prompt'], source + ('\nEXTRA DIRECTOR PASS' if enabled else ''))
                    self.assertEqual(transport.call_args.kwargs['count'], 1)


if __name__ == '__main__':
    unittest.main()
