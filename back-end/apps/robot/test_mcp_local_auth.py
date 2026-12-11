import asyncio,json,os,tempfile
from pathlib import Path
from unittest.mock import patch
import httpx
from django.test import SimpleTestCase
from mcp.server.fastmcp.exceptions import ToolError
from .mcp_server import create_server


class LocalMCPAuthFileTests(SimpleTestCase):
    def test_local_stdio_refreshes_and_persists_tokens_without_config_secrets(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'auth.json';path.write_text(json.dumps({'access':'expired','refresh':'renewable'}))
            seen=[]
            def respond(method,url,**kwargs):
                if str(url)=='/api/auth/refresh/':
                    self.assertEqual(kwargs['json'],{'refresh':'renewable'})
                    return httpx.Response(200,json={'access':'fresh','refresh':'rotated'})
                authorization=kwargs['headers']['Authorization'];seen.append(authorization)
                return httpx.Response(401,json={'detail':'expired'}) if authorization=='Bearer expired' else httpx.Response(200,json={'total':1})
            with patch.dict(os.environ,{'SERVE_API_URL':'https://serve.test','SERVE_API_AUTH_FILE':str(path),'SERVE_MCP_HTTP':'0'}),patch('httpx.Client.request',side_effect=respond):
                asyncio.run(create_server().call_tool('robot_resumo_catalogo',{}))
            self.assertEqual(json.loads(path.read_text()),{'access':'fresh','refresh':'rotated'})
            self.assertEqual(seen,['Bearer expired','Bearer fresh','Bearer fresh'])

    def test_http_never_uses_local_auth_file_as_a_fallback(self):
        with patch.dict(os.environ,{'SERVE_MCP_HTTP':'1','SERVE_API_AUTH_FILE':'private-auth.json','SERVE_API_TOKEN':'local-token'}),patch('httpx.Client.request') as call:
            with self.assertRaises(ToolError): asyncio.run(create_server().call_tool('robot_resumo_catalogo',{}))
            call.assert_not_called()
