from copy import deepcopy
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,MagicMock,patch
import base64
import json
import tempfile
import unittest
from PIL import Image
from sku_board import design_robot as core,robot_studio as studio
from sku_board.visual_agents.store import Store


def png(color='white',size=(64,48)):
    out=BytesIO();Image.new('RGBA',size,color).save(out,format='PNG');return out.getvalue()


def mask():
    image=Image.new('L',(64,48),0)
    for x in range(16,32):
        for y in range(12,24):image.putpixel((x,y),255)
    out=BytesIO();image.save(out,format='PNG');return out.getvalue()


def mask_url():return 'data:image/png;base64,'+base64.b64encode(mask()).decode()


class RobotStudioTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.store=Store(self.temp.name);self.actor={'username':'alice','role':'admin'}
        self.project=core.create(self.store,self.actor,{'requestId':'new','mainCount':1,'detailCount':0},[('product.png',png('white'),'image/png')])
        self.sid=self.project['sessionId'];self.source={'kind':'reference','index':1}
        self.engine=SimpleNamespace(load_ai_director_settings=lambda:{'enabled':True,'visionEnabled':True},
            ai_director_reference_contact_sheet=lambda images,**kw:images[0],
            ai_director_reference_data_url=lambda image:'data:image/png;base64,FIXTURE',
            invoke_ai_director_chat=Mock(return_value=(json.dumps({'summary':'画面需核对文字','issues':[
                {'category':'text','severity':'medium','confidence':0.7,'box':[0.2,0.2,0.4,0.3],
                 'title':'文字疑似模糊','observation':'局部边缘不清晰','suggestion':'核对原文后局部重绘'}]}),1)),
            parse_ai_director_json=lambda value,**kw:json.loads(value),
            chatgpt2api_default_image_model=lambda:'gpt-image-2.5-sunburst',
            start_ai_image_job=Mock(return_value={'ok':True,'jobId':'AIJ-REGION','pending':True}))

    def test_private_finished_image_asset_and_diagnostic_boxes(self):
        state=studio.upload(self.store,self.actor,{'sessionId':self.sid,'requestId':'asset1'},('finished.png',png('blue'),'image/png'))
        asset=state['assets'][0];source={'kind':'asset','id':asset['id']}
        self.assertEqual(studio.read_source(self.store,self.actor,self.sid,source)[1],png('blue'))
        with self.assertRaises(ValueError):studio.read_source(self.store,{'username':'bob','role':'admin'},self.sid,source)
        result=core.turn(self.engine,self.store,self.actor,{'sessionId':self.sid,'requestId':'diagnose1','revision':0,
            'action':'diagnose_image','source':source,'pageNumbers':[],'message':'检查文字和版式问题'})
        self.assertEqual(result['diagnoses'][0]['issues'][0]['box'],[0.2,0.2,0.4,0.3])
        self.assertEqual(result['events'][0]['tool'],'diagnose_image')
        self.assertIn('image_url',json.dumps(self.engine.invoke_ai_director_chat.call_args.args))
        self.engine.start_ai_image_job.assert_not_called()

    def test_region_mask_is_immutable_and_pixels_outside_are_exact(self):
        p=studio.prepare(self.store,self.actor,{'sessionId':self.sid,'requestId':'prepare1','source':self.source,
            'instruction':'把选区换成蓝色，其他保持原样','mask':mask_url()})
        edit=p['edits'][0];query={'sessionId':self.sid,'editId':edit['id'],'specHash':edit['specHash'],'requestId':'render1'}
        with self.assertRaises(ValueError):studio.render(self.engine,self.store,self.actor,query)
        studio.accept(self.store,self.actor,query)
        studio.render(self.engine,self.store,self.actor,query)
        fields=self.engine.start_ai_image_job.call_args.args[1]
        self.assertEqual(fields['prompt'],edit['prompt'])
        files=self.engine.start_ai_image_job.call_args.args[3]
        originals=[(f.filename,f.file.read(),'image/png') for f in files.values()]
        from sku_board import prompt_agent
        ticket=prompt_agent.verify_ticket(self.store,self.actor,fields,edit['prompt'],originals)
        output,meta=studio.composite(png('white'),mask(),png('red'))
        image=Image.open(BytesIO(output)).convert('RGBA')
        self.assertEqual(image.getpixel((0,0)),(255,255,255,255))
        self.assertEqual(image.getpixel((20,16)),(255,0,0,255))
        self.assertTrue(meta['outsideMaskPreserved']);self.assertEqual(ticket['source'],'design-robot-region-edit')
        for x in range(64):
            for y in range(48):
                if not (16<=x<32 and 12<=y<24):self.assertEqual(image.getpixel((x,y)),(255,255,255,255))
        studio.render(self.engine,self.store,self.actor,query)
        self.assertEqual(self.engine.start_ai_image_job.call_count,1)
        with self.assertRaises(ValueError):studio.composite(png(),mask(),png('red',(64,64)))
        with self.assertRaises(ValueError):studio.prepare(self.store,self.actor,{'sessionId':self.sid,'requestId':'empty',
            'source':self.source,'instruction':'test','mask':'data:image/png;base64,'+base64.b64encode(png('black')).decode()})

    def test_public_search_results_source_binding_and_no_fabricated_citations(self):
        sources=[{'id':'S1','title':'Official source','url':'https://example.org/fashion','snippet':'Fabric selection and styling','publishedAt':''}]
        self.engine.invoke_ai_director_chat.return_value=(json.dumps({'summary':'搜索摘要参考','findings':[
            {'text':'可借鉴搭配展示方法','sourceIds':['S1'],'application':'用在穿搭图，不作为商品性能证明'}]}),1)
        with patch.object(studio,'search_web',return_value={'provider':'fixture','sources':sources}):
            result=core.turn(self.engine,self.store,self.actor,{'sessionId':self.sid,'requestId':'search1','revision':0,
                'action':'research_market','query':'Japan fashion styling','pageNumbers':[],'message':'查日本女装图片设计'})
        self.assertEqual(result['research'][0]['sources'][0]['url'],'https://example.org/fashion')
        self.assertEqual(result['research'][0]['findings'][0]['sourceIds'],['S1'])
        for value in ['http://127.0.0.1/private','http://169.254.169.254/','file:///tmp/x','https://u:p@example.org','https://localhost/a','https://10.0.0.1/a']:
            self.assertEqual(studio.public_url(value),'')
        self.assertEqual(studio.public_url('https://example.org/a'),'https://example.org/a')
        with self.assertRaises(ValueError):studio.validate_query('sk-'+'a'*40)
        self.assertEqual(studio.parse_bing_rss(b'<rss><channel><item><title>Item</title><link>https://example.org/a</link><description>Text</description></item></channel></rss>')[0]['title'],'Item')

    def test_source_evidence_survives_bad_citations_and_retry_does_not_search_twice(self):
        sources=[{'id':'S1','title':'Source','url':'https://example.org/a','snippet':'Text','publishedAt':''}]
        payload={'sessionId':self.sid,'requestId':'search-retry','revision':0,'action':'research_market',
            'query':'Japan fashion','pageNumbers':[],'message':'查公开市场资料'}
        self.engine.invoke_ai_director_chat.return_value=(json.dumps({'summary':'说明','findings':[
            {'text':'bad','sourceIds':['MADE-UP'],'application':'test'}]}),1)
        with patch.object(studio,'search_web',return_value={'provider':'fixture','sources':sources}) as search:
            with self.assertRaises(ValueError):core.turn(self.engine,self.store,self.actor,payload)
            saved=core.read(self.store,self.actor,self.sid)
            self.assertEqual(saved['research'][0]['sources'],sources)
            self.assertEqual(saved['research'][0]['summaryStatus'],'pending')
            self.engine.invoke_ai_director_chat.return_value=(json.dumps({'summary':'无具体品类证据','findings':[]}),1)
            state=core.turn(self.engine,self.store,self.actor,payload)
            self.assertEqual(search.call_count,1)
            self.assertEqual(len(state['research']),1)

    def test_public_search_transport_has_fixed_hosts_no_redirect_and_filters_local_links(self):
        response=MagicMock();response.status_code=200;response.__enter__.return_value=response
        response.iter_content.return_value=iter([b'<a href="https://example.org/style"><h3>Useful source</h3></a><a href="http://127.0.0.1/private"><h3>Private</h3></a>'])
        session=Mock();session.get.return_value=response
        with patch.dict('os.environ',{'VISUAL_ROBOT_BRAVE_SEARCH_KEY':''}),patch.object(studio.requests,'Session',return_value=session):
            results=studio.search_web('Japan style')
        self.assertEqual(results['sources'][0]['url'],'https://example.org/style')
        self.assertEqual(len(results['sources']),1)
        self.assertEqual(session.get.call_args.args[0],'https://www.google.com/search')
        self.assertFalse(session.get.call_args.kwargs['allow_redirects'])
        self.assertFalse(session.trust_env)

    def test_transparent_mask_is_empty_and_bad_diagnostic_coordinates_fail_without_images(self):
        transparent=Image.new('RGBA',(64,48),(255,255,255,0));out=BytesIO();transparent.save(out,format='PNG')
        with self.assertRaises(ValueError):studio.decode_mask('data:image/png;base64,'+base64.b64encode(out.getvalue()).decode(),(64,48))
        self.engine.invoke_ai_director_chat.return_value=(json.dumps({'summary':'定位异常','issues':[
            {'box':[0.9,0.1,0.4,0.2],'confidence':0.5}]}),1)
        with self.assertRaises(ValueError):core.turn(self.engine,self.store,self.actor,{'sessionId':self.sid,'requestId':'bad-box',
            'revision':0,'action':'diagnose_image','source':self.source,'message':'检查图片','pageNumbers':[]})
        self.assertEqual(core.read(self.store,self.actor,self.sid)['diagnoses'],[])
        self.engine.start_ai_image_job.assert_not_called()

    def test_actual_backend_transport_composites_before_persistence(self):
        from sku_board import backend
        state=studio.prepare(self.store,self.actor,{'sessionId':self.sid,'requestId':'p','source':self.source,
            'instruction':'局部换色','mask':mask_url()});edit=state['edits'][0]
        query={'sessionId':self.sid,'editId':edit['id'],'specHash':edit['specHash'],'requestId':'r'}
        studio.accept(self.store,self.actor,query);studio.render(self.engine,self.store,self.actor,query)
        _,fields,actor,files=self.engine.start_ai_image_job.call_args.args
        def save(images,*args):
            image=Image.open(BytesIO(images[0][0])).convert('RGBA')
            self.assertEqual(image.getpixel((0,0)),(255,255,255,255))
            self.assertEqual(image.getpixel((20,16)),(255,0,0,255))
            return [{'id':'AI-REGION','prompt':args[0]}],['/fixture.png']
        with patch.object(backend,'DATA_DIR',Path(self.temp.name)),patch.object(backend,'chatgpt2api_image_tasks_enabled',return_value=True),patch.object(
            backend,'generate_ai_image_tasks_with_transient_retry',return_value=[(png('red'),'image/png')]),patch.object(
            backend,'save_ai_image_outputs',side_effect=save):
            result=backend.generate_ad_launch_ai_image_edit(fields,files,actor)
        self.assertTrue(result['materials'][0]['outsideMaskPreserved'])
        self.assertEqual(result['materials'][0]['prompt'],edit['prompt'])


if __name__=='__main__':unittest.main()
