import asyncio
import base64
import os
from unittest.mock import patch
import httpx
from django.test import SimpleTestCase
from .mcp_server import create_server
from .mcp_transport import StaffJWTMiddleware
from .mcp_auth_context import incoming_token


class GeneralMCPTests(SimpleTestCase):
    def test_general_tools_keep_legacy_names_and_forward_source_and_token(self):
        async def run():
            server=create_server()
            names={t.name for t in await server.list_tools()}
            self.assertTrue({'robot_enviar_resultado','robot_enviar_imagem','robot_ler_imagem','robot_obter_contrato','mga_extrair_tabela'}<=names)
            def respond(method,url,**kwargs):
                self.assertEqual(kwargs['headers']['Authorization'],'Bearer caller-token')
                self.assertTrue(url.endswith('/api/admin/robot/extracoes/resultado-externo/'))
                self.assertEqual(kwargs['json']['origem'],'Construtora qualquer')
                return httpx.Response(201,json={'id':'ok'})
            marker=incoming_token.set('caller-token')
            try:
                with patch('httpx.Client.request',side_effect=respond):
                    result=await server.call_tool('robot_enviar_resultado',{'nome':'table.csv','arquivo_base64':base64.b64encode(b'x').decode(),'origem':'Construtora qualquer','agente':'external-test','unidades':[]})
                    self.assertTrue(result)
            finally:incoming_token.reset(marker)
        asyncio.run(run())

    def test_http_middleware_requires_staff_and_keeps_token_in_request_scope(self):
        async def run():
            sent=[];observed=[]
            async def app(scope,receive,send):observed.append(incoming_token.get())
            async def send(message):sent.append(message)
            middleware=StaffJWTMiddleware(app)
            await middleware({'type':'http','headers':[]},None,send)
            self.assertEqual(sent[0]['status'],401)
            with patch('apps.robot.mcp_transport.valid_staff',return_value=True):
                await middleware({'type':'http','headers':[(b'authorization',b'Bearer user-A')]},None,send)
                await middleware({'type':'http','headers':[(b'authorization',b'Bearer user-B')]},None,send)
            self.assertEqual(observed,['user-A','user-B'])
            self.assertEqual(incoming_token.get(),'')
        asyncio.run(run())
