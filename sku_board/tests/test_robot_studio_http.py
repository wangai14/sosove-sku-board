from contextlib import ExitStack
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
import json
import tempfile
import threading
import unittest
from sku_board import backend,server,design_robot
from sku_board.visual_agents.store import Store
from sku_board.tests.test_robot_studio import png,mask_url


class RobotStudioHttpTests(unittest.TestCase):
    def test_real_asset_prepare_accept_submit_and_access_control(self):
        with tempfile.TemporaryDirectory() as tmp,ExitStack() as stack:
            stack.enter_context(patch.object(backend,'DATA_DIR',Path(tmp)))
            stack.enter_context(patch.object(server,'auth_state',side_effect=lambda token:{'user':{'username':token,'role':'viewer' if token=='viewer' else 'admin'} if token else None}))
            generate=stack.enter_context(patch.object(backend,'start_ai_image_job',return_value={'ok':True,'jobId':'AIJ-STUDIO','pending':True}))
            state=design_robot.create(Store(tmp),{'username':'alice','role':'admin'},{'requestId':'create','mainCount':1,'detailCount':0},[('product.png',png(),'image/png')])
            sid=state['sessionId']
            httpd=ThreadingHTTPServer(('127.0.0.1',0),server.SkuBoardHandler);thread=threading.Thread(target=httpd.serve_forever,daemon=True);thread.start()
            def request(path,payload=None,actor='alice',upload=False):
                headers={'Cookie':'sku_board_session='+actor} if actor else {};body=None
                if upload:
                    boundary='StudioBoundary';body=b''
                    for k,v in payload.items():body+=f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                    body+=f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="finished.png"\r\nContent-Type: image/png\r\n\r\n'.encode()+png('blue')+f'\r\n--{boundary}--\r\n'.encode()
                    headers['Content-Type']='multipart/form-data; boundary='+boundary
                elif payload is not None:body=json.dumps(payload).encode();headers['Content-Type']='application/json'
                conn=HTTPConnection(*httpd.server_address,timeout=5)
                try:
                    conn.request('POST' if payload is not None else 'GET',path,body,headers);r=conn.getresponse();data=r.read()
                    return r.status,json.loads(data) if r.getheader('Content-Type','').startswith('application/json') else data
                finally:conn.close()
            prefix='/api/sku-board/design-robot/'
            try:
                self.assertEqual(request(prefix+'capabilities',{},actor='')[0],401)
                self.assertEqual(request(prefix+'capabilities',{})[1]['features'],['diagnosis','region-edit','live-search'])
                self.assertEqual(request(prefix+'capabilities',{})[1]['designFeatures'],['execution-contract','saved-render-review'])
                fields={'sessionId':sid,'requestId':'upload'}
                self.assertEqual(request(prefix+'asset',fields,actor='viewer',upload=True)[0],403)
                self.assertEqual(request(prefix+'asset',fields,actor='bob',upload=True)[0],400)
                status,result=request(prefix+'asset',fields,upload=True);self.assertEqual(status,200,result)
                asset=result['project']['assets'][0];assetpath=prefix+'asset/'+sid+'/'+asset['id']
                self.assertEqual(request(assetpath,actor='')[0],401);self.assertEqual(request(assetpath,actor='bob')[0],404)
                self.assertEqual(request(assetpath)[1],png('blue'))
                query={'sessionId':sid,'source':{'kind':'asset','id':asset['id']},'requestId':'prepare','instruction':'仅修改选区颜色','mask':mask_url()}
                status,result=request(prefix+'edit-prepare',query);self.assertEqual(status,200,result)
                edit=result['project']['edits'][0]
                selected={'sessionId':sid,'editId':edit['id'],'specHash':edit['specHash'],'requestId':'submit'}
                self.assertEqual(request(prefix+'edit-render',selected)[0],400)
                self.assertEqual(request(prefix+'edit-accept',selected,actor='bob')[0],400)
                self.assertEqual(request(prefix+'edit-accept',selected)[0],200)
                self.assertEqual(request(prefix+'edit-render',selected)[0],200)
                self.assertEqual(request(prefix+'edit-render',selected)[0],200)
                self.assertEqual(generate.call_count,1);self.assertEqual(generate.call_args.args[1]['prompt'],edit['prompt'])
            finally:httpd.shutdown();httpd.server_close();thread.join(2)


if __name__=='__main__':unittest.main()
