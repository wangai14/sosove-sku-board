"""JP25 page count is user-selectable between the carousel minimum and the 34-page layout."""
import unittest
from unittest.mock import patch

from sku_board import backend, jp25_workbench as wb

PRODUCT_PROMPT = "女士高腰阔腿裤，五个卖点"
FIVE_POINT_BRIEF = (
    "商品：女士高腰阔腿裤\n"
    "1. 高腰显腿长\n"
    "2. 垂坠感面料\n"
    "3. 通勤百搭\n"
    "4. 弹力舒适\n"
    "5. 易打理\n"
)
GENERIC_PROMPT = "不锈钢保温杯"
GENERIC_BRIEF = "保温杯，保温12小时，容量500ml"


def build(count, prompt=PRODUCT_PROMPT, brief=FIVE_POINT_BRIEF):
    return backend.build_ai_image_jp_product_landing_plan(prompt, brief, "1500x2000", count)


class PageCountRangeTests(unittest.TestCase):
    def test_requested_counts_inside_the_range_are_preserved(self):
        for count in backend.AI_IMAGE_JP25_COUNT_OPTIONS:
            self.assertEqual(
                backend.normalize_ai_image_suite_count(backend.AI_IMAGE_LANDING_SUITE_KEY, count),
                count,
            )

    def test_out_of_range_or_missing_counts_fall_back_to_the_default(self):
        for value in (None, "", 0, 5, 9, 35, 40, -3):
            self.assertEqual(
                backend.normalize_ai_image_suite_count(backend.AI_IMAGE_LANDING_SUITE_KEY, value),
                34,
                value,
            )

    def test_range_bounds_match_the_workbench_page_plan(self):
        low, high = backend.AI_IMAGE_JP25_COUNT_RANGE
        self.assertEqual(low, wb.MIN_PAGE_COUNT)
        self.assertEqual(high, wb.MAX_PAGE_COUNT)
        self.assertEqual(wb.MAX_PAGE_COUNT, len(wb.PAGE_PLAN))


class PlanSizeTests(unittest.TestCase):
    def test_plan_returns_exactly_the_requested_page_count(self):
        for count in backend.AI_IMAGE_JP25_COUNT_OPTIONS:
            pages = build(count)
            self.assertEqual(len(pages), count, count)
            self.assertEqual([page["page"] for page in pages], list(range(1, count + 1)), count)

    def test_generic_product_route_also_honours_the_requested_count(self):
        for count in (10, 25, 34):
            pages = build(count, GENERIC_PROMPT, GENERIC_BRIEF)
            self.assertEqual(len(pages), count, count)

    def test_thirty_four_has_its_own_route_not_a_cycled_twenty_five(self):
        default_pages = build(25)
        extended_pages = build(34)[:25]
        self.assertNotEqual(default_pages[0]['focusSlot'], extended_pages[0]['focusSlot'])
        self.assertEqual(default_pages[10]['section'], 'detail')
        self.assertEqual(extended_pages[10]['section'], 'main')

    def test_extension_pages_take_their_job_from_the_page_plan(self):
        pages = build(34)
        extension = pages[25:]
        self.assertEqual(len(extension), 9)
        self.assertEqual(
            [page["role"] for page in extension],
            [s['name'] for s in __import__('sku_board.jp34_slots', fromlist=['SLOTS']).SLOTS[25:]],
        )
        # Each extension page owns its own information job, not a copy of page 1-9.
        self.assertEqual(len({page.get("focusSlot") for page in extension}), 9)
        for page in extension:
            self.assertEqual(page["section"], "detail")
            self.assertTrue(page.get("sceneAngleDirective"))

    def test_shrinking_the_suite_keeps_the_opening_arc(self):
        # The curated frames are reused verbatim; only count-dependent directives
        # (page x of N, promotion placement) follow the requested size.
        full = build(25)
        short = build(10)
        for small, large in zip(short, full):
            self.assertEqual(small["page"], large["page"])
            self.assertEqual(small["role"], large["role"])
            self.assertEqual(small.get("focusSlot"), large.get("focusSlot"))
            self.assertEqual(small.get("scene"), large.get("scene"))
            self.assertEqual(small.get("pose"), large.get("pose"))
            self.assertEqual(small.get("focusTitle"), large.get("focusTitle"))
            self.assertEqual(small["suitePageCount"], 10)
            self.assertEqual(large["suitePageCount"], 25)


class WorkbenchAndContractTests(unittest.TestCase):
    def test_workbench_accepts_page_numbers_up_to_the_layout_limit(self):
        normalized = wb.normalize({"pages": {"34": {"headline": "最後の見出し"}}})
        self.assertIn("34", normalized["pages"])
        with self.assertRaises(ValueError):
            wb.normalize({"pages": {"35": {"headline": "範囲外"}}})

    def test_planning_brief_states_the_requested_scope(self):
        self.assertIn("all 12 pages are one carousel", wb.planning_brief("x", {}, page_count=12))
        self.assertIn("all 25 pages are one carousel", wb.planning_brief("x", {}))
        brief = wb.planning_brief("x", {}, page_count=12)
        self.assertIn('"page": 12', brief)
        self.assertNotIn('"page": 13', brief)

    def test_promotion_follows_the_last_two_pages_of_the_requested_size(self):
        for count in (10, 25, 34):
            self.assertTrue(
                wb.page_carousel_contract(
                    {"page": count - 1, "suitePageCount": count},
                    {"promotionEnabled": True},
                )["promotionAllowed"],
                count,
            )
            self.assertFalse(
                wb.page_carousel_contract(
                    {"page": 5, "suitePageCount": count},
                    {"promotionEnabled": True},
                )["promotionAllowed"],
                count,
            )

    def test_carousel_report_audits_only_the_requested_pages(self):
        for count in (10, 25, 34):
            report = wb.carousel_report(build(count))
            self.assertEqual(report["carouselPageNumbers"], list(range(1, count + 1)), count)
            self.assertEqual(len(report["narrativeArc"]), count, count)


class DirectorAuthoringTests(unittest.TestCase):
    def test_authoring_context_uses_the_real_page_count(self):
        pages = build(10)
        context = __import__("sku_board.jp25_continuous", fromlist=["_context"])._context(
            pages, {"productSummary": "exact product"},
        )
        messages = __import__("sku_board.jp25_continuous", fromlist=["messages"]).messages(context)
        self.assertIn("All 10 pages are one carousel", messages[0]["content"])
        self.assertNotIn("All 25 pages are one carousel", messages[0]["content"])


class PlanEndpointTests(unittest.TestCase):
    def setUp(self):
        for name in ("invoke_ai_director_chat", "invoke_ai_director_chat_once"):
            mock = patch.object(backend, name, side_effect=AssertionError(f"Unexpected external call: {name}"))
            mock.start()
            self.addCleanup(mock.stop)

    def test_local_rules_plan_reports_the_requested_size(self):
        for count in (10, 34):
            result = backend.plan_ai_image_suite(
                {
                    "suiteKey": backend.AI_IMAGE_LANDING_SUITE_KEY,
                    "prompt": PRODUCT_PROMPT,
                    "suiteBrief": FIVE_POINT_BRIEF,
                    "suiteCount": count,
                    "useDirector": False,
                },
                {"role": "admin", "name": "admin", "username": "admin"},
            )
            self.assertEqual(result["suiteCount"], count)
            self.assertEqual(len(result["suitePages"]), count)
            self.assertIn(f"{count}图", result["suiteLabel"])
            self.assertEqual(
                len(result["director"]["carouselContract"]["carouselPageNumbers"]),
                count,
            )


if __name__ == "__main__":
    unittest.main()
