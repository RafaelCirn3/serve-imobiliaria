"""Actual MCP tool -> HTTP JWT -> Django -> persistent audit integration."""
import asyncio
import os
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import LiveServerTestCase,override_settings
from rest_framework_simplejwt.tokens import RefreshToken
from apps.properties.models import Property,CatalogOperation
from .mcp_server import create_server
from .mcp_auth_context import incoming_token


@override_settings(SECRET_KEY='catalog-live-test-key-with-at-least-32-bytes')
class CatalogMCPIntegrationTests(LiveServerTestCase):
    reset_sequences = True
    def test_real_http_create_diagnosis_queue_and_publication_denial(self):
        user=get_user_model().objects.create_user(username='mcp-live',is_staff=True)
        token=str(RefreshToken.for_user(user).access_token)
        async def run():
            with patch.dict(os.environ,{'SERVE_API_URL':self.live_server_url}):
                server=create_server()
                marker=incoming_token.set(token)
                try:
                    await server.call_tool('robot_criar_imovel',{'campos':{'titulo':'MCP integration','descricao':'Source-based draft',
                        'tipo':'casa','finalidade':'venda','cidade':'Cabedelo','bairro':'Intermares'},'chave_idempotencia':'live-create'})
                    await server.call_tool('robot_diagnosticar_imovel',{'imovel_id':1})
                    await server.call_tool('robot_adicionar_imovel_fila',{'dados':{'tarefa':{'imovel_id':1,'tipo':'preparar'}},'chave_idempotencia':'live-queue'})
                    await server.call_tool('robot_validar_publicacao',{'imovel_id':1})
                    from mcp.server.fastmcp.exceptions import ToolError
                    with self.assertRaises(ToolError):
                        await server.call_tool('robot_publicar_imovel',{'imovel_id':1,'chave_idempotencia':'live-publish'})
                finally: incoming_token.reset(marker)
        asyncio.run(run())
        self.assertEqual(Property.objects.get().status,'rascunho')
        self.assertEqual(CatalogOperation.objects.count(),2)
