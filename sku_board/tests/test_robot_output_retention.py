import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from sku_board import backend, design_robot
from sku_board.visual_agents.store import Store


class RobotOutputRetentionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store = Store(self.root)
        self.uploads = self.root / 'uploads'
        self.uploads.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def old_file(self, name):
        path = self.uploads / name
        path.write_bytes(b'png')
        os.utime(path, (time.time() - 10 * 86400,) * 2)
        return path

    def prune(self):
        with patch.object(backend, 'DATA_DIR', self.root), patch.object(backend, 'AD_LAUNCH_UPLOAD_DIR', self.uploads), \
                patch.object(backend, 'AI_IMAGE_THUMBNAIL_DIR', self.root / 'thumbs'), \
                patch.object(backend, 'load_board', return_value={'adLaunches': []}), \
                patch('sku_board.cod_prompt_assets.protected_legacy_material_ids', return_value=set()), \
                patch.object(backend, '_AI_IMAGE_OUTPUT_LAST_CLEANUP_TS', 0), \
                patch.dict(os.environ, {'AI_IMAGE_OUTPUT_TTL_SECONDS': '86400'}):
            return backend.prune_ai_image_output_files(force=True)

    def test_images_shown_by_a_robot_project_survive_cleanup(self):
        state = {'sessionId': 'VR-' + 'a' * 24, 'renders': {'r1': {'page': 1, 'resultSnapshot': {
            'materials': [{'id': 'AI-0123456789', 'previewUrl': '/api/sku-board/ai-image-output/AI-0123456789'}]}}}}
        self.store.put('owner', design_robot.KIND, state['sessionId'], state)
        kept, gone = self.old_file('AI-0123456789.png'), self.old_file('AI-9876543210.png')
        self.assertEqual(design_robot.protected_material_ids(self.store), {'AI-0123456789'})
        result = self.prune()
        self.assertTrue(kept.exists())
        self.assertFalse(gone.exists())
        self.assertEqual(result['removed'], 1)

    def test_unreadable_robot_project_postpones_cleanup(self):
        with self.store.db() as db:
            db.execute('INSERT INTO artifacts VALUES (?,?,?,?,?)', ('owner', design_robot.KIND, 'VR-bad', '{broken', time.time()))
        old = self.old_file('AI-1111111111.png')
        self.assertEqual(self.prune(), {'removed': 0, 'bytes': 0})
        self.assertTrue(old.exists())


if __name__ == '__main__':
    unittest.main()
