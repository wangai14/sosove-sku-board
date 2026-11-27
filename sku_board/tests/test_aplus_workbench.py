import unittest
import json
from copy import deepcopy
from io import BytesIO
from contextlib import ExitStack
from unittest.mock import patch
from sku_board import backend
from sku_board import aplus_workbench as wb

def make_plan(config=None,refs=None,bindings=None):
    config=wb.normalize(config);refs=refs or [('product.png',b'original','image/png'),('person.png',b'person','image/png')]
    bindings=bindings or [{'index':1,'role':'product'},{'index':2,'role':'person'}]
    calls=[];cache={}
    def invoke(settings,messages):
        calls.append(deepcopy(messages));q=json.loads(messages[-1]['content'])
        expected=[int(n) for n,p in config['pages'].items() if p['enabled']]
        rows=[]
        for n in q['requestedPages']:
            edit=config['pages'][str(n)]
            rows.append({'page':n,'hasHuman':False,'references':[1],
                'goal':'Show one actual product feature.','scene':'An uncluttered window-light product photograph.',
                'imagePrompt':'Create a landscape product photograph. The actual product fills the right half, natural side light reveals its seams, and the left has quiet background for copy.',
                'copy':{'headline':edit['headline'] or '色を選ぶ','subtitle':edit['subtitle'] or '毎日の一着に',
                        'labels':edit['labels'].splitlines() if edit['labels'] else ['ホワイト','ブルー']}})
        payload={'pages':rows}
        if q['needsSuiteDirection']:
            payload.update(analysis={'productSummary':'White jacket','productDesign':'A white zip-front hooded jacket.',
                'referenceAnalysis':[{'index':1,'role':'product'}],'palette':{'background':'#f3f5f4','text':'#263832','accent':'#456c62'}},
                directions=[{'page':n,'visualForm':'product detail','composition':'A different evidence crop.','goal':'Feature'} for n in expected])
        return json.dumps(payload,ensure_ascii=False),1
    with ExitStack() as stack:
        stack.enter_context(patch.object(backend,'load_ai_director_settings',return_value={'enabled':True,'model':'fixture'}))
        stack.enter_context(patch.object(backend,'get_ai_director_cached_analysis',side_effect=lambda key:cache.get(key)))
        stack.enter_context(patch.object(backend,'put_ai_director_cached_analysis',side_effect=lambda key,value:cache.update({key:deepcopy(value)})))
        stack.enter_context(patch.object(backend,'ai_director_reference_contact_sheet',return_value=None))
        stack.enter_context(patch.object(backend,'ai_director_reference_data_url',return_value='data:image/png;base64,Zml4dHVyZQ=='))
        stack.enter_context(patch.object(backend,'invoke_ai_director_chat',side_effect=invoke))
        payload={'suiteKey':backend.AI_IMAGE_AMAZON_APLUS_SUITE_KEY,'suiteBrief':'A white hooded jacket. Three provided colors.',
                 'aplusWorkbench':config}
        result=backend.plan_ai_image_suite(payload,{'role':'admin'},reference_images=refs,reference_bindings=bindings)
        cached=backend.plan_ai_image_suite(payload,{'role':'admin'},reference_images=refs,reference_bindings=bindings)
    return result,calls,refs

class AplusInputTests(unittest.TestCase):
    def test_text_review_is_an_actionable_terminal_response_instead_of_a_ten_minute_wait(self):
        task={'status':'text_review','message':'Please upload the original product photograph.'}
        self.assertEqual(backend.chatgpt2api_task_status(task),'error')
        self.assertTrue(backend.chatgpt2api_task_terminal_result_ready(task))
        self.assertIn('upload',backend.chatgpt2api_task_error(task))

    def test_text_design_does_not_attach_unrelated_global_person_instructions(self):
        result,_,_=make_plan();page=result['suitePages'][5]
        page['aplus'].update(referenceMode='textDesign',references=[],productDesign='人物の顔と髪は画像11のみを採用する。')
        prompt=wb.render_prompt(page)
        self.assertIn('No original product photograph is required',prompt)
        self.assertNotIn('画像11',prompt)

    def test_person_reference_cannot_pass_as_the_actual_product(self):
        with patch.object(backend,'ai_director_reference_contact_sheet',return_value=None):
            with self.assertRaisesRegex(ValueError,'商品'):
                backend.plan_ai_image_suite({'suiteKey':backend.AI_IMAGE_AMAZON_APLUS_SUITE_KEY,
                    'prompt':'A white jacket.','useDirector':False,'aplusWorkbench':{'referenceMode':'productCopy'}},
                    {'role':'admin'},reference_images=[('person.jpg',b'person','image/jpeg')],
                    reference_bindings=[{'index':1,'role':'person'}])

    def test_same_author_plan_is_cached_and_survives_production_prompt_normalization(self):
        result,calls,refs=make_plan()
        self.assertEqual(len(calls),3)
        self.assertTrue(any(m['role']=='assistant' for m in calls[1]))
        prompts,pages=backend.build_ai_image_suite_prompts('PRODUCT','RAW FACTS','970x600',
            suite_key=backend.AI_IMAGE_AMAZON_APLUS_SUITE_KEY,plan=result['suitePages'])
        self.assertEqual(len(prompts),9)
        self.assertTrue(prompts[0].startswith(result['suitePages'][0]['aplus']['prompt']))
        self.assertNotIn('limited muted green',prompts[0])
        self.assertEqual(pages[0]['aplus']['copy']['subtitle'],'毎日の一着に')
        self.assertEqual(wb.route(pages[0],refs,result['aplusWorkbench']),[refs[0]])
        changed=deepcopy(result['aplusWorkbench']);changed['pages']['1']['textZone']='right'
        with self.assertRaisesRegex(ValueError,'变化'):wb.route(pages[0],refs,changed)
        with self.assertRaisesRegex(ValueError,'变化'):wb.route(pages[0],[refs[1],refs[0]])

    def test_disabled_modules_not_authored_and_explicit_copy_is_exact(self):
        config=wb.normalize({'pages':{str(n):{'enabled':n in (1,3,6)} for n in range(1,10)}})
        config['pages']['3']['headline']='指定の見出し'
        result,calls,_=make_plan(config)
        self.assertEqual(len(calls),1)
        self.assertEqual(result['suitePages'][2]['aplus']['copy']['headline'],'指定の見出し')
        self.assertFalse(result['suitePages'][1]['aplus']['enabled'])
        with self.assertRaisesRegex(ValueError,'未启用'):wb.route(result['suitePages'][1],[])

    def test_text_design_removes_uploaded_products_and_absent_people_from_reference_route(self):
        config=wb.normalize({'referenceMode':'textDesign'})
        row={'page':1,'hasHuman':True,'references':[1,2],
             'imagePrompt':'Create a detailed landscape photograph of the requested white garment, with sufficient product texture and low-detail copy space.',
             'copy':{'headline':'選ぶ','subtitle':'','labels':[]}}
        self.assertEqual(wb.validate_row(row,config,{1:'product',2:'person'})['references'],[2])
        row['hasHuman']=False
        self.assertEqual(wb.validate_row(row,config,{1:'product',2:'person'})['references'],[])
        row['references']=[9]
        with self.assertRaisesRegex(ValueError,'原图'):wb.validate_row(row,config,{1:'product'})

    def test_real_font_typesets_all_copy_and_sku_names_within_final_canvas(self):
        from PIL import Image
        result,_,_=make_plan();page=result['suitePages'][5]
        stream=BytesIO();Image.new('RGB',(1536,1024),'white').save(stream,format='PNG')
        images,meta=backend.apply_ai_image_suite_typography([(stream.getvalue(),'image/png')],result['suitePages'],[5],
            backend.AI_IMAGE_AMAZON_APLUS_SUITE_KEY,'JP')
        self.assertEqual(meta[0]['typographyTexts'],['色を選ぶ','毎日の一着に','ホワイト','ブルー'])
        self.assertEqual(Image.open(BytesIO(images[0][0])).size,(970,600))
        self.assertTrue(all(0<=x1<x2<=970 and 0<=y1<y2<=600 for x1,y1,x2,y2 in meta[0]['typographyBoxes']))

    def test_horizontal_adaptation_preserves_the_top_and_bottom_product_boundaries(self):
        from PIL import Image,ImageDraw
        result,_,_=make_plan();page=result['suitePages'][0]
        source=Image.new('RGB',(1536,1024),'white');draw=ImageDraw.Draw(source)
        draw.rectangle((700,0,1400,20),fill='red');draw.rectangle((700,1003,1400,1023),fill='blue')
        stream=BytesIO();source.save(stream,format='PNG')
        image,_=wb.typeset(stream.getvalue(),page,backend.ai_image_japanese_font_path())
        final=Image.open(BytesIO(image[0]))
        self.assertGreater(final.getpixel((700,0))[0],220)
        self.assertLess(final.getpixel((700,0))[2],80,'Top garment/head boundary must not be center-cropped')
        self.assertGreater(final.getpixel((700,599))[2],220)
        self.assertLess(final.getpixel((700,599))[0],80,'Bottom hem/shoe boundary must not be center-cropped')

    def test_actual_generation_submits_authored_prompt_exact_references_and_new_typography(self):
        from sku_board.tests.test_jp25_workbench import image,upload
        refs=[('product.png',image(),'image/png'),('person.png',image(),'image/png')]
        result,_,refs=make_plan(refs=refs)
        with patch.object(backend,'chatgpt2api_image_tasks_enabled',return_value=True), \
             patch.object(backend,'generate_images_via_chatgpt2api_tasks',return_value={'outputs':[{'index':0,'image':(image(),'image/png')}],
                'errors':[],'pending':[],'taskIds':[],'timedOut':False}) as transport, \
             patch.object(backend,'save_ai_image_outputs',return_value=([{'id':'fixture','name':'fixture.png'}],['preview'])), \
             patch.object(backend,'require_linkfox_cloth_skill_runtime',side_effect=AssertionError('No legacy prompt rewrite')):
            reply=backend.generate_ad_launch_ai_image_edit({'prompt':'A white jacket.','model':'gpt-image-2','size':'970x600','quality':'high','count':'1',
                'suiteKey':backend.AI_IMAGE_AMAZON_APLUS_SUITE_KEY,'suitePlan':json.dumps(result['suitePages'],ensure_ascii=False),
                'suitePageIndexes':'[1]','aplusWorkbench':json.dumps(result['aplusWorkbench']),
                'referenceBindings':json.dumps([{'index':1,'role':'product'},{'index':2,'role':'person'}])},
                {'reference0':upload(refs[0][1]),'reference1':upload(refs[1][1])},{'role':'admin'})
        sent=transport.call_args.kwargs
        self.assertTrue(sent['prompts'][0].startswith(result['suitePages'][0]['aplus']['prompt']))
        self.assertEqual(len(sent['reference_images_by_page'][0]),1)
        self.assertEqual(sent['reference_images_by_page'][0][0][1:],refs[0][1:])
        self.assertEqual(reply['materials'][0]['promptSource'],'remote-aplus-director')
        self.assertEqual(reply['materials'][0]['referenceCount'],1)
        self.assertIn('毎日の一着に',reply['materials'][0]['typographyTexts'])

    def test_product_only_page_with_no_routed_references_uses_generation_endpoint(self):
        from unittest.mock import Mock
        from sku_board.tests.test_sunburst_product_fidelity import response,NODE,RESULT_IMAGE
        submitted=[];task_ids=[]
        def submit(endpoint,**kwargs):
            submitted.append((endpoint,kwargs));body=kwargs.get('data',kwargs.get('json',{}))
            task_ids.append(body['client_task_id']);return response({'id':task_ids[-1]})
        session=Mock();session.post.side_effect=submit
        session.get.side_effect=lambda *a,**k:response({'items':[{'id':n,'status':'success','images':[{'b64_json':'aW1hZ2U='}]} for n in task_ids]})
        with patch('requests.Session',return_value=session),patch.object(backend,'image_bytes_list_from_chatgpt2api_response',return_value=[RESULT_IMAGE]):
            backend._generate_images_via_chatgpt2api_tasks_single(prompt='Create a product-only landscape photograph.',
                model='gpt-image-2',size='1536x1024',count=1,reference_images=[('person.png',b'person','image/png')],
                reference_images_by_page={0:[]},service_node=dict(NODE))
        self.assertTrue(submitted[0][0].endswith('/generations'),'A product-only page must not submit an empty images/edits request')
        self.assertIn('json',submitted[0][1])

if __name__=='__main__':unittest.main()
