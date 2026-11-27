import unittest

from sku_board import jp25_workbench as wb


class CarouselContractTests(unittest.TestCase):
    def test_normalize_preserves_structured_page_contract_and_promotion_provenance(self):
        value = wb.normalize({
            "promotionEnabled": True,
            "promotionCopy": "期間限定 10%OFF",
            "promotionSource": "运营活动单 JP-2026-10",
            "pages": {"1": {"role": "Hook", "painPoint": "早晨换装犹豫", "visualEvidence": "左右同一人物对比",
                             "quantifiedData": "10分", "dataProvenance": "user", "productTruthMode": "product",
                             "comparisonType": "beforeAfter", "beforeState": "衣物散乱", "afterState": "一件出门"}},
        })
        self.assertTrue(value["promotionEnabled"])
        self.assertEqual(value["pages"]["1"]["dataProvenance"], "user")
        self.assertEqual(wb.page_carousel_contract({"page": 1}, value)["role"], "Hook")

    def test_normalize_accepts_the_full_copy_layer_fields(self):
        value = wb.normalize({"pages": {"12": {
            "subtitle": "朝の10分を味方に",
            "sellingPointModules": "速乾 | 洗って2時間で乾く | 水滴アイコン\n軽量 | 片手で持てる重さ | 羽根アイコン",
            "promotionBadge": "期間限定 20%OFF",
        }}})
        page = value["pages"]["12"]
        self.assertEqual(page["subtitle"], "朝の10分を味方に")
        self.assertIn("速乾", page["sellingPointModules"])
        self.assertEqual(page["promotionBadge"], "期間限定 20%OFF")

    def test_report_rejects_unproven_data_and_cta(self):
        settings = {"promotionEnabled": True, "promotionCopy": "立即购买 9折", "promotionSource": "活动单"}
        pages = [{"page": 1, "sourcePointIndex": 1, "carouselPlan": {"role": "Hook", "painPoint": "痛点",
                 "visualEvidence": "对比", "quantifiedData": "100%", "dataProvenance": "unsupported"}},
                 {"page": 2, "sourcePointIndex": 2, "carouselPlan": {"productTruthMode": "product"}}]
        report = wb.carousel_report(pages, settings)
        self.assertFalse(report["ready"])
        self.assertFalse(report["checks"]["quantifiedData"]["pass"])
        self.assertFalse(report["checks"]["cta"]["pass"])

    def test_default_contract_does_not_enable_fake_promotion(self):
        page = wb.page_carousel_contract({"page": 10}, {})
        self.assertEqual(page["role"], "Trust")
        self.assertFalse(page["promotionAllowed"])

    def test_every_page_carries_a_role(self):
        roles = {wb.default_carousel_contract(n)["role"] for n in range(1, 26)}
        self.assertTrue(roles <= set(wb.ROLES))
        self.assertEqual(wb.default_carousel_contract(11)["role"], "Prove")
        self.assertEqual(wb.default_carousel_contract(25)["role"], "Trust")
        # Pages 11-25 are no longer one undifferentiated Enrich bucket.
        self.assertGreater(len({wb.default_carousel_contract(n)["role"] for n in range(11, 26)}), 1)

    def test_promotion_belongs_to_the_last_one_or_two_pages(self):
        settings = {"promotionEnabled": True, "promotionCopy": "期間限定 10%OFF", "promotionSource": "campaign-1"}
        self.assertTrue(wb.page_carousel_contract({"page": 24}, settings)["promotionAllowed"])
        self.assertTrue(wb.page_carousel_contract({"page": 25}, settings)["promotionAllowed"])
        # The closing pages carry the offer as a badge; the narrative role is unchanged.
        self.assertEqual(wb.page_carousel_contract({"page": 25}, settings)["role"], "Trust")
        self.assertFalse(wb.page_carousel_contract({"page": 9}, settings)["promotionAllowed"])
        self.assertFalse(wb.page_carousel_contract({"page": 10}, settings)["promotionAllowed"])

    def test_saved_contract_cannot_move_the_offer_into_the_carousel_head(self):
        settings = {"promotionEnabled": True, "promotionCopy": "期間限定 10%OFF", "promotionSource": "campaign-1"}
        page = {"page": 3, "carouselPlan": {"role": "Promotion", "promotionAllowed": True}}
        contract = wb.page_carousel_contract(page, settings)
        self.assertFalse(contract["promotionAllowed"])

    def test_carousel_report_covers_all_twenty_five_pages(self):
        settings = {"productName": "大人のワンピース"}
        pages = [
            {"page": 1, "sourcePointIndex": 1, "headline": "朝の支度", "carouselPlan": {
                "role": "Hook", "painPoint": "朝の支度が遅い", "visualEvidence": "Before/After",
                "supportingInfo": "時短", "quantifiedData": "10分", "dataProvenance": "user",
                "comparisonType": "beforeAfter", "beforeState": "迷う", "afterState": "一件で完了",
                "productTruthMode": "product", "productNameVisible": True,
            }},
            *[{"page": n, "sourcePointIndex": n, "headline": "商品名", "carouselPlan": {
                "visualEvidence": "商品", "supportingInfo": "補足", "productNameVisible": n <= 3,
                "quantifiedData": "5cm" if n == 2 else "", "dataProvenance": "visible" if n == 2 else "",
                "sceneMatrix": "通勤\n休日\n旅行" if n == 4 else "", "productTruthMode": "product",
            }} for n in range(2, 26)],
        ]
        report = wb.carousel_report(pages, settings)
        self.assertEqual(report["carouselPageNumbers"], list(range(1, 26)))
        self.assertEqual(report["productNameVisiblePages"], 3)
        self.assertTrue(report["checks"]["productName"]["pass"])
        self.assertTrue(report["checks"]["informationLayers"]["pass"])

    def test_report_names_the_pages_missing_a_copy_layer(self):
        pages = [{"page": 1, "headline": "見出し", "carouselPlan": {"supportingInfo": "補足"}},
                 {"page": 12, "headline": "見出し", "carouselPlan": {"visualEvidence": "商品"}}]
        report = wb.carousel_report(pages, {})
        self.assertFalse(report["checks"]["informationLayers"]["pass"])
        self.assertEqual(report["missingLayerPages"], [12])

    def test_report_names_pages_with_an_unbound_effect(self):
        pages = [{"page": 6, "carouselPlan": {"effectType": "冷気の筋"}},
                 {"page": 7, "carouselPlan": {"effectType": "冷気の筋", "effectTarget": "速乾",
                                              "physicalAnchor": "袖口のメッシュ"}}]
        report = wb.carousel_report(pages, {})
        self.assertFalse(report["checks"]["effectsBound"]["pass"])
        self.assertEqual(report["unboundEffectPages"], [6])

    def test_narrative_plan_maps_every_page_to_a_role(self):
        pages = [{"page": n} for n in range(1, 26)]
        plan = wb.narrative_plan(pages, {"promotionEnabled": True})
        self.assertEqual(len(plan["arc"]), 25)
        self.assertEqual(plan["promotionPages"], [24, 25])
        self.assertEqual(plan["roleCounts"]["Hook"], 1)


class ContractPromptBlockTests(unittest.TestCase):
    def test_block_renders_copy_layers_effect_binding_and_data_provenance(self):
        page = {"page": 6, "headline": "朝の10分を味方に"}
        contract = wb.default_carousel_contract(6, False)
        contract.update({
            "coreSellingPoint": "洗って2時間で乾く速乾性",
            "subtitle": "梅雨の部屋干しでも",
            "sellingPointModules": "速乾 | 2時間で乾く | 水滴アイコン",
            "supportingInfo": "部屋干しでも生乾き臭が出にくい",
            "quantifiedData": "2時間", "dataProvenance": "user",
            "effectType": "空気の流れ", "effectTarget": "速乾性",
            "physicalAnchor": "袖口のメッシュ部分", "effectIntensity": "moderate",
        })
        block = wb.contract_prompt_block(page, contract)
        self.assertIn("page 6 / Prove", block)
        self.assertIn("洗って2時間で乾く速乾性", block)
        self.assertIn("headline 「朝の10分を味方に」", block)
        self.assertIn("subtitle 「梅雨の部屋干しでも」", block)
        self.assertIn("with the supporting line 「2時間で乾く」", block)
        self.assertIn("and a 水滴アイコン icon", block)
        self.assertIn("never printed as text", block)
        self.assertIn("2時間 (supplied by the client)", block)
        self.assertIn("袖口のメッシュ部分", block)
        self.assertIn("intensity moderate", block)

    def test_block_refuses_to_print_unsupported_numbers(self):
        contract = wb.default_carousel_contract(9, False)
        contract.update({"quantifiedData": "満足度98%", "dataProvenance": "inferred"})
        block = wb.contract_prompt_block({"page": 9}, contract)
        self.assertIn("unsupported — omit this number", block)

    def test_text_free_page_gets_no_lettering_instruction(self):
        contract = wb.default_carousel_contract(20, False)
        contract.update({"headline": "見出し", "subtitle": "補足", "supportingInfo": "説明"})
        block = wb.contract_prompt_block({"page": 20}, contract, text_free=True)
        self.assertIn("text-free", block)
        self.assertNotIn("headline 「", block)
        self.assertNotIn("subtitle 「", block)

    def test_promotion_block_forbids_buttons_and_cta_wording(self):
        contract = wb.default_carousel_contract(25, True)
        contract.update({"promotionBadge": "期間限定 20%OFF"})
        block = wb.contract_prompt_block({"page": 25}, contract)
        self.assertIn("期間限定 20%OFF", block)
        self.assertIn("No rectangular button shape", block)
        self.assertIn("call-to-action", block)

    def test_supplied_offer_wording_reaches_the_closing_page_verbatim(self):
        settings = {"promotionEnabled": True, "promotionCopy": "期間限定 20%OFF", "promotionSource": "campaign-1"}
        closing = wb.page_carousel_contract({"page": 25}, settings)
        self.assertEqual(closing["promotionBadge"], "期間限定 20%OFF")
        self.assertIn("「期間限定 20%OFF」", wb.contract_prompt_block({"page": 25}, closing))
        # The offer must not leak into the carousel head.
        self.assertEqual(wb.page_carousel_contract({"page": 9}, settings)["promotionBadge"], "")

    def test_block_stays_within_budget(self):
        contract = wb.default_carousel_contract(3, False)
        contract.update({key: "長" * 400 for key in (
            "coreSellingPoint", "painPoint", "solvedState", "visualEvidence",
            "supportingInfo", "sellingPointModules", "quantifiedData", "trustElement",
            "effectType", "effectTarget", "physicalAnchor", "beforeState", "afterState", "sceneMatrix")})
        block = wb.contract_prompt_block({"page": 3}, contract)
        self.assertLessEqual(len(block), 1500)

    def test_empty_contract_renders_nothing(self):
        self.assertEqual(wb.contract_prompt_block({"page": 4}, {}), "")


class SinglePointTests(unittest.TestCase):
    def page(self, number, point, evidence="", title=""):
        return {"page": number, "title": title or f"第{number}页",
                "carouselPlan": {"coreSellingPoint": point, "visualEvidence": evidence}}

    def test_a_page_without_a_point_fails(self):
        report = wb.carousel_report([self.page(1, ""), self.page(2, "速乾")], {})
        self.assertFalse(report["checks"]["singlePoint"]["pass"])
        self.assertEqual(report["missingPointPages"], [1])

    def test_a_page_stacking_two_claims_fails(self):
        report = wb.carousel_report([self.page(1, "速乾・軽量・防臭")], {})
        self.assertFalse(report["checks"]["singlePoint"]["pass"])
        self.assertEqual(report["multiPointPages"], [1])

    def test_two_pages_with_the_same_point_and_evidence_are_duplicates(self):
        report = wb.carousel_report([self.page(3, "速乾", "袖口のメッシュ"),
                                     self.page(7, "速乾", "袖口のメッシュ")], {})
        self.assertFalse(report["checks"]["distinctPages"]["pass"])
        self.assertEqual(report["duplicatePagePairs"], [[3, 7]])

    def test_duplicate_titles_are_duplicates(self):
        report = wb.carousel_report([self.page(2, "速乾", "袖口", title="面料展示图"),
                                     self.page(9, "軽量", "肩", title="面料展示图")], {})
        self.assertFalse(report["checks"]["distinctPages"]["pass"])

    def test_the_same_point_with_different_evidence_is_allowed(self):
        report = wb.carousel_report([self.page(11, "通気性", "背中のメッシュ拡大"),
                                     self.page(12, "通気性", "脇の縫い目と通気孔")], {})
        self.assertTrue(report["checks"]["distinctPages"]["pass"])
        self.assertTrue(report["checks"]["singlePoint"]["pass"])


class CreativeBriefTests(unittest.TestCase):
    """Steps 1-3 of the suite spec become one artifact that page prompts obey."""

    def brief(self, **overrides):
        value = {
            "visualAnalysis": "白い琺瑯のケトル。マットな質感とアーチ型の取っ手。",
            "visualDetails": ["白い琺瑯のマットな質感", "アーチ型の取っ手の太さ", "細い注ぎ口",
                              "底面の滑り止めリング", "寸胴なシルエット"],
            "sellingPoints": [
                {"source": "握りやすい持ち手", "scene": "朝6時の台所で片手で湯を注ぐ",
                 "metaphor": "湯気が注ぎ口から細く立ち上る", "pages": [1, 2], "role": "Prove"},
                {"source": "1.2Lの容量", "scene": "4人家族の朝食卓に並ぶ",
                 "metaphor": "水面が注ぎ口の内側で安定する", "pages": [3], "role": "Enrich"},
            ],
            "narrative": "静かな朝の光から始まり、注ぐ動作で確信を作る。",
            "palette": {"primary": "#F5F1E8", "secondary": "#8C8577", "accent": "#B4672F"},
            "typeRules": "明朝体の見出し、補助は太めのゴシック",
        }
        value.update(overrides)
        return value

    def test_brief_keeps_the_three_planning_steps_and_the_assignment(self):
        brief = wb.normalize_brief(self.brief(), [1, 2, 3])
        self.assertEqual(brief["version"], wb.BRIEF_VERSION)
        self.assertEqual(len(brief["visualDetails"]), 5)
        self.assertEqual(brief["sellingPoints"][0]["pages"], [1, 2])
        self.assertEqual(brief["palette"]["accent"], "#B4672F")

    def test_brief_drops_pages_outside_the_suite(self):
        brief = wb.normalize_brief(self.brief(), [1, 2])
        self.assertEqual(brief["sellingPoints"][1]["pages"], [])

    def test_brief_rejects_analysis_without_enough_concrete_details(self):
        with self.assertRaises(ValueError):
            wb.normalize_brief(self.brief(visualDetails=["白い"]))
        with self.assertRaises(ValueError):
            wb.normalize_brief(self.brief(visualAnalysis=""))

    def test_brief_rejects_rows_missing_scene_or_metaphor(self):
        with self.assertRaises(ValueError):
            wb.normalize_brief(self.brief(sellingPoints=[
                {"source": "握りやすい持ち手", "scene": "", "metaphor": "", "pages": [1]}]))

    def test_brief_report_names_unassigned_selling_points(self):
        report = wb.brief_report(wb.normalize_brief(self.brief(), [1, 2]))
        self.assertFalse(report["ready"])
        self.assertTrue(report["checks"]["visualDetails"]["pass"])
        self.assertFalse(report["checks"]["sellingPointsAssigned"]["pass"])
        self.assertEqual(report["unassigned"], ["1.2Lの容量"])

    def test_brief_report_passes_a_complete_brief(self):
        report = wb.brief_report(wb.normalize_brief(self.brief(), [1, 2, 3]))
        self.assertTrue(report["ready"], report)

    def test_brief_allows_two_points_on_one_page_and_flags_three(self):
        # The suite spec caps a page at two core selling points, so two rows on
        # one page are legal and only the third stacked claim is a failure.
        two = wb.normalize_brief(self.brief(sellingPoints=[
            {"source": "速乾", "scene": "梅雨の部屋干し", "metaphor": "袖口から空気が抜ける", "pages": [1, 2], "role": "Prove"},
            {"source": "軽量", "scene": "片手で持ち上げる", "metaphor": "肩の布が浮く", "pages": [2], "role": "Prove"},
        ]), [1, 2, 3])
        self.assertTrue(wb.brief_report(two)["checks"]["onePointPerPage"]["pass"])
        three = wb.normalize_brief(self.brief(sellingPoints=[
            {"source": "速乾", "scene": "梅雨の部屋干し", "metaphor": "袖口から空気が抜ける", "pages": [2], "role": "Prove"},
            {"source": "軽量", "scene": "片手で持ち上げる", "metaphor": "肩の布が浮く", "pages": [2], "role": "Prove"},
            {"source": "静音", "scene": "深夜の洗濯", "metaphor": "洗濯槽の音が消える", "pages": [2], "role": "Prove"},
        ]), [1, 2, 3])
        report = wb.brief_report(three)
        self.assertFalse(report["checks"]["onePointPerPage"]["pass"])
        self.assertEqual(report["sharedPages"], [2])

    def test_brief_requires_the_full_visual_detail_set(self):
        brief = self.brief(visualDetails=["白い琺瑯のマットな質感", "アーチ型の取っ手の太さ", "細い注ぎ口"])
        with self.assertRaisesRegex(ValueError, "视觉细节"):
            wb.normalize_brief(brief, [1, 2, 3])

    def test_page_block_carries_only_this_page_selling_point(self):
        brief = wb.normalize_brief(self.brief(), [1, 2, 3])
        block = wb.brief_prompt_block(3, brief)
        self.assertIn("page 3", block)
        self.assertIn("1.2Lの容量", block)
        self.assertNotIn("握りやすい持ち手", block)
        self.assertIn("#B4672F", block)

    def test_page_block_is_empty_without_a_brief(self):
        self.assertEqual(wb.brief_prompt_block(1, {}), "")


if __name__ == "__main__":
    unittest.main()
