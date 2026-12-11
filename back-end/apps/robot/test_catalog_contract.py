import asyncio
from pathlib import Path
from django.test import SimpleTestCase
from unittest.mock import patch
import httpx
from .mcp_server import create_server
from .mcp_auth_context import incoming_token


class PreparationContractTests(SimpleTestCase):
    def test_all_preparation_tools_forward_the_current_jwt(self):
        async def run():
            server=create_server()
            tools={t.name:t for t in await server.list_tools()}
            import ast
            source=ast.parse(Path(__file__).with_name('catalog_mcp.py').read_text(encoding='utf-8-sig'))
            names=[node.name for node in ast.walk(source) if isinstance(node,ast.FunctionDef) and node.name.startswith('robot_')]
            self.assertEqual(len(names),35)
            marker=incoming_token.set('preparation-user')
            try:
                for name in names:
                    schema=tools[name].inputSchema
                    args={}
                    for key in schema.get('required',[]):
                        args[key]={'imovel_id':1,'imagem_id':2,'tarefa_id':'00000000-0000-0000-0000-000000000001',
                            'dados':{},'chave_idempotencia':'operation-1'}[key]
                    def respond(method,url,**kwargs):
                        self.assertEqual(kwargs['headers']['Authorization'],'Bearer preparation-user')
                        self.assertTrue(url.endswith('/administracao/') or url.endswith('/operar/'))
                        if method=='POST': self.assertEqual(kwargs['json']['chave_idempotencia'],'operation-1')
                        return httpx.Response(200,json={'arquivo_base64':'eA==','formato':'jpeg'} if name=='robot_visualizar_imagem_imovel' else {'ok':True})
                    with self.subTest(tool=name),patch('httpx.Client.request',side_effect=respond) as call:
                        result=await server.call_tool(name,args)
                        self.assertEqual(call.call_count,1)
                        if name=='robot_visualizar_imagem_imovel':
                            blocks=result[0] if isinstance(result,tuple) else result
                            self.assertTrue(any(getattr(b,'type',None)=='image' for b in blocks))
            finally: incoming_token.reset(marker)
        asyncio.run(run())
