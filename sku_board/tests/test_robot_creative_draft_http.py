from contextlib import ExitStack
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
import json
import threading
import unittest

from sku_board import backend, server, design_robot as robot
from sku_board.tests import test_design_robot as fixtures


class CreativeDraftHttpTests(unittest.TestCase):
    invoke=fixtures.DesignRobotTests.invoke
    turn=fixtures.DesignRobotTests.turn
    def setUp(self):fixtures.DesignRobotTests.setUp(self)

    def test_separate_draft_endpoint_is_owner_scoped_and_does_not_invoke_models(self):
        self.project=self.turn(numbers=[1]);before=robot.load(self.store,self.actor,self.project['sessionId'])
        with ExitStack() as stack:
            stack.enter_context(patch.object(backend,'DATA_DIR',Path(self.temp.name)))
            stack.enter_context(patch.object(server,'auth_state',side_effect=lambda token:{'user':{'username':token,'role':'viewer' if token=='viewer' else 'admin'} if token else None}))
            ai=stack.enter_context(patch.object(backend,'invoke_ai_director_chat'))
            image=stack.enter_context(patch.object(backend,'start_ai_image_job'))
            httpd=ThreadingHTTPServer(('127.0.0.1',0),server.SkuBoardHandler)
            thread=threading.Thread(target=httpd.serve_forever,daemon=True);thread.start()
            def request(actor):
                conn=HTTPConnection(*httpd.server_address,timeout=10)
                try:
                    body={'sessionId':before['sessionId'],'revision':before['revision'],'requestId':'http-fork'}
                    headers={'Content-Type':'application/json'}
                    if actor:headers['Cookie']='sku_board_session='+actor
                    # Auth gates reject before reading JSON. An unread POST body
                    # can reset a closing HTTP/1.0 socket on Windows; exercise
                    # those gates with no body, and use real JSON for owner checks.
                    data='' if actor in {'','viewer'} else json.dumps(body)
                    conn.request('POST','/api/sku-board/design-robot/creative-draft',data,headers)
                    response=conn.getresponse();return response.status,json.loads(response.read())
                finally:conn.close()
            try:
                self.assertEqual(request('')[0],401);self.assertEqual(request('viewer')[0],403)
                self.assertEqual(request('bob')[0],400)
                status,response=request('alice');self.assertEqual(status,200,response)
                self.assertNotEqual(response['project']['sessionId'],before['sessionId'])
                self.assertEqual(response['project']['creativeDraftOf'],before['sessionId'])
                self.assertEqual(request('alice')[1]['project']['sessionId'],response['project']['sessionId'])
                self.assertEqual(robot.load(self.store,self.actor,before['sessionId']),before)
                ai.assert_not_called();image.assert_not_called()
            finally:httpd.shutdown();httpd.server_close();thread.join(2)


if __name__=='__main__':unittest.main()
