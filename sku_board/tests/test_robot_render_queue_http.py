from contextlib import ExitStack
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
import threading
from unittest.mock import patch

from sku_board import backend, server, robot_render_queue as queue
from sku_board.tests import test_robot_render_queue as fixtures


class RobotRenderQueueHttpTests(fixtures.RobotRenderQueueTests):
    # Separate integration fixture without duplicating inherited unit tests.
    __test__ = True

    def test_authenticated_preview_confirm_status_stop_and_resume(self):
        with ExitStack() as stack:
            stack.enter_context(patch.object(backend,'DATA_DIR',self.store.path.parent))
            stack.enter_context(patch.object(queue,'kick'))
            for name in ('get_ai_image_job','chatgpt2api_default_image_model','design_robot_queue_actor','find_design_robot_image_job','start_ai_image_job'):
                stack.enter_context(patch.object(backend,name,getattr(self.engine,name)))
            stack.enter_context(patch.object(server,'auth_state',side_effect=lambda token:{'user':{'username':token,'role':'viewer' if token=='viewer' else 'admin'} if token else None}))
            httpd=ThreadingHTTPServer(('127.0.0.1',0),server.SkuBoardHandler)
            thread=threading.Thread(target=httpd.serve_forever,daemon=True);thread.start()
            def request(action,payload,actor='alice'):
                conn=HTTPConnection(*httpd.server_address,timeout=10)
                try:
                    conn.request('POST','/api/sku-board/design-robot/'+action,json.dumps(payload),{'Content-Type':'application/json','Cookie':'sku_board_session='+actor})
                    response=conn.getresponse();return response.status,json.loads(response.read())
                finally:conn.close()
            try:
                for actor,expected in [('',401),('viewer',403),('bob',400)]:
                    self.assertEqual(request('queue-preview',self.request(),actor)[0],expected)
                code,r=request('queue-preview',self.request());self.assertEqual(code,200,r)
                self.assertEqual(r['preview']['submitCount'],3);self.assertEqual(self.submitted,[])
                args={**self.request(),'fingerprint':r['preview']['fingerprint'],'maxSubmissions':3,'requestId':'http-confirm'}
                code,r=request('queue-start',args);self.assertEqual(code,200,r);q=r['queue']
                query={'sessionId':self.project['sessionId'],'queueId':q['id']}
                self.assertEqual(request('queue-status',query,'bob')[0],400)
                self.assertEqual(request('queue-status',query)[1]['queue']['status'],'queued')
                session=request('session',{'sessionId':self.project['sessionId']})[1]['project']
                self.assertEqual(session['renderQueueVersion'],queue.VERSION)
                self.assertEqual(session['renderQueues'][0]['id'],q['id'])
                self.assertNotIn('_owner',session['renderQueues'][0])
                self.assertEqual(request('queue-stop',query)[1]['queue']['status'],'stopped')
                self.assertEqual(request('queue-resume',query)[1]['queue']['status'],'queued')
                self.assertEqual(self.submitted,[],'HTTP queue confirmation is isolated from paid transport by worker boundary')
            finally:httpd.shutdown();httpd.server_close();thread.join(2)


# Inherited test functions belong to the unit suite only.
for _name in list(vars(fixtures.RobotRenderQueueTests)):
    if _name.startswith('test_'):setattr(RobotRenderQueueHttpTests,_name,None)
