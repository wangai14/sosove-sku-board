from contextlib import ExitStack
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
import json
import tempfile
import threading
import unittest

from sku_board import backend,server
from sku_board.tests.test_design_robot import analysis,board,page


class DesignRobotHttpTests(unittest.TestCase):
    def test_independent_page_create_tools_private_reference_and_render(self):
        def invoke(settings,messages):
            context=json.loads(messages[1]['content'][0]['text']);tool=context['tool']
            if tool=='analyze_images':result=analysis()
            elif tool=='plan_storyboard':result=board()
            elif tool=='write_page_prompts':result={'reply':'逐页设计完成','pages':[page(n) for n in context['pageNumbers']]}
            else:result={'reply':'解释当前设计'}
            return json.dumps(result,ensure_ascii=False),1
        with tempfile.TemporaryDirectory() as tmp,ExitStack() as stack:
            for name,value in [('DATA_DIR',Path(tmp)),('load_ai_director_settings',lambda:{'enabled':True,'visionEnabled':True,'model':'fixture'}),
                ('ai_director_reference_contact_sheet',lambda images,**kw:images[0]),
                ('ai_director_reference_data_url',lambda image:'data:image/png;base64,FIXTURE'),('invoke_ai_director_chat',invoke)]:
                stack.enter_context(patch.object(backend,name,value))
            stack.enter_context(patch.object(server,'auth_state',side_effect=lambda token:{'user':{'username':token,'role':'viewer' if token=='viewer' else 'admin'} if token else None}))
            generate=stack.enter_context(patch.object(backend,'start_ai_image_job',return_value={'ok':True,'jobId':'AIJ-ROBOT-HTTP','pending':True}))
            httpd=ThreadingHTTPServer(('127.0.0.1',0),server.SkuBoardHandler)
            thread=threading.Thread(target=httpd.serve_forever,daemon=True);thread.start()
            def request(path,payload=None,actor='alice',upload=False):
                headers={'Cookie':'sku_board_session='+actor} if actor else {};method='GET' if payload is None else 'POST'
                body=None
                if upload:
                    parts=[];boundary='RobotBoundary'
                    for k,v in payload.items():
                        value=json.dumps(v) if isinstance(v,(list,dict)) else str(v)
                        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{value}\r\n'.encode())
                    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="reference0"; filename="product.png"\r\nContent-Type: image/png\r\n\r\noriginal-private-product\r\n--{boundary}--\r\n'.encode())
                    body=b''.join(parts);headers['Content-Type']='multipart/form-data; boundary='+boundary
                elif payload is not None:body=json.dumps(payload).encode();headers['Content-Type']='application/json'
                conn=HTTPConnection(*httpd.server_address,timeout=10)
                try:
                    conn.request(method,path,body,headers);response=conn.getresponse();raw=response.read()
                    return response.status,dict(response.getheaders()),json.loads(raw) if response.getheader('Content-Type','').startswith('application/json') else raw
                finally:conn.close()
            prefix='/api/sku-board/design-robot/'
            try:
                self.assertEqual(request('/visual-director')[0],200)
                self.assertIn(b'visual-director.js',request('/visual-director')[2])
                query={'requestId':'new','name':'机器人项目','requirements':'日本市场服饰','mainCount':2,'detailCount':1,
                       'referenceBindings':[{'index':1,'role':'product'}]}
                self.assertEqual(request(prefix+'create',query,actor='',upload=True)[0],401)
                self.assertEqual(request(prefix+'create',query,actor='viewer',upload=True)[0],403)
                status,_,response=request(prefix+'create',query,upload=True)
                self.assertEqual(status,200,response);p=response['project'];sid=p['sessionId']
                self.assertEqual(request(prefix+'session',{'sessionId':sid},actor='bob')[0],400)
                ref=prefix+'reference/'+sid+'/1'
                self.assertEqual(request(ref,actor='')[0],401)
                self.assertEqual(request(ref,actor='bob')[0],404)
                status,headers,raw=request(ref);self.assertEqual(raw,b'original-private-product')
                self.assertIn('no-store',headers['Cache-Control'])
                status,_,response=request(prefix+'turn',{'sessionId':sid,'revision':0,'requestId':'turn1',
                    'action':'write_page_prompts','pageNumbers':[1,2],'message':'分析产品，生成独立页面方案。'})
                self.assertEqual(status,200,response);p=response['project'];row=p['pages'][0]
                self.assertEqual(len(p['events']),4);generate.assert_not_called()
                q={'sessionId':sid,'page':1,'specHash':row['specHash'],'requestId':'render1'}
                self.assertEqual(request(prefix+'render',q)[0],400)
                self.assertEqual(request(prefix+'accept',q)[0],200)
                self.assertEqual(request(prefix+'render',q)[0],200)
                self.assertEqual(generate.call_args.args[1]['prompt'],row['resolvedPrompt'])
                compact={'sessionId':sid,'revision':p['revision'],'requestId':'http-compact','pageNumbers':[1],'repairLabels':False}
                self.assertEqual(request(prefix+'prompt-recompile',compact,actor='')[0],401)
                self.assertEqual(request(prefix+'prompt-recompile',compact,actor='viewer')[0],403)
                self.assertEqual(request(prefix+'prompt-recompile',compact,actor='bob')[0],400)
                self.assertEqual(request(prefix+'prompt-recompile',compact)[0],200)
                self.assertEqual(generate.call_args.args[3]['reference0'].file.read(),b'original-private-product')
                self.assertEqual(request(prefix+'render',q)[0],200)
                style={**board()['globalStyle'],'mood':'清透克制的新方向'}
                style_q={'sessionId':sid,'revision':p['revision'],'requestId':'style-save','globalStyle':style}
                self.assertEqual(request(prefix+'style-save',style_q,actor='')[0],401)
                self.assertEqual(request(prefix+'style-save',style_q,actor='viewer')[0],403)
                self.assertEqual(request(prefix+'style-save',style_q,actor='bob')[0],400)
                status,_,style_result=request(prefix+'style-save',style_q)
                self.assertEqual(status,200,style_result)
                self.assertEqual(style_result['project']['activeGlobalStyle'],style)
                self.assertTrue(style_result['project']['blueprint']['styleStale'])
                self.assertEqual(request(prefix+'accept',q)[0],400)
                self.assertEqual(request(prefix+'style-save',style_q)[2]['project']['revision'],style_result['project']['revision'])
                self.assertEqual(generate.call_count,1)
                self.assertEqual(len(request(prefix+'history',{})[2]['projects']),1)
                self.assertEqual(request(prefix+'history',{},actor='bob')[2]['projects'],[])
                # Main-panel adapter calls the same robot, retaining originals and
                # never submitting images during bounded planning steps.
                suite={'suiteKey':'jp-landing-page-25','clientKey':'ai-http-fixture','suiteBrief':'日本服装真实卖点',
                    'mainCount':2,'detailCount':1,'referenceBindings':[{'index':1,'role':'product'}]}
                self.assertEqual(request(prefix+'suite-create',suite,actor='',upload=True)[0],401)
                self.assertEqual(request(prefix+'suite-create',suite,actor='viewer',upload=True)[0],403)
                status,_,response=request(prefix+'suite-create',suite,upload=True)
                self.assertEqual(status,200,response);bound=response['binding'];self.assertFalse(response['ready'])
                self.assertEqual(request(prefix+'suite-state',{'sessionId':bound['sessionId']},actor='bob')[0],400)
                for n in range(3):
                    status,_,response=request(prefix+'suite-step',{**bound,'requestId':str(n)})
                    self.assertEqual(status,200,response)
                self.assertTrue(response['ready']);self.assertEqual(len(response['suitePages']),3)
                self.assertEqual(response['suitePages'][0]['modelPrompt'],response['project']['pages'][0]['resolvedPrompt'])
                self.assertEqual(generate.call_count,1,'Planning must never invoke an image renderer')
                row=response['suitePages'][0];q={'sessionId':bound['sessionId'],'page':1,
                    'specHash':row['robotSpecHash'],'requestId':'front-render','model':'gpt-image-2.5-sunburst',
                    'nodeId':'selected-front-node','operationId':'f'*32}
                self.assertEqual(request(prefix+'accept',q)[0],200)
                self.assertEqual(request(prefix+'render',q)[0],200)
                status,_,reused=request(prefix+'render',q)
                self.assertEqual(reused['specHash'],q['specHash']);self.assertEqual(generate.call_count,2)
                fields=generate.call_args.args[1]
                self.assertEqual(fields['operationId'],'f'*32);self.assertEqual(fields['nodeId'],'selected-front-node')
                self.assertEqual(fields['prompt'],row['modelPrompt'])
                self.assertEqual(generate.call_args.args[3]['reference0'].file.read(),b'original-private-product')
            finally:httpd.shutdown();httpd.server_close();thread.join(2)


if __name__=='__main__':unittest.main()
