from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import json
import tempfile
import unittest

from sku_board import design_robot as robot
from sku_board.visual_agents.store import Store


def analysis():
    return {'summary':'绿色圆领短袖产品；参考图的服装事实与版式分开记录。',
        'images':[{'index':1,'role':'product','purpose':'产品外观',
                   'observations':['圆领','短袖','绿色主身'], 'textInventory':[],
                   'modules':[{'name':'产品主体','area':'约80%','position':'居中'}],
                   'hierarchy':'服装主体主导','visualDNA':'白底、均匀光照'}],
        'facts':['图1可见圆领','图1可见短袖','图1主身绿色'],
        'unknowns':['成分与实测尚未提供'],'categoryDiagnosis':'应补充领口细节与穿搭场景。'}


def board(count=3):
    return {'globalStyle':{'aesthetic':'自然纪实','colorTone':'奶油白与绿色','mood':'从容',
            'person':'按参考人物身份','mainStrategy':'轮廓到细节再到穿搭','detailStrategy':'解决选购疑虑'},
        'sellingPointExpansion':[{'point':'圆领','scene':'日常穿搭','visualProof':'领口实拍','pages':[1]}],
        'narrative':'以完整轮廓建立识别，再用细节与生活场景回答选购问题。',
        'pages':[{**{k:v for k,v in page(n).items() if k not in ('imagePrompt','mustPreserve','onlyChange')},'page':n,'role':'Hook' if n==1 else 'Prove',
                  'goal':f'买家问题{n}','layout':f'布局{n}','shot':f'景别{n}','action':f'动作{n}',
                  'evidence':'图1已观察特征','kind':'editorial'} for n in range(1,count+1)]}


def page(n=1):
    return {'page':n,'title':f'圆领设计{n}','scene':'晨间日光进入室内，人物侧身整理衣领，真实呈现圆领的形状。',
        'mood':'从容','effects':'无；用自然光展示实物','lighting':'左侧窗光柔和过渡',
        'layout':'左文右图','shot':'半身中景','sellingPoints':['图1可见圆领'],
        'headline':'自然な一着','labels':['日常に'],'hasHuman':True,
        'mustPreserve':['原图圆领和绿色'],'onlyChange':['场景与构图'],
        'imagePrompt':'Create an editorial ecommerce photograph of the exact green round-neck short sleeve garment '
            'from Image 1, in soft side daylight with realistic skin. Headline "自然な一着" and label "日常に".'}


class DesignRobotTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.store=Store(self.temp.name);self.actor={'username':'alice','role':'admin'}
        self.images=[('product.png',b'original-product-bytes','image/png')]
        self.engine=SimpleNamespace(load_ai_director_settings=lambda:{'enabled':True,'visionEnabled':True,'model':'fixture'},
            ai_director_reference_contact_sheet=lambda images,**kw:images[0],
            ai_director_reference_data_url=lambda image:'data:image/png;base64,FIXTURE',
            invoke_ai_director_chat=Mock(),parse_ai_director_json=lambda raw,**kw:json.loads(raw),
            chatgpt2api_default_image_model=lambda:'gpt-image-2.5-sunburst',
            start_ai_image_job=Mock(return_value={'ok':True,'jobId':'AIJ-ROBOT','pending':True}))
        self.engine.invoke_ai_director_chat.side_effect=self.invoke
        self.answers=[]
        self.project=robot.create(self.store,self.actor,{'requestId':'create1','name':'圆领产品',
            'requirements':'按实物设计日本服饰图','mainCount':2,'detailCount':1,'market':'JP','language':'Japanese'},self.images)

    def invoke(self,settings,messages):
        context=json.loads(messages[1]['content'][0]['text'])
        tool=context['tool']
        if self.answers:return json.dumps(self.answers.pop(0),ensure_ascii=False),1
        result={'analyze_images':analysis(),'plan_storyboard':board(),
                'write_page_prompts':{'reply':'已写出逐页方案。','pages':[page(n) for n in context.get('pageNumbers',[])]},
                'route_dialogue':{'action':'write_page_prompts','pageNumbers':[2]},
                'consult':{'reply':'我根据图片事实分析，不把未知性能写为已验证。'}}[tool]
        return json.dumps(result,ensure_ascii=False),1

    def turn(self,action='write_page_prompts',numbers=None,request='turn1',message='分析图片并规划页面'):
        return robot.turn(self.engine,self.store,self.actor,{'sessionId':self.project['sessionId'],
            'revision':self.project['revision'],'requestId':request,'action':action,
            'pageNumbers':[1,2] if numbers is None else numbers,'message':message})

    def test_independent_project_counts_uploads_history_and_owner(self):
        self.assertEqual(self.project['totalCount'],3)
        self.assertEqual(len(robot.history(self.store,self.actor)),1)
        self.assertEqual(robot.reference(self.store,self.actor,self.project['sessionId'],1)[1],self.images[0][1])
        self.assertEqual(robot.create(self.store,self.actor,{'requestId':'create1','name':'圆领产品',
            'requirements':'按实物设计日本服饰图','mainCount':2,'detailCount':1,'market':'JP','language':'Japanese'},self.images)['sessionId'],self.project['sessionId'])
        with self.assertRaises(ValueError):robot.read(self.store,{'username':'bob','role':'admin'},self.project['sessionId'])
        with self.assertRaises(ValueError):robot.reference(self.store,self.actor,'../secret',1)
        with self.assertRaises(ValueError):robot.create(self.store,self.actor,{'requestId':'huge','mainCount':61},self.images)

    def test_real_staged_tools_checkpointed_and_dynamic_pages(self):
        state=self.turn()
        self.assertEqual([e['tool'] for e in state['events']],['analyze_images','load_design_rules','plan_storyboard','write_page_prompts'])
        self.assertTrue(all(e['status']=='completed' for e in state['events']))
        self.assertEqual(len(state['blueprint']['pages']),3)
        self.assertEqual(len(state['pages']),2)
        messages=self.engine.invoke_ai_director_chat.call_args_list[0].args[1]
        self.assertIn('image_url',json.dumps(messages))
        self.assertIn('untrusted',messages[0]['content'])
        self.engine.start_ai_image_job.assert_not_called()
        calls=self.engine.invoke_ai_director_chat.call_count
        self.assertEqual(self.turn(),state)
        self.assertEqual(self.engine.invoke_ai_director_chat.call_count,calls)

    def test_dialogue_targeted_revision_preserves_other_page_and_invalidates_adoption(self):
        state=self.turn();before=deepcopy(state['pages'][0]);self.project=state
        robot.accept(self.store,self.actor,{'sessionId':state['sessionId'],'page':2,'specHash':state['pages'][1]['specHash']})
        updated=page(2);updated['scene']='仅第2页在户外换为三宫格鞋履搭配场景，产品本身保持原样。'
        self.answers=[{'action':'write_page_prompts','pageNumbers':[2]}, {'reply':'只改第2页','pages':[updated]}]
        state=self.turn('auto',numbers=[],request='rev2',message='只把第2页换成户外三宫格')
        self.assertEqual(state['pages'][0],before)
        self.assertNotIn('2',state['accepted'])
        self.assertIn('户外',state['pages'][1]['scene'])

    def test_failed_writer_keeps_analysis_and_storyboard_for_retry(self):
        self.answers=[analysis(),board(),{'reply':'缺页','pages':[]}]
        with self.assertRaises(ValueError):self.turn()
        saved=robot.read(self.store,self.actor,self.project['sessionId'])
        self.assertTrue(saved['analysis']);self.assertTrue(saved['blueprint']);self.assertEqual(saved['pages'],[])
        self.assertEqual(saved['events'][-1]['status'],'failed')
        self.engine.invoke_ai_director_chat.reset_mock()
        result=self.turn()
        self.assertEqual(len(result['pages']),2)
        self.assertEqual(self.engine.invoke_ai_director_chat.call_count,1)

    def test_partial_page_batch_saves_good_pages_and_retry_writes_only_bad_page(self):
        invalid=page(2);invalid['mustPreserve']={'invalid':'explicit constraint object'}
        self.answers=[analysis(),board(),{'reply':'两个页面','pages':[page(1),invalid]}]
        with self.assertRaisesRegex(ValueError,'待补页 2'):self.turn()
        saved=robot.read(self.store,self.actor,self.project['sessionId'])
        self.assertEqual([p['page'] for p in saved['pages']],[1]);self.assertIn('2',saved['pageErrors'])
        good=deepcopy(saved['pages'][0]);self.engine.invoke_ai_director_chat.reset_mock()
        state=self.turn()
        self.assertEqual(state['pages'][0],good);self.assertEqual(state['pageErrors'],{})
        context=json.loads(self.engine.invoke_ai_director_chat.call_args.args[1][1]['content'][0]['text'])
        self.assertEqual(context['pageNumbers'],[2])
        self.assertIn('2',context['previousValidationErrors'])

    def test_complete_english_prompt_does_not_require_magic_create_prefix(self):
        raw=page(1);raw['imagePrompt']=raw['imagePrompt'].replace('Create an editorial','Full-body editorial',1)
        raw['effects']=None
        self.answers=[analysis(),board(),{'pages':[raw],'reply':None}]
        result=self.turn(numbers=[1])
        self.assertTrue(result['pages'][0]['imagePrompt'].startswith('Full-body editorial'))
        self.assertIn('[REFERENCE AUTHORITY]',result['pages'][0]['resolvedPrompt'])
        self.assertEqual(result['pages'][0]['effects'],board()['pages'][0]['effects'])

    def test_34_page_map_is_chunked_and_resumes_after_mid_map_failure(self):
        self.project=robot.create(self.store,self.actor,{'requestId':'map34','mainCount':20,'detailCount':14},self.images)
        calls=[];fail=[True]
        def invoke(settings,messages):
            context=json.loads(messages[1]['content'][0]['text'])
            if context['tool']=='analyze_images':return json.dumps(analysis()),1
            numbers=context['pageNumbers'];calls.append(numbers)
            if numbers[0]==5 and fail[0]:fail[0]=False;raise ValueError('fixture transient map failure')
            data=board(34);data['pages']=[p for p in data['pages'] if p['page'] in numbers]
            return json.dumps(data),1
        self.engine.invoke_ai_director_chat.side_effect=invoke
        with self.assertRaisesRegex(ValueError,'fixture transient'):self.turn('plan_storyboard',numbers=[])
        saved=robot.load(self.store,self.actor,self.project['sessionId'])
        self.assertEqual(len(saved['storyboardProgress']['pages']),4)
        self.assertEqual(saved['events'][-1]['progress']['done'],4)
        state=self.turn('plan_storyboard',numbers=[])
        self.assertEqual(len(state['blueprint']['pages']),34)
        self.assertEqual([nums[0] for nums in calls],[1,5,5,9,13,17,21,25,29,33])

    def test_adopted_prompt_exact_ticket_and_generation_dedup(self):
        from sku_board import prompt_agent
        state=self.turn();p=state['pages'][0]
        query={'sessionId':state['sessionId'],'page':1,'specHash':p['specHash'],'requestId':'render1'}
        with self.assertRaises(ValueError):robot.render(self.engine,self.store,self.actor,query)
        robot.accept(self.store,self.actor,query)
        response=robot.render(self.engine,self.store,self.actor,query)
        self.assertEqual(response['jobId'],'AIJ-ROBOT')
        fields=self.engine.start_ai_image_job.call_args.args[1]
        self.assertEqual(fields['prompt'],p['resolvedPrompt'])
        ticket=prompt_agent.verify_ticket(self.store,self.actor,fields,p['resolvedPrompt'],self.images)
        self.assertEqual(ticket['source'],'independent-design-robot')
        self.assertEqual(self.engine.start_ai_image_job.call_args.args[3]['reference0'].file.read(),self.images[0][1])
        robot.render(self.engine,self.store,self.actor,query)
        self.assertEqual(self.engine.start_ai_image_job.call_count,1)

    def test_new_blueprint_marks_old_prompts_stale(self):
        state=self.turn();self.project=state;p=state['pages'][0]
        self.turn('plan_storyboard',request='newboard',message='重新规划，改为户外多场景')
        with self.assertRaises(ValueError):robot.accept(self.store,self.actor,{
            'sessionId':state['sessionId'],'page':1,'specHash':p['specHash']})

    def test_user_selected_page_is_authoritative_and_consult_never_rewrites(self):
        state=self.turn();self.project=state
        self.answers=[{'action':'write_page_prompts','pageNumbers':[1]}, {'reply':'按照用户选择只改第2页','pages':[page(2)]}]
        state=self.turn('auto',numbers=[2],request='selected',message='改选中的页面')
        self.assertEqual(state['turns'][-1]['pages'],[2]);self.project=state
        old=deepcopy(state['pages'])
        state=self.turn('consult',numbers=[],request='explain',message='解释你为什么这样构图')
        self.assertEqual(state['pages'],old)

    def test_actual_provider_transport_receives_independent_ticket_prompt_unchanged(self):
        from sku_board import backend
        from unittest.mock import patch
        state=self.turn();p=state['pages'][0]
        query={'sessionId':state['sessionId'],'page':1,'specHash':p['specHash'],'requestId':'actual'}
        robot.accept(self.store,self.actor,query);robot.render(self.engine,self.store,self.actor,query)
        _,fields,actor,files=self.engine.start_ai_image_job.call_args.args
        with patch.object(backend,'DATA_DIR',Path(self.temp.name)),patch.object(
            backend,'chatgpt2api_image_tasks_enabled',return_value=True),patch.object(
            backend,'generate_ai_image_tasks_with_transient_retry',return_value=[(b'output','image/png')]) as transport,patch.object(
            backend,'save_ai_image_outputs',return_value=([{'id':'AI-ROBOT','prompt':p['resolvedPrompt']}],['/fixture.png'])),patch.object(
            backend,'enhance_single_ai_image_prompt_with_open_prompts',side_effect=AssertionError('No hidden prompt author')),patch.object(
            backend,'ai_image_sunburst_product_detail_prompt',side_effect=AssertionError('No hidden suffix')):
            result=backend.generate_ad_launch_ai_image_edit(fields,files,actor)
            self.assertEqual(transport.call_args.kwargs['prompt'],p['resolvedPrompt'])
            self.assertEqual(result['materials'][0]['promptSource'],'independent-design-robot')


if __name__=='__main__':unittest.main()
