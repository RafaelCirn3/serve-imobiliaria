# MCP geral da SERVE

O MCP aceita qualquer construtora ou origem comercial. Uma IA externa pode identificar os campos e enviá-los com o arquivo original, sem usar o parser MGA, o robô local ou arquivos da máquina do operador.

## Conexão remota

- Transporte: MCP Streamable HTTP, com respostas JSON pelo SDK oficial Python.
- Endpoint: `https://servenegociosimobiliarios.com.br/api/admin/robot/mcp/`.
- Autorização: `Authorization: Bearer <JWT de membro ativo da equipe>`, em todas as requisições. Use os endpoints existentes de login/renovação; o MCP não cria credenciais nem dispensa expiração.
- O cliente precisa permitir cabeçalho Bearer personalizado. Não foi implementado um fluxo OAuth de cadastro automático de conectores.
- O serviço `mcp` roda no servidor. A rota autenticada da API encaminha ao serviço interno; não exige modificar o Nginx da máquina nem abrir uma porta pública adicional.

O modo local continua em `back-end/robot-mcp.cmd`, com `SERVE_API_URL` e `SERVE_API_TOKEN`. O iniciador e ferramentas `mga_*` permanecem como compatibilidade. Os arquivos privados usam o volume persistente `robot_documents`, separado da mídia pública e incluído no plano de backup do operador.

## Ferramentas

| Ferramenta | Operação |
| --- | --- |
| `robot_obter_contrato` | Campos aceitos, tipos de imóvel e formato de envio |
| `robot_listar_extracoes` | Lista paginada de todas as fontes carregadas no servidor |
| `robot_extrair_tabela` | Leitura nativa/OCR de PDF, imagem, XLSX ou CSV; prévia padrão; perfil genérico ou despacho por fonte |
| `robot_enviar_resultado` | Campos identificados por IA externa, de qualquer origem, com arquivo original, página e trecho |
| `robot_consultar_extracao` | Unidades, pendências e vínculos administrativos, em páginas de 50 unidades |
| `robot_revisar_unidade` | Correções e revisão explícita de candidato |
| `robot_importar_rascunho` | Importação idempotente, preservando registros existentes |
| `robot_enviar_imagem` | Anexo privado para análise; escopo documento, empreendimento ou unidade |
| `robot_listar_imagens` | Consulta dos anexos disponíveis |
| `robot_ler_imagem` | Conteúdo visual entregue como imagem MCP nativa à IA |
| `robot_anexar_imagem_ao_rascunho` | Vinculação confirmada à galeria do rascunho, mantendo vistoria pendente |

Envio externo exige `nome`, `arquivo_base64`, `origem`, `agente` e `unidades`. Cada unidade contém `fields`, `page` e `excerpt`. Consulte o contrato antes de enviar. Valores totais usam decimal, como `500000.12`; área total e privativa são campos separados. Status/publicação não são campos aceitos.

Os limites do proxy público também se aplicam ao JSON/base64. No proxy atual de 12 MB, prefira arquivos de até 7 MB e reduza o lote de unidades se necessário. Para documentos maiores, envie recortes de páginas mantendo a origem e a referência externa; a API nativa aceita PDF até 32 MB quando o limite do proxy permitir. A submissão de resultados aceita até 1.500 unidades por requisição. Imagens são verificadas e normalizadas; o hash original e o normalizado ficam registrados.

## Regras preservadas

Resultados externos são propostas não verificadas independentemente: recebem pendências e não aprovam estoque, preço, mídia ou publicação. Agente, usuário autenticado, hash, página e trecho acompanham a extração. Submissões iguais não duplicam a extração; interpretações diferentes geram versões, sem substituir a anterior.

Screenshots e plantas com escopo `documento` nunca entram na galeria. Interiores de unidade exigem o ID da unidade da mesma extração. Imagens comuns exigem extração de um único empreendimento. O vínculo é explícito, limitado a dez fotos e permitido somente em rascunhos; anúncios publicados permanecem protegidos nesse fluxo.

As rotas REST correspondentes ficam sob `/api/admin/robot/extracoes/` e `/api/admin/robot/unidades/`, incluindo `resultado-externo/`, `contrato/`, `<id>/anexos/` e `<id>/anexar-imagem/`. Todas exigem equipe autorizada. Originais e anexos não são publicados em `/media/`.

As evidências já conciliadas podem ser levadas ao servidor com `python manage.py enviar-evidencias --input-report <relatorio> --output <comprovante> --api-url <url> --auth-file <arquivo-privado> --aplicar`. Sem `--aplicar`, gera prévia. O comando cria apenas extrações e candidatos privados; não cria imóveis nem altera os publicados. As páginas enviadas conservam texto e proveniência, sem repetir toda a camada de coordenadas do OCR; os arquivos originais do levantamento permanecem preservados.

## Catálogo administrativo pelo MCP — evolução de 11/12/2026

Dez ferramentas adicionais usam `/api/admin/robot/imoveis/`. Elas exigem o JWT do usuário ativo com `is_staff`, conferido novamente pela API; o processo MCP não recebe privilégios próprios. O servidor oferece 26 ferramentas, incluindo as anteriores.

| Ferramenta | Entrada e comportamento |
| --- | --- |
| `robot_listar_imoveis` | `pagina`, `filtros`: mesmos filtros administrativos de status, cidade, bairro, tipo, finalidade e valores; busca textual por `search` |
| `robot_consultar_imovel` | `imovel_id`: campos do `AdminPropertySerializer` e imagens com URLs |
| `robot_buscar_duplicidades` | `campos`, `pagina`: empreendimento sem unidade lista cadastros relacionados; com unidade compara empreendimento, unidade, torre, finalidade, cidade e UF; sem empreendimento/unidade usa título, cidade, endereço e finalidade |
| `robot_criar_imovel` | `campos`, `chave_idempotencia`: cria somente rascunho, rejeitando identidade existente |
| `robot_editar_imovel` | `imovel_id`, `campos`, `chave_idempotencia`: valida no serializer administrativo, preserva cálculo do agrupamento; exige despublicar antes de editar publicados |
| `robot_anexar_imagem_imovel` | `imovel_id`, `arquivo_base64`, `chave_idempotencia`, `legenda`: normaliza foto até 10 MB, deduplica pelo hash normalizado, limita a dez e mantém vistoria pendente |
| `robot_validar_publicacao` | `imovel_id`: diagnóstico atual de campos, duplicidades, preço, área, endereço, galeria e conteúdo/estoque aprovado |
| `robot_publicar_imovel` | `imovel_id`, `chave_idempotencia`: repete validação dentro da transação; pendências impedem publicação |
| `robot_despublicar_imovel` | `imovel_id`, `chave_idempotencia`: retorna a rascunho com auditoria |
| `robot_resumo_catalogo` | indicadores administrativos e resumo público com agrupamento existente |

Operações de escrita REST: `POST /api/admin/robot/imoveis/operar/`, com `operacao` (`criar`, `editar`, `imagem`, `publicar`, `despublicar`) e os argumentos correspondentes. `status` não é aceito em `campos`. Campos desconhecidos ou somente de leitura são rejeitados. Consulta prévia: `GET /api/admin/robot/imoveis/<id>/validar-publicacao/`. O contrato retornado por `robot_obter_contrato` inclui `catalog` versão `admin-catalog-1`.

A chave de idempotência tem de 1 a 128 caracteres e é exclusiva por usuário. Repetir a mesma chave e o mesmo pedido devolve o comprovante original, sem nova escrita; reutilizá-la com outro conteúdo retorna 409. O comprovante é histórico: consulte novamente o imóvel para conhecer seu estado atual. Falhas de validação não consomem a chave. Um bloqueio persistente serializa as mutações deste novo endpoint entre processos antes de verificar identidade e gravar. Ele não substitui as regras dos demais importadores e rotas administrativas.

`CatalogOperation` registra usuário, data, operação, ID do imóvel e snapshots antes/depois, com as imagens associadas. A auditoria não armazena JWT nem base64 recebido e pode ser consultada em modo somente leitura no Django Admin. A migração `0017` cria a auditoria e o bloqueio; não modifica imóveis existentes.

A publicação exige seis a dez fotos com hash conferido no armazenamento, categorias e ordem válidas, capa de fachada e vistoria concluída. Também exige conteúdo de empreendimento com descrição aprovada e estoque aprovado dentro da vigência. Cadastros sem agrupamento/comprovação de estoque recebem pendência; este endpoint não cria comprovação nem aprova conteúdo ou mídia automaticamente. Alterações de conteúdo e revisão de mídia continuam nos fluxos administrativos existentes. A despublicação atua no ID informado: outras unidades publicadas do mesmo grupo podem manter o anúncio público.

As respostas dessas ferramentas são administrativas e podem conter origem comercial. As rotas públicas continuam usando seus serializers e a remoção de nomes comerciais existentes. Nenhuma ferramenta autoriza automaticamente publicação por ter criado, editado ou anexado uma foto.

Por orientação do usuário, esta rodada não inclui implantação na VPS. As verificações de integração são locais; os containers de produção precisam ser reconstruídos e a migração aplicada em uma implantação futura.

## Preparação administrativa completa — contrato `admin-catalog-2`

Esta evolução acrescenta 35 ferramentas (61 no servidor), mantendo as anteriores. O contrato com os schemas reais está em [mcp-contrato-admin-catalog-2.json](mcp-contrato-admin-catalog-2.json), exportado pelo próprio servidor com `python manage.py exportar_contrato_mcp --output ../docs/mcp-contrato-admin-catalog-2.json`.

As consultas novas usam `GET /api/admin/robot/imoveis/administracao/?acao=<acao>&imovel_id=<id>`. As escritas continuam em `POST /api/admin/robot/imoveis/operar/`, com `operacao`, `chave_idempotencia`, `agente` e `correlacao_id`. Nenhuma usa credenciais próprias do worker ou contorna a autorização por equipe. Os parâmetros MCP de escrita são `imovel_id`, `dados`, `chave_idempotencia`, `agente` e `correlacao_id`; ferramentas da fila recebem somente `dados` e os metadados. `dados` contém os campos da operação abaixo. O schema de cada ferramenta descreve esse objeto.

| Área | Ferramentas e operações |
| --- | --- |
| Imagens | `robot_listar_imagens_imovel` (`imagens`), `robot_visualizar_imagem_imovel` (`visualizar_imagem`), `robot_editar_imagem_imovel` (`editar_imagem`), `robot_reordenar_imagens_imovel` (`reordenar_imagens`), `robot_definir_capa_imovel` (`definir_capa`), `robot_revisar_imagem_imovel` (`revisar_imagem`), `robot_remover_imagem_imovel` (`remover_imagem`), `robot_validar_galeria_imovel` (`galeria`) |
| Conteúdo | `robot_consultar_conteudo_empreendimento` (`conteudo`), `robot_editar_conteudo_empreendimento` (`editar_conteudo`), `robot_validar_conteudo_empreendimento` (`validar_conteudo`), `robot_revisar_conteudo_empreendimento` (`revisar_conteudo`) |
| Comercial | `robot_consultar_estoque_empreendimento` (`estoque`), `robot_registrar_evidencia_comercial` (`registrar_evidencia`), `robot_revisar_estoque_empreendimento` (`revisar_estoque`), `robot_atualizar_dados_comerciais` (`atualizar_comercial`) |
| Agrupamento | `robot_consultar_grupo_publicacao` (`grupo`), `robot_validar_agrupamento` (`validar_agrupamento`), `robot_revisar_agrupamento` (`revisar_agrupamento`), `robot_simular_publicacao_grupo` (`simular_grupo`), `robot_publicar_grupo` (`publicar_grupo`) |
| Diagnóstico | `robot_listar_pendencias_catalogo` (`pendencias`), `robot_diagnosticar_imovel` (`diagnostico`), `robot_listar_imoveis_elegiveis` (`elegiveis`), `robot_preparar_publicacao` (`preparar`) |
| Fila | `robot_adicionar_imovel_fila` (`adicionar_fila`), `robot_adicionar_lote_fila` (`adicionar_lote`), `robot_consultar_fila` (`fila`), `robot_consultar_tarefa` (`tarefa`), `robot_priorizar_tarefa` (`priorizar_tarefa`), `robot_pausar_fila` (`pausar_fila`), `robot_retomar_fila` (`retomar_fila`), `robot_cancelar_tarefa` (`cancelar_tarefa`), `robot_reprocessar_tarefa` (`reprocessar_tarefa`) |
| Políticas | `robot_consultar_politicas_publicacao` (`politicas`) |

### Revisão de mídia e integridade

A listagem administrativa inclui dimensões, tamanho, hash, origem e o registro de vistoria. A visualização devolve os bytes reais como `ImageContent` MCP. Para revisar, informe `imagem_id`, `sha256` efetivamente visualizado, `resultado` (`aprovada`/`rejeitada`), `categoria`, `correspondencia`, `observacoes` e `evidencias: [{referencia: "arquivo/página", ...}]`. Hash divergente, imagem duplicada ou ausência de confirmação impede aprovação. Categorias `planta`, `documento` e `inadequada` podem ser registradas para classificação e remoção; não são fotos publicáveis.

Editar categoria invalida a vistoria anterior. Categoria, legenda, ordem e capa não alteram bytes nem procedência. Reordenar exige todos os IDs, uma única vez, em ordem compatível com apresentação principal, lazer/infraestrutura e internos. Definir capa verifica integridade e revisão e remove as demais capas na mesma transação. Remover exige motivo e retira o vínculo da galeria; o arquivo é preservado no armazenamento conforme o comportamento administrativo existente, para histórico/backup.

Em perfis novos aprovados, uma unidade sem galeria pode usar a galeria comum de outra unidade do mesmo grupo comercial. Só são compartilhadas galerias sem interiores privados; não há mistura de fotos de diferentes unidades. O diagnóstico informa `fonte_imovel_id`. Na publicação, os vínculos revisados são materializados na unidade publicada, preservando hashes, bytes e procedência, sem publicar o rascunho de origem. Edições posteriores nesse rascunho não mudam a galeria publicada. Imagens pendentes nunca são aprovadas pelo simples anexo.

### Conteúdo e comprovação documental

`PublicationContent` continua sendo o conteúdo compartilhado. Passa a ter título, características, diferenciais, infraestrutura, localização, fontes registradas e revisão por versão. Alterar conteúdo invalida a aprovação e incrementa a versão. A revisão recebe `versao`, `evidencia_ids`, `correspondencia_fontes`, `sem_contradicoes`, `sem_afirmacoes_sem_fonte`, `observacoes` e, opcionalmente, `resultado` (`aprovado` ou `rejeitado`). Rejeição exige observações. Aprovação exige as três confirmações verdadeiras, todas as fontes e correspondência do hash da descrição.

A validação verifica estrutura, versão, fontes e nomes comerciais indevidos. Ela não afirma ter interpretado semanticamente um PDF: a correspondência, contradições e fundamentação são verificadas por quem realiza a revisão explícita, com usuário, data, versão e evidências registrados. Os documentos privados permanecem nos fluxos existentes de extração/anexos. As respostas públicas continuam removendo nomes comerciais; as novas fontes e revisões nunca são serializadas para clientes.

### Estoque, vigência e histórico comercial

Registrar evidência exige `origem`, `arquivo_ref`, `sha256`, `data_referencia`, `localizador` com página ou linha e `informacoes` extraídas; `valido_ate` inclui fuso. `documento_id`, quando informado, deve corresponder ao hash do `TableImport` privado. Referências externas/Drive são declarações documentais do revisor; não há busca arbitrária de URLs nem confirmação automática de seu conteúdo.

Revisar estoque é por unidade e recebe `evidencia_id`, `disponibilidade` (`confirmada`, `tabela`, `sujeita_confirmacao`, `desconhecida`, `indisponivel`), `situacao` (`disponivel`, `vendida`, `alugada`, `reservada`, `desconhecida`) e `correspondencia_unidade: true`. Uma confirmação exige evidência vigente com `informacoes.disponibilidade_confirmada: true`. Tabela histórica permanece histórica. Unidades vendidas, alugadas ou reservadas são indisponíveis e impedem publicação. A consulta retorna as categorias separadas, vigência, origem, data e responsável. O agregado existente de estoque só é aprovado quando as unidades estão individualmente confirmadas ou indisponíveis, com vigência conservadora.

Atualizar dados comerciais exige que cada valor recebido corresponda a `informacoes` da evidência identificada. O serializer administrativo valida campos; valores anteriores e data da referência ficam na auditoria. A alteração devolve a disponibilidade ao estado sujeito a confirmação.

Pendências antigas da extração não são apagadas. Após revisar a linha pela ferramenta existente, `revisar_estoque` pode receber `pendencias_resolvidas: [{codigo, motivo, campos: [...]}]`. Cada campo deve estar comprovado na evidência e coincidir com o cadastro. A resolução é vinculada ao ID da linha e aos valores revisados; mudança desses valores ou nova fonte exige nova revisão. Pendências comerciais exigem confirmação vigente ou política explicitamente aprovada de referência documental.

### Políticas de publicação administráveis

As migrations `0018` a `0020` acrescentam estruturas e três **propostas não aprovadas**: `individual-v1`, `terreno-v1` e `empreendimento-v1`. Não alteram imóveis nem aprovações existentes. Os validadores anteriores permanecem como regra de compatibilidade para cadastros sem perfil.

A política é associada por `perfil_publicacao` no serializer administrativo. Define tipos aplicáveis, necessidade de agrupamento, quantidade de fotos, categorias, categorias de capa, regra de estoque e exigência de conteúdo compartilhado. A proposta individual cobre apartamentos, casas/usados, flats, studios, coberturas e outros imóveis avulsos; a de terreno/lote usa lote, acesso e infraestrutura, com três a dez fotos e sem interiores obrigatórios; a coletiva exige conteúdo revisado e estoque por unidade. Nenhuma entra em vigor antes da aprovação explícita.

**Decisão reservada à revisão humana:** somente um superusuário pode aprovar/revogar uma política no Django Admin. A ação registra auditoria. Configurações aprovadas são imutáveis; mudanças exigem nova versão/código. O MCP pode consultar e selecionar uma política, mas não aprová-la. Assim, mudanças de requisitos são regras de negócio revisáveis, e não exceções silenciosas.

Uma nova política pode admitir `estoque: referencia_documentada`. Nela, evidência de tabela ou situação sujeita a confirmação pode fundamentar a referência comercial, sem converter disponibilidade em confirmação atual. A API, os cards e a ficha exibem aviso de que valores e disponibilidade estão sujeitos à confirmação. A vedação a unidades sabidamente indisponíveis permanece em qualquer perfil.

### Agrupamento e publicação controlada

A validação aponta duplicidades exatas e possíveis fragmentações, divergências de nome, origem e endereço. Semelhança só gera sugestão. Corrigir associação exige `imovel_destino_id`, `confirmar_identidade: true` e evidências, mantendo cidade/UF/finalidade. O rascunho recebe a identidade comercial conciliada; referências, históricos e fotos permanecem vinculados. Conteúdos existentes não são copiados ou sobrescritos.

A simulação compara número de anúncios, preço inicial e faixas de cada natureza de área. `publicar_grupo` exige confirmação explícita e revalida cada rascunho dentro da transação. Retorna `publicadas`, `rejeitadas`, `pendentes`, `preservadas` e resultados por unidade. Uma unidade inválida não é mascarada por outra elegível. Unidades já publicadas são preservadas.

### Fila persistente para EC2 t4g.micro

A fila inicia **pausada**. Usa `CatalogTask` e `CatalogQueue`, com um único slot protegido pelo mesmo bloqueio transacional do catálogo. Celery/Redis existentes apenas disparam `apps.robot.tasks.processar_catalogo` a cada 60 segundos; o banco guarda prioridade, dono, origem, estados, tentativas, progresso, logs e resultados. Mantém-se o worker existente com concorrência um, sem serviço adicional. A execução também pode ser acionada por `python manage.py processar_catalogo`.

Tipos de tarefa: `importar` (candidato previamente extraído, `dados.unidade_id` real), `cadastrar` (`dados.campos`, somente rascunho), `preparar` (diagnóstico, sem aprovações), `publicar` e `publicar_grupo` (exigem `dados.confirmar: true`). Anexe e revise fontes/imagens pelas ferramentas administrativas; a fila não fabrica conteúdo nem vistorias. Lotes têm até cem tarefas e payload de até 128 KB por tarefa; arquivos permanecem nos registros de extração.

Os estados são `aguardando`, `extraindo_dados`, `validando_fonte`, `cadastrando`, `processando_imagens`, `aguardando_revisao`, `validando_publicacao`, `publicando`, `concluida`, `parcial`, `falha`, `cancelada`. Nesta versão, a extração de arquivos é feita pelas ferramentas existentes antes do enfileiramento; as etapas executadas e os pontos de revisão ficam nos logs. A fila só importa candidatos já registrados. Publicação sempre revalida as regras atuais.

A concessão de execução tem geração e vencimento; outro worker não toma o slot ativo. Após reinício, a concessão expirada permite retomar com transação e importador idempotente existentes. Cadastro/publicação e atualização do resultado da tarefa são atômicos, evitando repetição após falhas. Usuário e perfil de equipe são reconferidos na execução, sem armazenar JWT. Pausar impede novas tomadas; não desfaz uma etapa já iniciada. Tarefa em execução não pode ser cancelada ou repriorizada até terminar a etapa. Falhas, resultados parciais e espera de revisão podem ser reprocessados explicitamente.

### Auditoria, verificação e homologação

`CatalogOperation` foi ampliado com agente, recurso, evidências, resultado e correlação, preservando chaves de idempotência por usuário e snapshots antes/depois. Eventos da fila se correlacionam pelo ID da tarefa. Os novos registros auxiliares e a auditoria são consultáveis em modo somente leitura no Admin; aprovação de política é a ação humana específica auditada.

A integração automatizada usa uma ferramenta MCP real, HTTP local com JWT real, Django e persistência da auditoria. Há testes de preparação individual/coletiva, mídia, disponibilidade, revisão por versão, fonte, repetição, recuperação, permissões e preservação pública. O teste concorrente de `SELECT FOR UPDATE` exige PostgreSQL e é explicitamente pulado no SQLite local.

[Homologação histórica e plano de importação](homologacao-catalogo-mcp-2026-12-11.json): dados locais de 07/12, com 295 registros, oito rascunhos SETAI, cinco Mondo e um Soho. Brisas ainda consta como rascunho, divergindo do cenário pedido. A conferência atual em produção, inclusive bytes de mídia e vigência, permanece pendente. A tentativa de leitura HTTPS atual não passou na verificação do certificado; TLS não foi desabilitado. O plano para Mirai Altiplano, Vita Manaíra, Arian Intermares e Terreno Praia Bela reúne fontes candidatas, permanece pausado e não inventa IDs de candidatos nem cria tarefas de produção.

Esta rodada não implanta containers nem altera imóveis na VPS, conforme orientação do usuário. Em uma implantação futura, aplicar as migrations, reconstruir API/MCP/worker/beat e conferir PostgreSQL, concessões da fila e o contrato HTTP; aprovar as políticas somente após revisão administrativa.

### Operação local autenticada

O modo STDIO aceita `SERVE_API_AUTH_FILE` para reutilizar o recibo privado do login administrativo, renovar o JWT e persistir sua rotação. O modo HTTP continua exigindo o JWT do chamador, sem fallback para credenciais locais. Consulte [instalação e operação local](mcp-local.md) e o [recibo resumido desta rodada](operacao-mcp-local-2026-12-11.json).
