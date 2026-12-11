"""MCP stdio local: ferramentas usam a API autenticada da Serve."""

import base64
import os
import json
import re
from threading import Lock
from .mcp_auth_context import incoming_token

import httpx
from mcp.server.fastmcp import FastMCP, Image



def create_server():
    from mcp.server.transport_security import TransportSecuritySettings
    hosts=os.environ.get('SERVE_MCP_HOSTS','127.0.0.1:* localhost:* servenegociosimobiliarios.com.br').split()
    server = FastMCP("SERVE — tabelas e imagens",stateless_http=True,json_response=True,
        max_request_body_size=48*1024*1024,transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,allowed_hosts=hosts,
            allowed_origins=['https://'+host for host in hosts if '*' not in host]))
    base_url = os.environ.get("SERVE_API_URL", "http://127.0.0.1:8000").rstrip("/")
    local_auth_lock = Lock()

    def request(method, path, **kwargs):
        auth_file = os.environ.get('SERVE_API_AUTH_FILE', '')
        if os.environ.get('SERVE_MCP_HTTP') != '1' and not incoming_token.get() and auth_file:
            from .local_api import RobotApiClient, RobotApiError
            # Read the latest receipt inside the lock so concurrent tools cannot race refresh rotation.
            with local_auth_lock:
                try:
                    client = RobotApiClient(base_url, auth_file=auth_file)
                    try:
                        response = client.request(method, path, **kwargs)
                    finally:
                        client.close()
                except (OSError, ValueError, RobotApiError):
                    raise ValueError('Não foi possível usar a autenticação local; confira o arquivo e o login administrativo.') from None
                if response.status_code >= 400:
                    detail = response.text[:1500] if response.headers.get('content-type','').startswith('application/json') else 'Confira campos e permissões.'
                    raise ValueError(f'API Serve retornou HTTP {response.status_code}: {detail}')
                return response.json()
        token = incoming_token.get() if os.environ.get('SERVE_MCP_HTTP')=='1' else (incoming_token.get() or os.environ.get("SERVE_API_TOKEN", ""))
        if not token:
            raise ValueError("Configure SERVE_API_TOKEN com JWT de administrador.")
        if not base_url.startswith("https://") and not base_url.startswith(("http://127.0.0.1:", "http://localhost:")) and base_url!='http://api:8000':
            raise ValueError("Use HTTPS para conectar a uma API remota.")
        headers={"Authorization": f"Bearer {token}"}
        if base_url=='http://api:8000':
            headers.update(Host=os.environ.get('SERVE_API_HOST','servenegociosimobiliarios.com.br'),**{'X-Forwarded-Proto':'https'})
        with httpx.Client(timeout=180, follow_redirects=False) as client:
            response = client.request(method, base_url + path, headers=headers, **kwargs)
        if response.status_code >= 400:
            # Nenhuma exceção do cliente HTTP contendo headers é exposta ao host.
            raise ValueError(f"API Serve retornou HTTP {response.status_code}: {response.text[:1500] if response.headers.get('content-type','').startswith('application/json') else 'Confira campos e permissões.'}")
        return response.json()

    @server.tool()
    def mga_consultar_sincronizacao() -> dict:
        """Consulta andamento e resultado da sincronização completa MGA: imóveis, imagens e pendências."""
        return request("GET", "/api/admin/robot/mga/extracoes/sincronizacao/")

    @server.tool()
    def mga_extrair_tabela(nome: str, arquivo_base64: str, contexto: dict | None = None, salvar: bool = False) -> dict:
        """Extrai PDF/PNG/JPEG MGA. Por padrão só antecipa dados; salvar cria candidatos, nunca anúncios."""
        import json

        if len(arquivo_base64) > 21 * 1024 * 1024:
            raise ValueError("Arquivo maior que 15 MB.")
        content = base64.b64decode(arquivo_base64, validate=True)
        return request("POST", "/api/admin/robot/mga/extracoes/", files={"arquivo": (nome, content)},
                       data={"contexto": json.dumps(contexto or {}), "preview": str(not salvar).lower()})

    @server.tool()
    def mga_consultar_extracao(extracao_id: str) -> dict:
        """Consulta campos, evidências, pendências e imóveis associados a uma extração."""
        from uuid import UUID

        identifier = str(UUID(extracao_id))
        return request("GET", f"/api/admin/robot/mga/extracoes/{identifier}/")

    @server.tool()
    def mga_revisar_unidade(unidade_id: int, campos: dict, aprovar: bool = False) -> dict:
        """Registra correções e aprovação explícita de OCR ou campos ausentes."""
        return request("PATCH", f"/api/admin/robot/mga/unidades/{int(unidade_id)}/", json={"fields": campos, "approve": aprovar})

    @server.tool()
    def mga_importar_rascunho(unidade_id: int) -> dict:
        """Cria rascunho de unidade validada. Repetição não duplica nem altera imóvel existente."""
        return request("POST", f"/api/admin/robot/mga/unidades/{int(unidade_id)}/importar/")

    def identifier(value):
        from uuid import UUID
        return str(UUID(value))

    @server.tool()
    def robot_listar_extracoes(pagina:int=1)->dict:
        """Lista extrações de todas as fontes disponíveis no servidor, incluindo as conciliadas pelo robô e enviadas por IA externa."""
        if pagina<1:raise ValueError('Página deve ser positiva.')
        data=request('GET',f'/api/admin/robot/extracoes/?page={pagina}')
        for document in data.get('results',[]):
            units=document.pop('units',[])
            document['quantidade_unidades']=len(units)
        return data

    @server.tool()
    def robot_obter_contrato()->dict:
        """Consulta os campos aceitos, tipos, formato de unidades e regras de anexos antes de enviar dados de qualquer construtora."""
        return request('GET','/api/admin/robot/extracoes/contrato/')

    @server.tool()
    def robot_extrair_tabela(nome:str,arquivo_base64:str,contexto:dict|None=None,source_folder_id:str='',perfil:str='generico',salvar:bool=False)->dict:
        """Lê PDF/PNG/JPEG/XLSX/CSV de qualquer origem. Prévia padrão; salvar cria candidatos privados, nunca publica. Informe source_folder_id e perfil vazio para despacho por fonte cadastrada."""
        if len(arquivo_base64)>45*1024*1024:raise ValueError('Arquivo excede limite de 32 MB.')
        content=base64.b64decode(arquivo_base64,validate=True)
        data={'contexto':json.dumps(contexto or {}),'preview':str(not salvar).lower(),'source_folder_id':source_folder_id}
        if perfil:data['perfil']=perfil
        return request('POST','/api/admin/robot/extracoes/',files={'arquivo':(nome,content)},data=data)

    @server.tool()
    def robot_enviar_resultado(nome:str,arquivo_base64:str,origem:str,agente:str,unidades:list[dict],referencia_externa:str='')->dict:
        """Recebe campos identificados por IA externa, de qualquer construtora, sem parser local. unidades=[{fields:{empreendimento,unidade,tipo,finalidade,valor,cidade,bairro,uf,...},page:1,excerpt:'trecho da fonte'}]. valor é total decimal; áreas total e privativa separadas. Fonte original obrigatória. Cria extração privada e pendências; não aprova nem publica."""
        return request('POST','/api/admin/robot/extracoes/resultado-externo/',json={
            'nome':nome,'arquivo_base64':arquivo_base64,'origem':origem,'agente':agente,
            'unidades':unidades,'referencia_externa':referencia_externa})

    @server.tool()
    def robot_consultar_extracao(extracao_id:str,pagina_unidades:int=1)->dict:
        """Retorna unidades, evidências e pendências de qualquer origem em páginas de 50 unidades, para não exceder o contexto da IA."""
        if pagina_unidades<1:raise ValueError('Página deve ser positiva.')
        data=request('GET',f'/api/admin/robot/extracoes/{identifier(extracao_id)}/')
        units=data.get('units',[]);start=(pagina_unidades-1)*50
        data['units']=units[start:start+50]
        data['paginacao_unidades']={'total':len(units),'pagina':pagina_unidades,'proxima':pagina_unidades+1 if start+50<len(units) else None}
        return data

    @server.tool()
    def robot_revisar_unidade(unidade_id:int,campos:dict,aprovar:bool=False)->dict:
        """Registra correções dos campos e revisão explícita. A aprovação da linha não publica imóvel ou confirma estoque."""
        return request('PATCH',f'/api/admin/robot/unidades/{int(unidade_id)}/',json={'fields':campos,'approve':aprovar})

    @server.tool()
    def robot_importar_rascunho(unidade_id:int)->dict:
        """Importa candidato validado como rascunho. Repetições preservam imóveis existentes."""
        return request('POST',f'/api/admin/robot/unidades/{int(unidade_id)}/importar/')

    @server.tool()
    def robot_enviar_imagem(extracao_id:str,nome:str,arquivo_base64:str,escopo:str='documento',unidade_id:int|None=None,legenda:str='')->dict:
        """Recebe JPEG/PNG/WebP/HEIC em anexo privado para análise da IA. escopo documento: screenshot/planta, nunca galeria; empreendimento: área comum comprovada; unidade: interior específico, exige unidade_id. Anexar não publica."""
        return request('POST',f'/api/admin/robot/extracoes/{identifier(extracao_id)}/anexos/',json={
            'nome':nome,'arquivo_base64':arquivo_base64,'escopo':escopo,'unidade_id':unidade_id,'legenda':legenda})

    @server.tool()
    def robot_listar_imagens(extracao_id:str)->list:
        """Lista os anexos privados disponíveis para a IA analisar."""
        return request('GET',f'/api/admin/robot/extracoes/{identifier(extracao_id)}/anexos/')

    @server.tool()
    def robot_ler_imagem(extracao_id:str,sha256:str)->Image:
        """Entrega o conteúdo visual do anexo privado à IA como imagem MCP nativa."""
        if not re.fullmatch('[a-f0-9]{64}',sha256):raise ValueError('SHA256 inválido.')
        data=request('GET',f'/api/admin/robot/extracoes/{identifier(extracao_id)}/anexos/{sha256}/')
        return Image(data=base64.b64decode(data['arquivo_base64']),format='jpeg')

    @server.tool()
    def robot_anexar_imagem_ao_rascunho(unidade_id:int,sha256:str,confirmar_vinculo:bool=False)->dict:
        """Vincula foto de empreendimento/unidade a seu rascunho importado. Exige confirmação de identidade; mantém vistoria pendente, limita a dez e não altera publicados."""
        return request('POST',f'/api/admin/robot/unidades/{int(unidade_id)}/anexar-imagem/',json={'sha256':sha256,'confirmar_vinculo':confirmar_vinculo})

    @server.tool()
    def robot_listar_imoveis(pagina:int=1, filtros:dict|None=None)->dict:
        """Lista imóveis administrativos, publicados e rascunhos, com filtros e paginação."""
        if pagina < 1: raise ValueError('Página deve ser positiva.')
        return request('GET','/api/admin/robot/imoveis/',params={**(filtros or {}),'page':pagina})

    @server.tool()
    def robot_consultar_imovel(imovel_id:int)->dict:
        """Consulta cadastro administrativo completo e URLs de suas imagens."""
        return request('GET',f'/api/admin/robot/imoveis/{int(imovel_id)}/')

    @server.tool()
    def robot_buscar_duplicidades(campos:dict,pagina:int=1)->dict:
        """Busca identidade de unidade existente por empreendimento/unidade/torre/finalidade/cidade/UF ou título/endereço."""
        return request('GET','/api/admin/robot/imoveis/duplicidades/',params={**campos,'page':pagina})

    def catalog_operation(operation,key,**payload):
        return request('POST','/api/admin/robot/imoveis/operar/',json={
            'operacao':operation,'chave_idempotencia':key,**payload})

    @server.tool()
    def robot_criar_imovel(campos:dict,chave_idempotencia:str)->dict:
        """Cria somente rascunho; rejeita duplicidades. Reutilize a chave apenas para repetir o mesmo pedido."""
        return catalog_operation('criar',chave_idempotencia,campos=campos)

    @server.tool()
    def robot_editar_imovel(imovel_id:int,campos:dict,chave_idempotencia:str)->dict:
        """Edita rascunho pelas regras administrativas. Status exige ferramenta explícita."""
        return catalog_operation('editar',chave_idempotencia,imovel_id=imovel_id,campos=campos)

    @server.tool()
    def robot_anexar_imagem_imovel(imovel_id:int,arquivo_base64:str,chave_idempotencia:str,legenda:str='')->dict:
        """Normaliza e vincula foto a rascunho, com hash e vistoria pendente. Não aprova mídia."""
        return catalog_operation('imagem',chave_idempotencia,imovel_id=imovel_id,arquivo_base64=arquivo_base64,legenda=legenda)

    @server.tool()
    def robot_validar_publicacao(imovel_id:int)->dict:
        """Verifica campos, mídia, duplicidades e comprovação de estoque. Não publica nem aprova."""
        return request('GET',f'/api/admin/robot/imoveis/{int(imovel_id)}/validar-publicacao/')

    @server.tool()
    def robot_publicar_imovel(imovel_id:int,chave_idempotencia:str)->dict:
        """Publica com autorização administrativa e revalidação transacional de todas as pendências."""
        return catalog_operation('publicar',chave_idempotencia,imovel_id=imovel_id)

    @server.tool()
    def robot_despublicar_imovel(imovel_id:int,chave_idempotencia:str)->dict:
        """Retorna imóvel ao estado de rascunho e registra auditoria."""
        return catalog_operation('despublicar',chave_idempotencia,imovel_id=imovel_id)

    @server.tool()
    def robot_resumo_catalogo()->dict:
        """Consulta indicadores administrativos e públicos, sem alterar o catálogo."""
        return {'administrativo':request('GET','/api/admin/imoveis/resumo/'),
                'publico':request('GET','/api/imoveis/resumo-publico/')}

    from .catalog_mcp import register_preparation_tools
    register_preparation_tools(server, request, catalog_operation)

    return server


if __name__ == "__main__":
    import sys
    if '--http' in sys.argv:
        from .mcp_transport import run_http
        run_http(create_server())
    else:
        create_server().run(transport="stdio")
