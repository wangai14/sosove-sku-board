"""Real HTTP archive route, isolated temporary vault, no production server changes."""
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from sku_board import server


class KnowledgeHttpTests(unittest.TestCase):
    def test_auth_role_validation_and_pending_archive_over_real_http(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); root=base/'vault'/'生图策划知识库'; root.mkdir(parents=True)
            data=base/'data'; data.mkdir()
            (data/'obsidian_knowledge_settings.json').write_text(json.dumps({
                'enabled':True,'vaultPath':str(root.parent),'folder':root.name}),'utf-8')
            with patch.dict(os.environ,{'SKU_BOARD_DATA_DIR':str(data)}),patch.object(server,'auth_state',
                side_effect=lambda token:{'user':({'username':'fixture','role':token} if token else None)}):
                httpd=ThreadingHTTPServer(('127.0.0.1',0),server.SkuBoardHandler)
                thread=threading.Thread(target=httpd.serve_forever,daemon=True);thread.start()
                def request(actor, payload):
                    connection=HTTPConnection(*httpd.server_address,timeout=3)
                    try:
                        headers={'Content-Type':'application/json'}
                        if actor:headers['Cookie']='sku_board_session='+actor
                        connection.request('POST','/api/sku-board/obsidian-knowledge-archive',
                                           json.dumps(payload).encode(),headers)
                        response=connection.getresponse()
                        return response.status,json.loads(response.read())
                    finally:connection.close()
                try:
                    payload={'suiteKey':'jp-landing-page-25','title':'HTTP fixture',
                             'pages':[{'page':1,'title':'首图','scene':'User-authored composition'}]}
                    self.assertEqual(request('',payload)[0],401)
                    self.assertEqual(request('viewer',payload)[0],403)
                    self.assertEqual(request('admin',{'suiteKey':'wrong'})[0],400)
                    status,result=request('admin',payload)
                    self.assertEqual(status,200,result)
                    self.assertEqual(result['archive']['status'],'pending')
                    saved=root/result['archive']['path']
                    self.assertTrue(saved.is_file())
                    self.assertIn('status: pending',saved.read_text('utf-8'))
                    self.assertEqual(len(list((root/'06-项目复盘').glob('*.md'))),1)
                finally:
                    httpd.shutdown();httpd.server_close();thread.join(2)


if __name__=='__main__':unittest.main()
