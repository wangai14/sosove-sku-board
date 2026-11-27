from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock, patch

from sku_board import prompt_agent as agent
from sku_board.visual_agents.store import Store


def proposal(number=1):
    return {'page':number,'title':'独立画面','goal':'呈现本页已确认的结构',
        'scene':'晨间自然采光的空间，人物侧身行走，镜头重点展示当前商品的真实轮廓。',
        'mood':'松弛、自信','lighting':'柔和侧光','effects':'无装饰特效',
        'headline':'自然なシルエット','labels':['日常の一着'],'sellingPoints':['可见的外轮廓'],
        'hasHuman':True,'imagePrompt':'Create a Japanese ecommerce editorial photograph with the exact reference garment. '
            'A woman walks in soft side daylight. Japanese headline: "自然なシルエット". Label: "日常の一着".'}


def answer(numbers=(1,)):
    return {'reply':'已分析上传图片，以下是待你采纳的逐张设计提案。',
        'analysis':{'productSummary':'参考图中的服装，外形以当前资料为准。',
                    'visualDetails':['可见腰头','可见裤脚','可见布料表面'],'unknowns':['未提供实测数据']},
        'globalStyle':{k:'当前商品对应的具体设计提案' for k in agent.STYLE_FIELDS},
        'pages':[proposal(n) for n in numbers]}


class PromptAgentTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.store=Store(Path(self.tmp.name))
        self.actor={'username':'alice','role':'admin'}
        self.images=[('product.png',b'fixture-image-bytes','image/png')]
        self.engine=SimpleNamespace(load_ai_director_settings=lambda:{'enabled':True,'apiKey':'fixture','model':'fixture'},
            ai_director_reference_contact_sheet=lambda images,**kw:images[0],
            ai_director_reference_data_url=lambda image:'data:image/png;base64,FIXTURE',
            invoke_ai_director_chat=Mock(return_value=(json.dumps(answer(),ensure_ascii=False),7)),
            parse_ai_director_json=lambda value,**kw:json.loads(value),
            start_ai_image_job=Mock(return_value={'ok':True,'jobId':'AIJ-FIXTURE','pending':True}),
            chatgpt2api_default_image_model=lambda:'gpt-image-2.5-sunburst')
        self.payload={'message':'分析图片，给出第1张独立画面与提示词。','pageNumbers':[1],
            'requirements':'日本市场女装','requestId':'turn-1','revision':0}

    def chat(self, payload=None):
        return agent.chat(self.engine,self.store,self.actor,payload or self.payload,self.images)

    def test_real_image_context_no_image_job_and_duplicate_turn_is_cached(self):
        state=self.chat()
        self.assertEqual(state['revision'],1)
        self.assertEqual(len(state['pages']),1)
        self.assertIn('data:image/png;base64,FIXTURE',json.dumps(self.engine.invoke_ai_director_chat.call_args.args))
        self.assertIn('untrusted',json.dumps(self.engine.invoke_ai_director_chat.call_args.args))
        messages=self.engine.invoke_ai_director_chat.call_args.args[1]
        context=json.loads(messages[1]['content'][0]['text'])
        self.assertTrue(context['requestedPages'][0]['slotInstruction'])
        self.assertTrue(context['requestedPages'][0]['visualRhythm'].get('layout'))
        self.engine.start_ai_image_job.assert_not_called()
        payload={**self.payload,'sessionId':state['sessionId']}
        same=self.chat(payload)
        self.assertEqual(state,same)
        self.assertEqual(self.engine.invoke_ai_director_chat.call_count,1)
        with self.assertRaises(ValueError):self.chat({**payload,'requestId':'stale'})
        with self.assertRaises(ValueError):self.chat({**payload,'message':'Different content with same ID'})

    def test_targeted_revision_keeps_other_pages_and_partial_error_preserves_state(self):
        self.engine.invoke_ai_director_chat.return_value=(json.dumps(answer((1,2))),1)
        state=self.chat({**self.payload,'pageNumbers':[1,2]})
        before=deepcopy(state['pages'][0])
        revised=answer((2,));revised['pages'][0]['scene']='只修改第2张的咖啡馆场景，保留第1张及其他页面的构图和文案。'
        self.engine.invoke_ai_director_chat.return_value=(json.dumps(revised),1)
        next_payload={**self.payload,'sessionId':state['sessionId'],'revision':1,'requestId':'turn-2','pageNumbers':[2]}
        state=self.chat(next_payload)
        self.assertEqual(before,state['pages'][0])
        self.engine.invoke_ai_director_chat.return_value=(json.dumps(answer(())),1)
        with self.assertRaises(ValueError):self.chat({**next_payload,'revision':2,'requestId':'missing','pageNumbers':[3]})
        self.assertEqual(agent.read(self.store,self.actor,state['sessionId'])['revision'],2)
        self.assertEqual(len(agent.read(self.store,self.actor,state['sessionId'])['pages']),2)

    def test_accept_and_render_use_exact_immutable_prompt_and_upload_hashes(self):
        state=self.chat();page=state['pages'][0]
        payload={'sessionId':state['sessionId'],'page':1,'specHash':page['specHash'],
                 'requestId':'render-1','model':'gpt-image-2.5-sunburst','size':'1500x2000','quality':'high'}
        with self.assertRaises(ValueError):agent.render(self.engine,self.store,self.actor,payload,self.images,{})
        state=agent.accept(self.store,self.actor,{'sessionId':state['sessionId'],'pages':[{'page':1,'specHash':page['specHash']}]})
        result=agent.render(self.engine,self.store,self.actor,payload,self.images,{})
        self.assertEqual(result['jobId'],'AIJ-FIXTURE')
        fields=self.engine.start_ai_image_job.call_args.args[1]
        self.assertEqual(fields['prompt'],page['resolvedPrompt'])
        self.assertFalse(fields['useDirector'])
        self.assertEqual(fields['templateKey'],'directImageEdit')
        ticket=agent.verify_ticket(self.store,self.actor,fields,fields['prompt'],self.images)
        self.assertEqual(ticket['specHash'],page['specHash'])
        with self.assertRaises(ValueError):agent.verify_ticket(self.store,self.actor,fields,'Changed prompt',self.images)
        with self.assertRaises(ValueError):agent.verify_ticket(self.store,self.actor,fields,fields['prompt'],[('other.png',b'changed','image/png')])
        agent.render(self.engine,self.store,self.actor,payload,self.images,{})
        self.assertEqual(self.engine.start_ai_image_job.call_count,1)
        with self.assertRaises(ValueError):agent.read(self.store,{'username':'bob','role':'admin'},state['sessionId'])

    def test_changed_reference_and_invalid_white_plan_fail_before_generation(self):
        state=self.chat()
        with self.assertRaises(ValueError):agent.chat(self.engine,self.store,self.actor,
            {**self.payload,'sessionId':state['sessionId'],'revision':1,'requestId':'new'},[('other.png',b'new','image/png')])
        self.engine.invoke_ai_director_chat.return_value=(json.dumps(answer((18,))),1)
        with self.assertRaises(ValueError):self.chat({**self.payload,'pageNumbers':[18],'requestId':'white'})
        with self.assertRaises(PermissionError):agent.chat(self.engine,self.store,{'username':'v','role':'viewer'},self.payload,self.images)

    def test_actual_background_dispatch_uses_displayed_prompt_without_second_author(self):
        from sku_board import backend
        state=self.chat();page=state['pages'][0]
        agent.accept(self.store,self.actor,{'sessionId':state['sessionId'],'pages':[{'page':1,'specHash':page['specHash']}]})
        agent.render(self.engine,self.store,self.actor,{'sessionId':state['sessionId'],'page':1,
            'specHash':page['specHash'],'requestId':'dispatch','model':'gpt-image-2.5-sunburst'},self.images,{})
        fields=self.engine.start_ai_image_job.call_args.args[1]
        def files(content=None):
            return {'reference0':SimpleNamespace(filename='product.png',file=BytesIO(content or self.images[0][1]))}
        def save(images,prompt,model,quality,size):
            self.assertEqual(prompt,page['resolvedPrompt'])
            return [{'id':'AI-FIXTURE','prompt':prompt,'model':model}],['/fixture.png']
        with patch.object(backend,'DATA_DIR',Path(self.tmp.name)),patch.object(
            backend,'chatgpt2api_image_tasks_enabled',return_value=True),patch.object(
            backend,'generate_ai_image_tasks_with_transient_retry',return_value=[(b'fixture-output','image/png')]) as generate,patch.object(
            backend,'save_ai_image_outputs',side_effect=save),patch.object(
            backend,'enhance_single_ai_image_prompt_with_open_prompts',side_effect=AssertionError('No second author')),patch.object(
            backend,'ai_image_sunburst_product_detail_prompt',side_effect=AssertionError('No hidden prompt suffix')):
            result=backend.generate_ad_launch_ai_image_edit(fields,files(),self.actor)
            self.assertEqual(generate.call_args.kwargs['prompt'],page['resolvedPrompt'])
            self.assertEqual(result['materials'][0]['promptAgentPromptHash'],page['promptHash'])
            self.assertEqual(result['materials'][0]['promptSource'],'apparel-prompt-agent')
            before=generate.call_count
            with self.assertRaises(ValueError):backend.generate_ad_launch_ai_image_edit({**fields,'prompt':'Changed prompt'},files(),self.actor)
            with self.assertRaises(ValueError):backend.generate_ad_launch_ai_image_edit(fields,files(b'changed'),self.actor)
            self.assertEqual(generate.call_count,before)

    def test_consultation_and_target_limits_never_trigger_images(self):
        self.engine.invoke_ai_director_chat.return_value=(json.dumps(answer(())),1)
        state=self.chat({**self.payload,'pageNumbers':[]})
        self.assertEqual(state['pages'],[])
        self.assertTrue(state['analysis']['visualDetails'])
        with self.assertRaises(ValueError):self.chat({**self.payload,'pageNumbers':[1,2,3,4]})
        with self.assertRaises(ValueError):agent.accept(self.store,self.actor,{'sessionId':state['sessionId'],'pages':['bad']})
        self.engine.start_ai_image_job.assert_not_called()

    def test_auto_reference_roles_are_classified_without_overriding_selected_roles(self):
        images=[*self.images,('layout.png',b'layout-image','image/png')]
        result=answer()
        result['analysis']['referenceAnalysis']=[{'index':1,'role':'product'},{'index':2,'role':'product'}]
        self.engine.invoke_ai_director_chat.return_value=(json.dumps(result),1)
        payload={**self.payload,'referenceBindings':[{'index':1,'role':'auto'},{'index':2,'role':'layout'}]}
        state=agent.chat(self.engine,self.store,self.actor,payload,images)
        roles=state['analysis']['referenceAnalysis']
        self.assertEqual([r['role'] for r in roles],['product','layout'])
        self.assertEqual(roles[0]['source'],'ai-proposal')
        self.assertEqual(roles[1]['source'],'selected')
        self.assertIn('Image 2=layout',state['pages'][0]['resolvedPrompt'])
        unresolved=answer()
        self.engine.invoke_ai_director_chat.return_value=(json.dumps(unresolved),1)
        state=agent.chat(self.engine,self.store,self.actor,{**self.payload,'requestId':'unresolved',
            'referenceBindings':[{'index':1,'role':'auto'}]},self.images)
        page=state['pages'][0]
        agent.accept(self.store,self.actor,{'sessionId':state['sessionId'],'pages':[{'page':1,'specHash':page['specHash']}]})
        with self.assertRaises(ValueError):agent.render(self.engine,self.store,self.actor,{
            'sessionId':state['sessionId'],'page':1,'specHash':page['specHash'],'requestId':'no-product',
            'referenceBindings':[{'index':1,'role':'auto'}]},self.images,{})
        self.engine.start_ai_image_job.assert_not_called()


if __name__=='__main__':unittest.main()
