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
