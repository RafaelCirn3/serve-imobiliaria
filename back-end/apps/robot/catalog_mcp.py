"""MCP contracts for administrative preparation; every write goes through the JWT API."""
import base64
from mcp.server.fastmcp import Image


def register_preparation_tools(server, request, catalog_operation):
    def read(action, **params):
        return request('GET', '/api/admin/robot/imoveis/administracao/', params={'acao': action, **params})

    def write(action, key, data, agent, correlation, **params):
        if not isinstance(data, dict) or set(data) & {'operacao','chave_idempotencia','agente','correlacao_id'}:
            raise ValueError('Reserved administrative payload fields.')
        return catalog_operation(action, key, **{**data, **params, 'agente': agent, 'correlacao_id': correlation or key})

    @server.tool()
    def robot_listar_imagens_imovel(imovel_id: int) -> dict:
        """List all linked photos with hashes, review, origin and dimensions."""
        return read('imagens', imovel_id=imovel_id)

    @server.tool()
    def robot_validar_galeria_imovel(imovel_id: int) -> dict:
        """Validate current gallery, integrity, order, cover and review."""
        return read('galeria', imovel_id=imovel_id)

    @server.tool()
    def robot_consultar_conteudo_empreendimento(imovel_id: int) -> dict:
        """Read versioned shared project content and sources."""
        return read('conteudo', imovel_id=imovel_id)

    @server.tool()
    def robot_validar_conteudo_empreendimento(imovel_id: int) -> dict:
        """Validate content structure and explicit documentary review; no automatic semantic approval."""
        return read('validar_conteudo', imovel_id=imovel_id)

    @server.tool()
    def robot_consultar_estoque_empreendimento(imovel_id: int) -> dict:
        """Read per-unit commercial evidence, validity and availability categories."""
        return read('estoque', imovel_id=imovel_id)

    @server.tool()
    def robot_consultar_grupo_publicacao(imovel_id: int) -> dict:
        """Read group membership, coherent gallery, content, price and area ranges."""
        return read('grupo', imovel_id=imovel_id)

    @server.tool()
    def robot_validar_agrupamento(imovel_id: int) -> dict:
        """Find duplicate units and fragmented groups. Suggestions never merge automatically."""
        return read('validar_agrupamento', imovel_id=imovel_id)

    @server.tool()
    def robot_simular_publicacao_grupo(imovel_id: int) -> dict:
        """Simulate public listing count, initial price, areas and rejected units."""
        return read('simular_grupo', imovel_id=imovel_id)

    @server.tool()
    def robot_diagnosticar_imovel(imovel_id: int) -> dict:
        """Read complete diagnosis with blocking, warning and informational issues and repair tools."""
        return read('diagnostico', imovel_id=imovel_id)

    @server.tool()
    def robot_preparar_publicacao(imovel_id: int) -> dict:
        """Build a preparation plan from existing sources, without approving evidence."""
        return read('preparar', imovel_id=imovel_id)

    @server.tool()
    def robot_visualizar_imagem_imovel(imovel_id: int, imagem_id: int) -> Image:
        """Return actual image bytes as native MCP image. Read SHA256 in the image listing before recording review."""
        data = read('visualizar_imagem', imovel_id=imovel_id, imagem_id=imagem_id)
        return Image(data=base64.b64decode(data['arquivo_base64']), format=data['formato'])

    @server.tool()
    def robot_editar_imagem_imovel(imovel_id: int, dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {imagem_id, campos:{categoria,legenda,ordem,imagem_capa}}."""
        return write('editar_imagem', chave_idempotencia, dados, agente, correlacao_id, imovel_id=imovel_id)

    @server.tool()
    def robot_reordenar_imagens_imovel(imovel_id: int, dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {imagem_ids:[all gallery IDs exactly once in presentation order]}."""
        return write('reordenar_imagens', chave_idempotencia, dados, agente, correlacao_id, imovel_id=imovel_id)

    @server.tool()
    def robot_definir_capa_imovel(imovel_id: int, dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {imagem_id}. Select one reviewed and intact cover."""
        return write('definir_capa', chave_idempotencia, dados, agente, correlacao_id, imovel_id=imovel_id)

    @server.tool()
    def robot_revisar_imagem_imovel(imovel_id: int, dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {imagem_id,resultado:aprovada|rejeitada,categoria,sha256,correspondencia,observacoes,evidencias:[{referencia,...}]}. Requires actual visual review."""
        return write('revisar_imagem', chave_idempotencia, dados, agente, correlacao_id, imovel_id=imovel_id)

    @server.tool()
    def robot_remover_imagem_imovel(imovel_id: int, dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {imagem_id,motivo}. Remove gallery link with audit; preserve storage for historical evidence."""
        return write('remover_imagem', chave_idempotencia, dados, agente, correlacao_id, imovel_id=imovel_id)

    @server.tool()
    def robot_editar_conteudo_empreendimento(imovel_id: int, dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {campos:{titulo,descricao,caracteristicas,diferenciais,infraestrutura,localizacao,descricao_fonte,fontes:[evidence IDs]}}. Invalidate prior approval."""
        return write('editar_conteudo', chave_idempotencia, dados, agente, correlacao_id, imovel_id=imovel_id)

    @server.tool()
    def robot_revisar_conteudo_empreendimento(imovel_id: int, dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {versao,evidencia_ids,correspondencia_fontes:true,sem_contradicoes:true,sem_afirmacoes_sem_fonte:true,observacoes}. Record explicit versioned documentary review."""
        return write('revisar_conteudo', chave_idempotencia, dados, agente, correlacao_id, imovel_id=imovel_id)

    @server.tool()
    def robot_registrar_evidencia_comercial(imovel_id: int, dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {origem,arquivo_ref,sha256,data_referencia:YYYY-MM-DD,valido_ate:ISO with timezone,localizador:{pagina|linha},informacoes:{...},documento_id?:UUID}. Evidence registration does not confirm stock."""
        return write('registrar_evidencia', chave_idempotencia, dados, agente, correlacao_id, imovel_id=imovel_id)

    @server.tool()
    def robot_revisar_estoque_empreendimento(imovel_id: int, dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {evidencia_id,disponibilidade:confirmada|tabela|sujeita_confirmacao|desconhecida|indisponivel,situacao:disponivel|vendida|alugada|reservada|desconhecida,correspondencia_unidade:true,observacoes}. Current confirmation requires unexpired evidence explicitly confirming availability."""
        return write('revisar_estoque', chave_idempotencia, dados, agente, correlacao_id, imovel_id=imovel_id)

    @server.tool()
    def robot_atualizar_dados_comerciais(imovel_id: int, dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {evidencia_id,campos:{valor,area_total,area_privativa,area_informada,valor_condominio,valor_iptu,condicoes_comerciais}}. Values must match registered source; preserve history."""
        return write('atualizar_comercial', chave_idempotencia, dados, agente, correlacao_id, imovel_id=imovel_id)

    @server.tool()
    def robot_revisar_agrupamento(imovel_id: int, dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {imovel_destino_id,confirmar_identidade:true,evidencia_ids}. Draft only; preserve histories and photos; never merge by name alone."""
        return write('revisar_agrupamento', chave_idempotencia, dados, agente, correlacao_id, imovel_id=imovel_id)

    @server.tool()
    def robot_publicar_grupo(imovel_id: int, dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {confirmar:true}. Revalidate every draft and return published, pending and preserved units separately."""
        return write('publicar_grupo', chave_idempotencia, dados, agente, correlacao_id, imovel_id=imovel_id)

    @server.tool()
    def robot_listar_pendencias_catalogo(pagina: int = 1) -> dict:
        """Read a page of administrative results; no writes or approvals."""
        return read('pendencias', pagina=pagina)

    @server.tool()
    def robot_listar_imoveis_elegiveis(pagina: int = 1) -> dict:
        """Read a page of administrative results; no writes or approvals."""
        return read('elegiveis', pagina=pagina)

    @server.tool()
    def robot_consultar_fila(pagina: int = 1) -> dict:
        """Read a page of administrative results; no writes or approvals."""
        return read('fila', pagina=pagina)

    @server.tool()
    def robot_consultar_tarefa(tarefa_id: str) -> dict:
        """Read persistent task state, attempts, progress, logs and outcome."""
        return read('tarefa', tarefa_id=tarefa_id)

    @server.tool()
    def robot_consultar_politicas_publicacao() -> dict:
        """Read policy proposals and approved versions. Policy approval is reserved to a human superuser in Django Admin."""
        return read('politicas')

    @server.tool()
    def robot_adicionar_imovel_fila(dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {tarefa:{tipo:importar|cadastrar|preparar|publicar|publicar_grupo,imovel_id?,origem,prioridade,dados:{unidade_id|campos|confirmar}}}."""
        return write('adicionar_fila', chave_idempotencia, dados, agente, correlacao_id)

    @server.tool()
    def robot_adicionar_lote_fila(dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {itens:[task objects]}. Add up to 100 tasks atomically."""
        return write('adicionar_lote', chave_idempotencia, dados, agente, correlacao_id)

    @server.tool()
    def robot_priorizar_tarefa(dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {tarefa_id,prioridade}. Running tasks cannot be modified."""
        return write('priorizar_tarefa', chave_idempotencia, dados, agente, correlacao_id)

    @server.tool()
    def robot_pausar_fila(dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {}. Pause future claims, preserving running work."""
        return write('pausar_fila', chave_idempotencia, dados, agente, correlacao_id)

    @server.tool()
    def robot_retomar_fila(dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {}. Resume single-slot processing."""
        return write('retomar_fila', chave_idempotencia, dados, agente, correlacao_id)

    @server.tool()
    def robot_cancelar_tarefa(dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {tarefa_id}. Cancel pending work with audit."""
        return write('cancelar_tarefa', chave_idempotencia, dados, agente, correlacao_id)

    @server.tool()
    def robot_reprocessar_tarefa(dados: dict, chave_idempotencia: str, agente: str = "", correlacao_id: str = "") -> dict:
        """dados: {tarefa_id}. Retry failed/partial/review tasks safely; recheck current permissions and validations."""
        return write('reprocessar_tarefa', chave_idempotencia, dados, agente, correlacao_id)
