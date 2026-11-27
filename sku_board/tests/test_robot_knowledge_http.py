"""Authenticated real HTTP routes with isolated SQLite/vault and no model calls."""
from contextlib import ExitStack
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import threading
import unittest
from unittest.mock import patch
from sku_board import backend, server
from sku_board.tests import test_design_robot as fixtures


class RobotKnowledgeHttpTests(unittest.TestCase):
    def test_archive_review_refresh_scoping_and_idempotency_over_http(self):
        fixture=fixtures.DesignRobotTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        base=Path(fixture.temp.name);vault=base/'vault';root=vault/'生图策划知识库';root.mkdir(parents=True)
        (base/'obsidian_knowledge_settings.json').write_text(json.dumps({'enabled':True,'vaultPath':str(vault),'folder':root.name}),'utf8')
        with ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ,{'SKU_BOARD_DATA_DIR':str(base)}))
            stack.enter_context(patch.object(backend,'DATA_DIR',base))
            state=fixture.turn(numbers=[1]);sid=state['sessionId'];original=state['pages']
            def auth(token):
                if not token:return {'user':None}
                return {'user':{'username':'bob' if token=='bob' else 'alice','role':token if token in {'viewer','selection','customer'} else 'admin'}}
            stack.enter_context(patch.object(server,'auth_state',side_effect=auth))
            director=stack.enter_context(patch.object(backend,'invoke_ai_director_chat',side_effect=AssertionError('No AI call in knowledge actions')))
            image=stack.enter_context(patch.object(backend,'start_ai_image_job',side_effect=AssertionError('No image job in knowledge actions')))
            httpd=ThreadingHTTPServer(('127.0.0.1',0),server.SkuBoardHandler)
            thread=threading.Thread(target=httpd.serve_forever,daemon=True);thread.start()
            def request(action,payload,actor='alice'):
                conn=HTTPConnection(*httpd.server_address,timeout=5)
                headers={'Content-Type':'application/json'}
                if actor:headers['Cookie']='sku_board_session='+actor
                try:
                    # Unauthenticated requests reject before reading the body. Avoid an
                    # unread-body TCP reset on Windows, matching the creative-
                    # draft HTTP harness; owner checks still send the real JSON.
                    body=b'' if not actor else json.dumps(payload).encode()
                    conn.request('POST','/api/sku-board/design-robot/'+action,body,headers)
                    response=conn.getresponse();return response.status,json.loads(response.read())
                finally:conn.close()
            try:
                q={'sessionId':sid,'requestId':'archive-http','pageNumbers':[1]}
                self.assertEqual(request('knowledge-state',q,'')[0],401)
                self.assertEqual(request('knowledge-state',q,'viewer')[0],403)
                self.assertEqual(request('knowledge-state',q,'bob')[0],400)
                self.assertEqual(request('knowledge-archive',q,'customer')[0],403)
                self.assertEqual(request('knowledge-archive',{**q,'pageNumbers':[[1]]})[0],400)
                status,result=request('knowledge-archive',q);self.assertEqual(status,200,result)
                self.assertEqual(result['project']['pages'],original)
                record=result['archive'];self.assertEqual(record['status'],'pending')
                self.assertEqual(len(list(root.rglob('*.md'))),3)
                self.assertEqual(request('knowledge-archive',q)[1]['archive'],record)
                self.assertEqual(request('knowledge-review',{'sessionId':sid},'selection')[0],403)
                review={'sessionId':sid,'requestId':'review-http','archiveId':record['id'],'type':'design_rule',
                        'market':'JP','category':'apparel','slots':['all'],'title':'页内解释层级','body':'一个核心图示配一句解释；不复用商品参数。','humanReviewed':True}
                self.assertEqual(request('knowledge-review',{**review,'humanReviewed':False})[0],400)
                self.assertEqual(request('knowledge-review',{**review,'type':{}})[0],400)
                self.assertEqual(request('knowledge-review',{**review,'archiveId':'../someone-else'})[0],400)
                status,approved=request('knowledge-review',review);self.assertEqual(status,200,approved)
                self.assertEqual(approved['approval']['status'],'approved')
                self.assertNotIn('excerpt',json.dumps(approved['project']['knowledgeWorkflow']))
                self.assertIn('status: pending',(root/record['notes'][0]['path']).read_text('utf8'))
                self.assertIn('status: approved',(root/approved['approval']['path']).read_text('utf8'))
                status,result=request('knowledge-refresh',{'sessionId':sid});self.assertEqual(status,200,result)
                self.assertEqual(result['project']['pages'],original)
                self.assertEqual(len(result['project']['knowledgeWorkflow']['nextPlanReport']['sources']),1)
                self.assertEqual(request('knowledge-state',{'sessionId':sid})[0],200)
                director.assert_not_called();image.assert_not_called()
            finally:httpd.shutdown();httpd.server_close();thread.join(2)


if __name__=='__main__':unittest.main()
