"""Known failed pools must never be reintroduced by the scheduler fallback."""
import unittest
from unittest.mock import patch
from sku_board import backend


class NodeReadinessTests(unittest.TestCase):
    def test_all_known_failed_nodes_stop_before_assigning_pages(self):
        with patch.dict(backend._AI_IMAGE_NODE_RUNTIME_STATS, {}, clear=True):
            backend.record_ai_image_node_health({'id':'gateway','status':'error','httpStatus':530})
            backend.record_ai_image_node_health({'id':'empty','status':'error','accountPoolTotal':15,'accountPoolReady':0})
            with self.assertRaisesRegex(ValueError, 'IMAGE_NODES_UNAVAILABLE'):
                backend.reserve_ai_image_generation_nodes([{'id':'gateway'},{'id':'empty'}],list(range(15)))
            self.assertEqual(backend.ai_image_node_runtime_stats('gateway')['inFlight'],0)

    def test_live_cooldown_fallback_does_not_select_known_gateway_failure(self):
        with patch.dict(backend._AI_IMAGE_NODE_RUNTIME_STATS, {}, clear=True):
            backend.record_ai_image_node_health({'id':'bad','status':'error','httpStatus':530})
            backend.record_ai_image_node_health({'id':'good','status':'ok','accountPoolTotal':4,'accountPoolReady':2})
            backend._AI_IMAGE_NODE_RUNTIME_STATS['good']['cooldownUntilTs']=10**12
            assignments,_=backend.reserve_ai_image_generation_nodes([{'id':'bad'},{'id':'good'}],[0,1,2])
            self.assertEqual(assignments,[1,1,1])
