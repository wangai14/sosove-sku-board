"""Reference-only uploads must not become the target garment in JP25."""
from copy import deepcopy
import json
import base64
import unittest
from unittest.mock import Mock, patch

from sku_board import backend, jp25_workbench as wb
from sku_board.tests import test_jp25_prompt_contract_regressions as fixtures
from sku_board.tests.test_jp25_workbench import image, upload


SETTINGS = {"referenceMode": "textDesign"}
TARGET_PROMPT = "[Product] White V-neck jumpsuit specified by the user"
BRIEF = fixtures.Jp25PromptContractRegressionTests.five_point_brief() + "\n白色V领连体裤；参考图只看版式和人物。"


class TextDesignTests(unittest.TestCase):
    def setUp(self):
        for target in ("requests.sessions.Session.request", "urllib.request.urlopen"):
            self.enterContext(patch(target, side_effect=AssertionError("No live network")))
        self.enterContext(patch.object(backend, "invoke_ai_director_chat", side_effect=AssertionError("No live model")))

    def pages(self):
        f = fixtures.Jp25PromptContractRegressionTests
        pages = f.attach_remote_layers(backend.build_ai_image_suite_plan(wb.planning_brief(TARGET_PROMPT, SETTINGS), BRIEF, "1500x2000"))
        for page in pages:
            page["jp25ReferenceMode"] = "textDesign"
            page["productTruthSummary"] = "White V-neck jumpsuit specified by the user"
            page.setdefault("companyCreativeLogic", {})["referenceProductEvidence"] = ["Grey standalone trousers"]
        return pages

    def fields(self, pages):
        return {"prompt": TARGET_PROMPT, "suiteBrief": BRIEF,
                "mode": "edit", "model": "gpt-image-2.5-sunburst", "size": "1500x2000", "count": "1", "quality": "high",
                "suiteKey": backend.AI_IMAGE_LANDING_SUITE_KEY, "suitePlan": json.dumps(pages), "suitePageIndexes": "[1]",
                "referenceBindings": '[{"role":"product"},{"role":"person"}]', "jp25Workbench": json.dumps(SETTINGS)}

    def test_reference_mode_is_saved_and_changes_the_planner_cache(self):
        self.assertEqual(wb.normalize(SETTINGS), SETTINGS)
        with patch.object(backend, "load_ai_director_settings", return_value={"model":"fixture"}):
            payload = {"prompt":"White jumpsuit", "suiteBrief":"参考版式"}
            self.assertNotEqual(backend.ai_image_jp25_plan_singleflight_key(payload,[],[]),
                                backend.ai_image_jp25_plan_singleflight_key({**payload,"jp25Workbench":SETTINGS},[],[]))

    def test_analysis_uses_text_as_product_authority(self):
        prompt = wb.planning_brief("[Product] uploaded images are exact product sources", SETTINGS)
        messages = backend.build_ai_director_jp25_compact_analysis_messages(self.pages(), prompt,
            "白色V领连体裤", None, False, 2)
        text = json.dumps(messages, ensure_ascii=False)
        self.assertIn("TEXT-DESIGNED PRODUCT", text)
        self.assertIn("style and person references only", text)

    def test_planning_converts_reference_roles_and_records_the_chosen_mode(self):
        bindings = [{"index":1,"role":"product"},{"index":2,"role":"person"}]
        original=deepcopy(bindings)
        def director(pages,*args,**kwargs):
            self.assertEqual([b["role"] for b in kwargs["reference_bindings"]],["layout","person"])
            return fixtures.Jp25PromptContractRegressionTests.attach_remote_layers(pages), {"source":"model","status":"ok"}
        with patch.object(backend,"shared_ai_director_enabled",return_value=True), patch.object(
            backend,"refine_ai_image_suite_plan_with_director",side_effect=director):
            result=backend.plan_ai_image_suite({"prompt":TARGET_PROMPT,"suiteBrief":BRIEF,"suiteKey":backend.AI_IMAGE_LANDING_SUITE_KEY,
                "jp25Workbench":SETTINGS,"useDirector":True},{"role":"admin"},reference_images=[("grey.png",image(),"image/png"),("person.png",image(),"image/png")],reference_bindings=bindings)
        self.assertTrue(all(p["jp25ReferenceMode"]=="textDesign" for p in result["suitePages"]))
        self.assertEqual(bindings,original)

    def test_role_specific_headline_is_used_without_replacing_original_source_meaning(self):
        page=self.pages()[6]
        page["sourcePointIndex"]=5
        page["textPolicy"]="requested"
        page["sourcePointVerbatim"]="着回し自在。ジャケットの有無で仕事と休日に対応する。"
        page["visualEnhancement"]["localizedHeadline"]="もう迷わない。"
        page["visualEnhancement"]["companyPromptLayers"]["layoutAndCopy"]='Headline "もう迷わない。" above the before/after scene.'
        source=page["sourcePointVerbatim"]
        effective=wb.effective_page(page,SETTINGS)
        self.assertEqual(effective["headline"],"もう迷わない。")
        self.assertEqual(effective["sourcePointVerbatim"],source)
        prompt=backend.ai_image_jp_company_remote_authored_execution_prompt(effective,TARGET_PROMPT,25,BRIEF)
        self.assertIn("Use the supplied Japanese headline exactly: 「もう迷わない。」",prompt)

    def test_real_dispatch_keeps_person_reference_but_does_not_lock_grey_trousers(self):
        pages = self.pages()
        original = deepcopy(pages)
        with patch.object(backend,"chatgpt2api_image_tasks_enabled",return_value=True), patch.object(backend,
            "generate_images_via_chatgpt2api_tasks",return_value={"outputs":[{"index":0,"image":(image(),"image/png")}],"errors":[],"pending":[],"taskIds":[],"timedOut":False}) as provider, patch.object(
            backend,"save_ai_image_outputs",return_value=([{"id":"fixture","name":"fixture.png"}],["preview"])), patch.object(
            backend,"ai_image_programmatic_typography_enabled",return_value=False):
            files={"reference0":upload(image()),"reference1":upload(image())}
            files["reference0"].filename="grey-trousers.png"
            files["reference1"].filename="person.png"
            backend.generate_ad_launch_ai_image_edit(self.fields(pages),files,{"role":"admin"})
        submitted=provider.call_args.kwargs["prompts"][0]
        self.assertIn("TEXT-DESIGNED PRODUCT",submitted)
        self.assertIn("White V-neck jumpsuit",submitted)
        self.assertNotIn("Grey standalone trousers",submitted)
        self.assertNotIn("exact product/variant anchor",submitted)
        routed=provider.call_args.kwargs["reference_images_by_page"][0]
        self.assertEqual([r[0] for r in routed],["person.png", "grey-trousers.png"])
        self.assertIn("composition and photographic craft only", submitted)
        self.assertEqual(pages,original)

    def test_no_human_dispatch_excludes_identity_and_keeps_only_layout(self):
        pages = self.pages()
        pages[0]["hasHuman"] = False
        with patch.object(backend,"chatgpt2api_image_tasks_enabled",return_value=True), patch.object(backend,
            "generate_images_via_chatgpt2api_tasks",return_value={"outputs":[{"index":0,"image":(image(),"image/png")}],"errors":[],"pending":[],"taskIds":[],"timedOut":False}) as provider, patch.object(
            backend,"save_ai_image_outputs",return_value=([{"id":"fixture","name":"fixture.png"}],["preview"])), patch.object(
            backend,"ai_image_programmatic_typography_enabled",return_value=False):
            files={"reference0":upload(image()),"reference1":upload(image())}
            files["reference0"].filename="grey-trousers.png"
            files["reference1"].filename="person.png"
            result = backend.generate_ad_launch_ai_image_edit(self.fields(pages),files,{"role":"admin"})
        self.assertEqual([r[0] for r in provider.call_args.kwargs["reference_images_by_page"][0]], ["grey-trousers.png"])
        self.assertEqual(result["materials"][0]["referenceCount"],1)

    def test_only_identity_upload_cannot_leak_into_product_only_dispatch(self):
        pages = self.pages()
        pages[0]["hasHuman"] = False
        fields = {**self.fields(pages), "referenceBindings": '[{"role":"person"}]'}
        for files in ({"reference0":upload(image())}, {}):
            with self.subTest(uploads=len(files)), patch.object(backend,"chatgpt2api_image_tasks_enabled",return_value=True), patch.object(backend,
                "generate_images_via_chatgpt2api_tasks",return_value={"outputs":[{"index":0,"image":(image(),"image/png")}],"errors":[],"pending":[],"taskIds":[],"timedOut":False}) as provider, patch.object(
                backend,"save_ai_image_outputs",return_value=([{"id":"fixture","name":"fixture.png"}],["preview"])), patch.object(
                backend,"ai_image_programmatic_typography_enabled",return_value=False):
                result=backend.generate_ad_launch_ai_image_edit(fields,files,{"role":"admin"})
            self.assertEqual(len(provider.call_args.kwargs["reference_images_by_page"][0]),0)
            self.assertEqual(result["materials"][0]["referenceCount"],0)

    def test_text_design_prefers_matching_style_keywords_and_keeps_budget(self):
        images=[(f"{n}.png",b"image","image/png") for n in range(1,5)]
        bindings=[{"index":1,"role":"layout"},{"index":2,"role":"person"},
                  {"index":3,"role":"styleSet"},{"index":4,"role":"scene","keywords":"cafe"}]
        page={"jp25ReferenceMode":"textDesign","hasHuman":True,"scene":"cafe lifestyle"}
        self.assertEqual(backend.ai_image_jp25_page_reference_indexes(page,images,bindings),[2,4])
        self.assertEqual(backend.ai_image_jp25_page_reference_indexes(page,images,bindings,max_images=1),[2])

    def test_sync_fallback_uses_generation_endpoint_for_a_page_without_bitmaps(self):
        pages=self.pages()
        pages[0]["hasHuman"]=False
        response=Mock(ok=True,status_code=200,content=b'{}')
        response.json.return_value={"data":[{"b64_json":base64.b64encode(image()).decode()}]}
        with patch.object(backend,"chatgpt2api_image_tasks_enabled",return_value=False), patch.object(
            backend,"chatgpt2api_sync_image_node",return_value={"baseUrl":"https://fixture.invalid/v1","authKey":"fixture"}), patch(
            "requests.post",return_value=response) as post, patch.object(backend,"save_ai_image_outputs",
            return_value=([{"id":"fixture","name":"fixture.png"}],["preview"])), patch.object(
            backend,"ai_image_programmatic_typography_enabled",return_value=False):
            backend.generate_ad_launch_ai_image_edit(self.fields(pages),{}, {"role":"admin"})
        self.assertEqual(post.call_args.args[0],"https://fixture.invalid/v1/images/generations")
        self.assertIn("json",post.call_args.kwargs)
        self.assertNotIn("files",post.call_args.kwargs)

    def test_current_render_contract_material_is_labelled_remote_seven_layer(self):
        pages=self.pages()
        pages[0]["jp25RenderContractVersion"]="jp25-render-v1"
        pages[0]["visualEnhancement"]["approvedCopy"]={"headline":"すっきり着こなす","labels":[]}
        pages[0]["visualEnhancement"]["companyPromptLayers"]={
            key: 'Photograph a white V-neck jumpsuit.' for key in backend.AI_IMAGE_JP_COMPANY_PROMPT_LAYER_FIELDS}
        pages[0]["visualEnhancement"]["companyPromptLayers"]["layoutAndCopy"]='Headline "すっきり着こなす" above the image.'
        with patch.object(backend,"chatgpt2api_image_tasks_enabled",return_value=True), patch.object(backend,
            "generate_images_via_chatgpt2api_tasks",return_value={"outputs":[{"index":0,"image":(image(),"image/png")}],"errors":[],"pending":[],"taskIds":[],"timedOut":False}), patch.object(
            backend,"save_ai_image_outputs",return_value=([{"id":"fixture","name":"fixture.png"}],["preview"])), patch.object(
            backend,"ai_image_programmatic_typography_enabled",return_value=False):
            result=backend.generate_ad_launch_ai_image_edit(self.fields(pages),{"reference0":upload(image()),"reference1":upload(image())},{"role":"admin"})
        self.assertEqual(result["materials"][0]["promptSource"],"remote-seven-layer")
        self.assertTrue(result["materials"][0]["companyPromptPage"])

    def test_switching_reference_purpose_rejects_old_plan_before_paid_dispatch(self):
        pages=self.pages()
        for page in pages: page.pop("jp25ReferenceMode")
        with self.assertRaisesRegex(ValueError,"参考用途"):
            backend.generate_ad_launch_ai_image_edit(self.fields(pages),{}, {"role":"admin"})


if __name__ == "__main__": unittest.main()
