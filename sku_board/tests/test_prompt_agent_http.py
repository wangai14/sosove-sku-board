from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
import json
import tempfile
import threading
import unittest
from unittest.mock import patch

from sku_board import backend, server
from sku_board.tests.test_prompt_agent import answer


class PromptAgentHttpTests(unittest.TestCase):
    def test_real_multipart_chat_accept_render_and_owner_checks(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(backend,'DATA_DIR',Path(tmp)),patch.object(
            server,'auth_state',side_effect=lambda token:{'user':{'username':token,'role':'viewer' if token=='viewer' else 'admin'} if token else None}),patch.object(
            backend,'load_ai_director_settings',return_value={'enabled':True,'apiKey':'fixture','model':'fixture'}),patch.object(
            backend,'ai_director_reference_data_url',return_value='data:image/png;base64,FIXTURE'),patch.object(
            backend,'invoke_ai_director_chat',return_value=(json.dumps(answer(),ensure_ascii=False),1)) as invoke,patch.object(
            backend,'start_ai_image_job',return_value={'ok':True,'jobId':'AIJ-HTTP','pending':True}) as generate:
            httpd=ThreadingHTTPServer(('127.0.0.1',0),server.SkuBoardHandler)
            thread=threading.Thread(target=httpd.serve_forever,daemon=True);thread.start()
            def request(suffix,payload,actor='alice',upload=False):
                headers={'Cookie':'sku_board_session='+actor} if actor else {}
                if upload:
                    boundary='PromptAgentFixture'
                    parts=[]
                    for k,v in payload.items():
                        value=json.dumps(v) if isinstance(v,(list,dict)) else str(v)
                        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{value}\r\n'.encode())
                    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="reference0"; filename="product.png"\r\nContent-Type: image/png\r\n\r\nfixture-original\r\n--{boundary}--\r\n'.encode())
                    body=b''.join(parts);headers['Content-Type']='multipart/form-data; boundary='+boundary
                else:body=json.dumps(payload).encode();headers['Content-Type']='application/json'
                connection=HTTPConnection(*httpd.server_address,timeout=5)
                try:
                    connection.request('POST','/api/sku-board/prompt-agent/'+suffix,body,headers)
                    response=connection.getresponse();return response.status,json.loads(response.read())
                finally:connection.close()
            try:
                query={'message':'Analyze this image','requirements':'Japanese apparel','pageNumbers':[1],'requestId':'http-turn','revision':0}
                self.assertEqual(request('chat',query,actor='',upload=True)[0],401)
                self.assertEqual(request('chat',query,actor='viewer',upload=True)[0],403)
                status,response=request('chat',query,upload=True)
                self.assertEqual(status,200,response)
                state=response['agent'];page=state['pages'][0]
                self.assertIn('data:image/png;base64,FIXTURE',json.dumps(invoke.call_args.args))
                generate.assert_not_called()
                self.assertEqual(request('session',{'sessionId':state['sessionId']},actor='bob')[0],400)
                status,_=request('accept',{'sessionId':state['sessionId'],'pages':[{'page':1,'specHash':page['specHash']}]})
                self.assertEqual(status,200)
                render={'sessionId':state['sessionId'],'page':1,'specHash':page['specHash'],'requestId':'http-render','model':'gpt-image-2.5-sunburst'}
                status,response=request('render',render,upload=True)
                self.assertEqual(status,200,response)
                self.assertEqual(generate.call_args.args[1]['prompt'],page['resolvedPrompt'])
                stream=generate.call_args.args[3]['reference0'].file
                self.assertEqual(stream.read(),b'fixture-original','consumed multipart streams must be rewound before the job snapshot')
            finally:
                httpd.shutdown();httpd.server_close();thread.join(2)


if __name__=='__main__':unittest.main()
