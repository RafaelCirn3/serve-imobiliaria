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
    def test_catalog_tools_forward_authenticated_requests(self):
        async def run():
            server = create_server()
            cases = {
                'robot_listar_imoveis': ({'pagina': 2, 'filtros': {'status': 'rascunho'}}, 'GET', '/api/admin/robot/imoveis/'),
                'robot_consultar_imovel': ({'imovel_id': 5}, 'GET', '/api/admin/robot/imoveis/5/'),
                'robot_buscar_duplicidades': ({'campos': {'empreendimento': 'Projeto'}}, 'GET', '/api/admin/robot/imoveis/duplicidades/'),
                'robot_criar_imovel': ({'campos': {'titulo': 'Projeto'}, 'chave_idempotencia': 'create'}, 'POST', '/api/admin/robot/imoveis/operar/'),
                'robot_editar_imovel': ({'imovel_id': 5, 'campos': {'valor': '100'}, 'chave_idempotencia': 'edit'}, 'POST', '/api/admin/robot/imoveis/operar/'),
                'robot_anexar_imagem_imovel': ({'imovel_id': 5, 'arquivo_base64': 'eA==', 'chave_idempotencia': 'image'}, 'POST', '/api/admin/robot/imoveis/operar/'),
                'robot_validar_publicacao': ({'imovel_id': 5}, 'GET', '/api/admin/robot/imoveis/5/validar-publicacao/'),
                'robot_publicar_imovel': ({'imovel_id': 5, 'chave_idempotencia': 'publish'}, 'POST', '/api/admin/robot/imoveis/operar/'),
                'robot_despublicar_imovel': ({'imovel_id': 5, 'chave_idempotencia': 'unpublish'}, 'POST', '/api/admin/robot/imoveis/operar/'),
            }
            self.assertEqual(len(await server.list_tools()), 61)
            marker = incoming_token.set('catalog-caller')
            try:
                for name, (arguments, method, path) in cases.items():
                    def respond(actual_method, url, **kwargs):
                        self.assertEqual(actual_method, method)
                        self.assertTrue(url.endswith(path))
                        self.assertEqual(kwargs['headers']['Authorization'], 'Bearer catalog-caller')
                        if method == 'POST':
                            self.assertEqual(kwargs['json']['chave_idempotencia'], arguments['chave_idempotencia'])
                        return httpx.Response(200, json={'ok': True})
                    with self.subTest(tool=name), patch('httpx.Client.request', side_effect=respond):
                        await server.call_tool(name, arguments)
                with patch('httpx.Client.request', return_value=httpx.Response(200, json={'total': 1})) as call:
                    await server.call_tool('robot_resumo_catalogo', {})
                    self.assertEqual(call.call_count, 2)
            finally:
                incoming_token.reset(marker)
        asyncio.run(run())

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
