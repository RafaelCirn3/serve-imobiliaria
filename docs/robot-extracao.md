# Extração imobiliária por referência

Conferência em 07/12/2026: motor 2.0.3 e DRX `drx-1.2`. Os oito censos DRX foram transcritos visualmente dos PDFs originais e vinculados ao SHA256 em `coverage.py`; mudança de bytes, página ausente, unidade faltante/excedente ou contagem de situação incompatível impede reaproveitar a conferência. Mapeamento não aprova preço, estoque atual ou publicação. A DRX agora recebe os mesmos complementos documentais conservadores das demais fontes: endereço explícito do imóvel, evidência por página e conflitos preservados. Três vistorias anteriores sobrevivem ao replay somente com identidade de conteúdo/projeto/categoria e escopo compatíveis. [Relatório atual de classificação e conferências](automacao-pendencias.md).

Revisão DRX em 07/12/2026: `drx-1.1` encaminha quartos, suítes e garagem numérica explicitamente informados ao cadastro. Garagem rotativa e situação desconhecida permanecem pendentes. O novo comando `diagnosticar-fontes --input-report <relatório> --output <outro-arquivo>` produz contagens por fonte/referência, incluindo ID e SHA256 das evidências. Cada motivo conta uma vez por candidato; indisponíveis são excluídos da complementação e versões concluídas por comprovante ficam em monitoramento. Consulte [pendencias-construtoras.md](pendencias-construtoras.md).

Revisão de captura em 07/12/2026: ARC `arc-space-1.1` reconhece identificadores intercalados no rótulo nativo e salas sem rótulo somente quando há pavimento explícito correspondente e uma única área adjacente por coordenadas. A área vizinha serve como evidência de identidade; não define área privativa/total. A planta não fornece preço nem disponibilidade. Cada captura preserva página, método e palavras originais em `raw.ancoras`. Esta revisão recuperou dez candidatos no documento atual e foi validada por 194 testes, incluindo rejeição de área ambígua e pavimento comum sem identificação comercial.

Manual operacional atualizado em 06/12/2026. Este documento substitui os relatórios
de entrega do MVP MGA e do motor Drive V2. O andamento atual fica em
[`notes.md`](../notes.md); os detalhes de cada fonte ficam em
[`robot-referencias.md`](robot-referencias.md).

## Arquitetura e identidade

1. `drive.py` consulta pastas e arquivos; `mapping.py` classifica metadados segundo
   `profile_defaults.py` e as personalizações persistidas no admin.
2. `DocumentExtractor` lê texto, coordenadas e grades; usa OCR quando necessário.
3. `references.py` determina o nome canônico e a variante por correspondência
   explícita; `layouts.py`, `other_sources.py` e `mga.py` interpretam o conteúdo.
4. `reference_facts.py` acrescenta somente fatos documentados, preservando conflitos.
5. `reporting.py` organiza referências, pendências e possíveis duplicações.
6. `service.py` serve CLI, API e MCP: prévia → estágio → revisão → rascunho validado.

`source_folder_id` identifica a pasta de origem; `drive_file_id` identifica o arquivo;
`content_sha256` identifica os bytes; `parser_version` identifica a interpretação;
`reference.id` identifica fonte, projeto e variante. Exemplo:
`06:eloy-residence:financiamento-torre-d`. Datas e extensão do arquivo não fazem
parte dessa referência. Os nomes originais e os IDs continuam preservados.

Origem comercial, construtora e empreendimento são campos distintos. Uma pasta
mista não autoriza atribuir todos os imóveis à mesma empresa. O catálogo aceita
aliases exatos documentados, sem fusão por similaridade. Torres, finalidade e
variantes de casas/apartamentos permanecem separadas. Referências são internas:
não são títulos públicos nem uma permissão de divulgação de nomes comerciais.

## Prévia com consulta ao Drive

Na raiz do repositório, com o ambiente Python configurado:

```powershell
.venv/Scripts/python.exe back-end/manage.py extrair-fontes --output back-end/reports/fontes/preview-todas.json --settings=config.test_settings
.venv/Scripts/python.exe back-end/manage.py extrair-fontes --source 07 --source 10 --output back-end/reports/fontes/preview-selecionadas.json --settings=config.test_settings
```

Sem `--aplicar`, os comandos gravam somente arquivos locais. A consulta exige
credencial de leitura do Drive: conta de serviço, chave de API para material
público ou Application Default Credentials. Valores sensíveis ficam no ambiente.
`--max-tabelas N` limita o diagnóstico e torna a cobertura parcial.

O download respeita 32 MB para PDF e 15 MB para os demais formatos e valida assinatura PDF/XLSX; a alternativa pública
é usada quando a Drive API retorna 403 no conteúdo. São aceitos PDF, XLSX e CSV.
O leitor limita PDFs a 40 páginas e OCR a 16 milhões de pixels. A fonte ARC de
24,7 MB foi extraída dentro desses limites. O CLI reutiliza um extrator/OCR por execução e salva páginas em `input/pages` por hash, versão e opções, evitando repetir extrações.

## Reprocessamento local reproduzível

```powershell
.venv/Scripts/python.exe back-end/manage.py reprocessar-fontes --input-report back-end/reports/fontes/preview-todas.json --output back-end/reports/fontes/revisao-referencias.json --settings=config.test_settings
```

O replay reutiliza páginas, texto, grades e coordenadas das evidências. Não
consulta Drive, não executa OCR novamente, não grava imóveis e não chama produção.
Use outro nome de saída, no mesmo diretório da entrada. `--source CODIGO` restringe
as fontes. A entrada e suas evidências não podem ser sobrescritas pelo comando.

Uma correção do leitor/OCR exige extrair novamente os bytes originais; o replay
serve para mudanças de parser e complementos. O relatório registra a versão e a
contagem anteriores. O hash original dos bytes é conservado.

## Progresso por fonte e ordem de trabalho

`progress` separa captura das ofertas, preenchimento de campos, disponibilidade e
aprovação comercial/imagens/publicação. `coverage.py` compara identidades com censos
independentes transcritos dos PDFs e vinculados ao hash da versão. O percentual só
é certificado quando não faltam ofertas, não há ocorrências extras/duplicadas e as
contagens declaradas de disponibilidade conferem. Outra versão exige nova auditoria.
Sem censo, o percentual fica desconhecido, mesmo que todos os arquivos retornem dados.

`work_queue.completion` prioriza fechar fontes pequenas com mapeamento verificado;
`work_queue.mapping` conserva as demais, ordenadas por esforço de documentos/falhas.
A fonte de mídia complementar tem fila própria. A fonte já conferida sai da fila de
correção de parser da mesma versão, mas continua na de dados, vigência e imagens.
`fully_complete_sources` permanece vazio até haver aprovação das demais etapas.

O relatório atual é `reports/fontes/progresso-fontes.json`. MOSS tem 22/22 ofertas,
Holanda avulsos 8/8, Brascon 5/5 e Urban Prime 13/13. Isso é 100% de mapeamento dos
documentos auditados, não 100% de anúncios aptos a publicação. MOSS tem 21/21 unidades
declaradas disponíveis com campos estruturais completos; sua vigência não foi
confirmada e a unidade reservada conserva preço/área ausentes conforme a fonte.

`complement_catalog.py` guarda complementos por referência com arquivo, ID Drive,
hash, página e trechos de prova. Endereços nunca são herdados da sede empresarial.
Conflitos não sobrescrevem campos silenciosamente. O primeiro complemento é o book
MOSS, páginas 9/10/12; os demais podem ser adicionados seguindo o mesmo contrato.

## Relatórios e conferência

Cada relatório tem `sources`, `documents`, `references` e `possible_duplicates`.
Cada documento aponta para seu JSON de evidências em `<nome>-documents/`.
O replay usa o SHA256 do ID do arquivo como nome local seguro. A evidência inclui
campos, avisos, linha/células, página, método, contexto e referência. Os arquivos
contêm informação comercial privada e ficam em `back-end/reports/`, fora do Git.

- `complete`: consulta/processamento concluído; não significa aprovação comercial.
- `partial`: falha ou limite de cobertura; consultar `errors` e cada fonte.
- `scanning`/`extracting` sem término: execução em andamento ou interrompida.
- `pending_units`: candidatos com avisos ou preço pendente; não substitui a validação
  administrativa. Não deve ser interpretado como contagem de imóveis importáveis.
- `zero_unit_documents`: documentos lidos sem unidades reconhecidas; não prova venda
  ou falta de estoque. Falha de leitura é registrada separadamente.
- `possible_duplicates`: comparação exata de projeto, cidade, torre, unidade, tipo e
  finalidade entre fontes; inclui preços, hashes e índices das ocorrências.
  `price_conflict` sinaliza valores distintos. Não funde nem atualiza imóveis.

Os novos layouts têm `LAYOUT_REQUER_HOMOLOGACAO`; DRX mantém conferência própria.
Preço total inválido, vigência expirada, OCR, associação espacial ambígua, oferta
conjunta, disponibilidade e complementos conflitantes bloqueiam o envio automático
de rascunhos pelo CLI. Vaga rotativa não vira uma vaga privativa numérica; área
genérica ou composta não vira área privativa por suposição. Nos hotéis, situação
vazia não significa disponível; no Raveo, escala não comprovada impede preço total.

## API, estágio e importação

Endpoint de resultado local: `POST /api/admin/robot/extracoes/resultado-local/`.
O corpo contém `source_folder_id`, `drive_file_id` e `result`. Exige JWT de
administrador; valida fonte, versão do parser, estrutura, contexto e tamanho.
O estágio é idempotente por hash, versão e contexto; mantém todas as origens.
A referência documental é recalculada pelo servidor ao persistir a evidência.

Revisão: `PATCH /api/admin/robot/unidades/{id}/`, com `fields` e `approve`.
Importação: `POST /api/admin/robot/unidades/{id}/importar/`. A importação administrativa
cria rascunho, exige dados válidos e preserva imóveis já existentes. Os avisos
continuam na evidência; um rascunho não equivale a homologação ou publicação.
O agendamento automático de galeria nessa rota fica restrito ao perfil MGA.

`extrair-fontes --aplicar` envia candidatos para a API; `--importar-rascunhos`
depende de `--aplicar` e filtra candidatos bloqueados. Só usar após implantação
compatível do endpoint, validação comercial e ensaio controlado. Configure
`SERVE_API_URL` e `SERVE_API_TOKEN`, ou o arquivo privado
`back-end/reports/fontes/api-auth.json` com `access`/`refresh`. Não guardar senha
no código ou em relatórios. HTTPS exige certificado verificado; HTTP só em loopback.

## Compatibilidade MGA e MCP

`robot-mga` continua oferecendo extração MGA por `--arquivo` ou `--inventario`,
`--salvar` para estágio, `--aplicar` para rascunhos, `--baixar` e `--sem-ocr`.
O lançador `back-end/mga-demo.cmd` usa SQLite isolado de demonstração.
Não remover fixtures, migrações ou lançadores ainda usados por testes e operação.

`back-end/robot-mga-mcp.cmd` inicia o servidor stdio autenticado pela API.
As ferramentas existentes mantêm o prefixo de compatibilidade `mga_`:
`mga_extrair_tabela`, `mga_consultar_extracao`, `mga_revisar_unidade`,
`mga_importar_rascunho`, `mga_consultar_sincronizacao`.
A ferramenta de extração MGA não ganhou um seletor de todas as fontes nesta rodada;
para resultados locais multifuente use o CLI e o endpoint administrativo.

## Publicação controlada dos rascunhos próximos de conclusão

`publicar-prontos` faz a conferência inicial da fonte MOSS contra o catálogo atual
do Drive, checksum do PDF em cache e censo independente. A fonte precisa conservar
uma única tabela comercial selecionada. Não presume vigência para tabelas históricas
de fontes mistas. Avisos de indisponibilidade, expiração ou divergência não são
removidos; apenas a conferência da referência atual resolve a pendência genérica
de atualização da MOSS. A publicação precisa também de cadastro administrativo atual
e vistoria das imagens remotas específicas.

Prévia histórica, sem possibilidade de publicação:

```powershell
.venv/Scripts/python.exe back-end/manage.py publicar-prontos --input-report back-end/reports/fontes/progresso-fontes.json --source 05 --snapshot-admin back-end/reports/icon/transfer-production.json --media-review back-end/reports/fontes/publicacao-moss/vistoria.json --output back-end/reports/fontes/publicacao-moss/previa-publicacao.json --settings=config.test_settings
```

Após disponibilizar JWT/refresh administrativo no arquivo privado, conferir estado
atual e aplicar somente os elegíveis:

```powershell
.venv/Scripts/python.exe back-end/manage.py publicar-prontos --input-report back-end/reports/fontes/progresso-fontes.json --source 05 --auth-file back-end/reports/fontes/api-auth.json --media-review back-end/reports/fontes/publicacao-moss/vistoria.json --output back-end/reports/fontes/publicacao-moss/execucao-publicacao.json --aplicar --settings=config.test_settings
```

Sem `--aplicar`, é somente prévia. `--snapshot-admin` é rejeitado em modo de
aplicação. O fluxo não cria imóveis nem altera preços: compara identidade, valor,
área, quartos, suíte e localização; preserva anúncios publicados/inativos. Faz
nova leitura antes da alteração e interrompe a unidade se o cadastro mudou.
Atualiza somente título, descrição pública e status, com estado anterior no relatório.

`--media-review` contém um objeto por ID da imagem remota com `approved`, `url` e
`sha256` dos bytes vistoriados. A conferência baixa a imagem e compara esses bytes;
uma legenda não basta. Fotos legadas sem categoria podem usar as legendas exatas
Fachada, Área de lazer e Ambientes internos para a checagem de ordem/limites.
Interiores sem equivalência de unidade/tipologia e imagens com identificação
comercial visível ficam pendentes e impedem a publicação daquele rascunho.

Após cada publicação, uma consulta anônima verifica texto, ausência de metadados
internos e hashes das imagens efetivamente expostas, inclusive a galeria do grupo.
Falha ou timeout provoca tentativa de retorno a rascunho e interrompe o lote.
Uma edição manual concorrente não é sobrescrita no retorno. O cliente não segue
paginação fora da origem configurada, não desativa TLS e não imprime tokens.
Não há transação distribuída entre leitura HTTP e PATCH; o comando reduz essa
janela relendo o cadastro, mas alterações simultâneas no servidor exigem atenção.

A sincronização/publicação automática MGA preexistente é um fluxo distinto;
consulte [`robot-mga-sincronizacao.md`](robot-mga-sincronizacao.md).
Galerias: [`robot-galerias.md`](robot-galerias.md).
Agrupamento público: [`robot-publicacoes-agrupadas.md`](robot-publicacoes-agrupadas.md).
Construtora/origem comercial e identificadores privados continuam sujeitos ao
filtro de privacidade da aplicação; esta rodada não implanta nem publica anúncios.

## Validação e manutenção

```powershell
.venv/Scripts/python.exe back-end/manage.py test apps.robot --settings=config.test_settings
.venv/Scripts/python.exe back-end/manage.py makemigrations --check --dry-run --settings=config.test_settings
git diff --check
```

Toda nova regra deve ter evidência de layout, teste de regressão de erro comercial
relevante e nova versão ao alterar a interpretação já implantada. A homologação deve
conferir preço total, finalidade, disponibilidade, área, torre, vigência, endereço,
duplicações e privacidade. Não há métricas de acurácia homologadas de todas as fontes.


## Fechamento por versão e reparo de galerias — 06/12/2026

A fonte 05 teve 21/21 ofertas disponíveis publicadas e conferidas anonimamente; a unidade 205 reservada ficou excluída. O catálogo passou a 246 publicados e 49 rascunhos. O agrupamento MOSS expõe as 21 unidades e seis imagens revisadas. Não houve criação de imóveis nem alteração de preços.

`revisar-galerias-moss` usa `--snapshot-importacao`, `--media-review`, `--auth-file` e `--output`. Sem `--aplicar`, apenas planeja. A aplicação exige releitura administrativa e galeria legada inalterada de um rascunho MOSS previamente importado. Antes de qualquer substituição/remoção, salva metadados e bytes originais. Confere identidade, preço, status, assinatura da galeria, projeto e SHA256 das fotos. Seleciona duas fachadas e quatro Áreas comuns aprovadas do mesmo empreendimento; não inventa equivalência de interiores. Galerias tipadas/manuais ou alterações concorrentes impedem esse reparo.

A saída privada `comprovantes-publicacao-2026-12-06.json` registra censo, versão SHA256, 21 registros publicados elegíveis, exclusão da reservada e verificações da fonte e da resposta pública. `publication_receipts.reconcile` produz o comprovante; `apply_receipts` só conclui uma fonte quando todos os documentos coincidem e todas as ofertas disponíveis estão publicadas.

Para preservar o fechamento no replay, acrescente `--publication-receipts back-end/reports/fontes/comprovantes-publicacao-2026-12-06.json` ao comando `reprocessar-fontes`. Fontes concluídas saem das filas ativas e passam a `monitor-source-changes`. Sem comprovante, ou com documento alterado, o replay não certifica a publicação. O comprovante representa o instante da auditoria: nova conferência administrativa/pública — necessária para certificar o estado futuro.

Urban Prime usa complementos visuais do book identificado por hash. Cidade e bairro têm evidência na página 4; plantas nas páginas 17 e 20–22 complementam tipo/quartos somente quando unidade e área coincidem. `PLANTA_DIVERGENTE` bloqueia a homologação. Natureza da área e disponibilidade permanecem pendentes, assim como o logradouro. A empresa empreendedora e seu grupo empresarial são relações documentadas, sem inferir a construtora direta. Consulte o estado completo das 16 fontes em [notes.md](../notes.md).

## Leitores de mapas compartilhados e ARC

Desde 06/12/2026, `shared_maps.py` cobre Get For You, Get-A-Way, Get Running, Get Summer, Eloy geral e Get Like torres/lojas. Usa células completas e faixas com quantidade de colunas compatível; conserva textos originais e evidencia incertezas. Letras isoladas de situação não são interpretadas sem legenda comprovada. Valores abreviados não recebem escala presumida. O replay ativo usa `atualizadas-input.json`, com inventário vigente e 18 tabelas Alliance atualizadas; `automacao-input.json` e `preview-todas.json` permanecem como histórico.

`ArcSpaceParser` substitui o fallback genérico na fonte 01. Plantas nativas contêm preços antigos ocultos por marcações visíveis de reserva. Apenas a tabela explícita alinhada por coordenadas fornece valores; âncoras de plantas fornecem identidade. O parser reúne evidências repetidas da mesma unidade e bloqueia preços divergentes. Extração por OCR permanece sujeita à homologação.

## Reconstrução espacial, diagnóstico de OCR e conciliação

`spatial.py` agrupa palavras pela altura física da linha, com tolerância limitada e âncora fixa. Reúne caracteres contíguos sem colar células vizinhas; sobreposição relevante marca a linha como ambígua. `SharedMapParser` confronta texto nativo e leitura espacial: leituras equivalentes adicionam suporte documental, enquanto identidades repetidas em linhas distintas continuam sinalizadas. A geometria recuperou 25 candidatos Running e 166 Get Like que o texto linear não preservava.

O extrator `document-1.1` gera texto OCR por linhas físicas, preservando as palavras e suas coordenadas/confianças. A mudança de versão invalida o cache anterior; não basta reutilizar páginas antigas para medir o efeito de um novo reconhecimento. Cada documento agora inclui `table_reading`, por página: quantidade de palavras, linhas físicas, sobreposições, fragmentos, palavras com confiança inferior a 0,8 e ação recomendada. Isso é diagnóstico de reconhecimento, não aprovação comercial.

Um ensaio real RapidOCR sobre uma faixa renderizada do Get Like retornou `F717VF71826.57S574`. O leitor compacto, exclusivo desse perfil e de páginas OCR, exige que o token inteiro possa ser dividido em células válidas. Conserva o token original e marca `OCR_CORRECAO_SIMBOLO_MONETARIO` quando S ocupa o lugar do símbolo monetário; não produz preço total nem remove `OCR_REQUER_CONFERENCIA`. Prefixos/fragmentos incompatíveis são rejeitados. A amostra e seus limites de recorte ficam nos relatórios privados `ocr-amostra-f718.json` e `.png`.

Eloy geral também reconhece seis células térreas com área composta ou sem o sufixo m². Componentes truncados como `65,85+11,` permanecem em `area_composta_original`, sem usar a primeira parcela como área do imóvel; recebem `AREA_COMPOSTA_REQUER_CONFERENCIA`.

No replay, `reconciliation.py` concilia exclusivamente `06:eloy-residence:comercial` com as referências de financiamento da mesma torre. Exige unidade/torre exatas, área numérica igual, doador único e sem OCR/duplicidade. Completa somente tipo, tipologia, quartos, suítes, endereço e entrega, sem sobrescrever campos conflitantes. A proveniência guarda arquivo, SHA256, referência e linha do doador. Valores de modalidades diferentes não são copiados e a disponibilidade não é homologada por esse cruzamento. Em 193 registros, 965 campos foram complementados; 187 preços abreviados coincidiram na comparação de escala e seis não, sem alterar nenhum preço. A lista auditável fica em `reference_reconciliation` no relatório e em `raw.conciliacao_referencias` nas evidências.

Esta rodada valida regras de captura e a amostra visual; os novos candidatos ainda exigem censo independente e homologação comercial antes da publicação.

## Atualização incremental e relatório do escopo atual

Em 06/12/2026 foram inventariados 5.893 arquivos nas 16 fontes. A comparação com os checksums atuais apontou 18 tabelas Alliance novas, todas extraídas. O escopo ativo tem 85 tabelas lidas e 4.277 candidatos; 19 tabelas Alliance anteriores estão preservadas fora desse total. Consulte [relatorio-fontes.md](relatorio-fontes.md) ou [relatorio-fontes.json](relatorio-fontes.json).

Use arquivos de saída novos por rodada para preservar as evidências de entrada:

```powershell
.venv/Scripts/python.exe back-end/manage.py inventariar-fontes --output back-end/reports/fontes/inventario-novo.json --settings=config.test_settings
.venv/Scripts/python.exe back-end/manage.py atualizar-extracoes --inventory back-end/reports/fontes/inventario-novo.json --input-report back-end/reports/fontes/progresso-atual.json --cache-dir back-end/reports/fontes/input --output back-end/reports/fontes/ciclo-novo-input.json --settings=config.test_settings
.venv/Scripts/python.exe back-end/manage.py reprocessar-fontes --input-report back-end/reports/fontes/ciclo-novo-input.json --output back-end/reports/fontes/ciclo-novo.json --publication-receipts back-end/reports/fontes/comprovantes-publicacao-2026-12-06.json --settings=config.test_settings
.venv/Scripts/python.exe back-end/manage.py relatorio-escopo --inventory back-end/reports/fontes/inventario-novo.json --extraction back-end/reports/fontes/ciclo-novo.json --admin back-end/reports/fontes/admin-atual.json --cache-dir back-end/reports/fontes/input --output back-end/reports/fontes/escopo-novo.json --settings=config.test_settings
```

A atualização exige inventário completo e reutiliza somente arquivo com evidência existente, checksum, nome e projeto compatíveis. Downloads são adiados até aparecer uma tabela que precise de extração. Arquivos removidos ficam em `historical_documents`; não são adicionados ao estoque ativo. O snapshot administrativo do relatório é histórico no instante registrado; publicação exige releitura autenticada atual pelo comando `publicar-prontos`.

`property_values.map_values` é compartilhado pela extração e por `property_payload`: encaminha valores numéricos finitos, áreas de natureza explícita, contagens e tipos comerciais aceitos. Não converte parcelas em preço nem soma áreas parciais. `VALOR_DESTINO_INVALIDO` e conflitos impedem importação automática. A edição permite banheiros documentados. O perfil Brascon 1.1 distingue área total de privativa. A verificação de fonte do publicador aceita os perfis 03, 05, 08 e 12 somente com censo independente e tabela única de versão confirmada; fontes com múltiplas versões seguem pendentes de política específica.

Os totais distinguem inventário de arquivos, classificação de mídia, extração por tabela e cobertura por unidade. Zero tabelas a extrair não significa zero imóveis faltantes: 81 tabelas continuam sem censo independente. A auditoria atual encontrou zero novos elegíveis, 246 publicados e 49 rascunhos. As pendências de dados e imagens foram mantidas. Validação: 172 testes do robô aprovados.

## Classificação e planejamento por causa — 07/12/2026

O estoque posterior à publicação prioritária é de 279 publicados e 16 rascunhos.
O motor 2.0.2 reclassifica metadados sem nova varredura nem escrita remota e gera
filas por causa. O resultado e a comparação por fonte ficam em
[automacao-pendencias.md](automacao-pendencias.md) e [JSON](automacao-pendencias.json).

```powershell
.venv/Scripts/python.exe back-end/manage.py reclassificar-fontes --inventory back-end/reports/fontes/inventario-atual.json --reviewed-sources back-end/reports/fontes/prioridade-mga-2026-12-07/novas-imagens.json --output back-end/reports/fontes/inventario-classificado.json --queue-output back-end/reports/fontes/fila-classificacao.json --settings=config.test_settings
.venv/Scripts/python.exe back-end/manage.py planejar-publicacoes --inventory back-end/reports/fontes/inventario-classificado.json --extraction back-end/reports/fontes/progresso-atual.json --consultar-api --media-review back-end/reports/fontes/publicacao-moss/vistoria.json --media-review back-end/reports/fontes/prioridade-mga-2026-12-07/vistoria-remota.json --output back-end/reports/fontes/plano-publicacao.json --settings=config.test_settings
```

`--reviewed-sources` e `--media-review` são opcionais e repetíveis. Vistorias
conflitantes de uma mesma imagem são rejeitadas. O planejador aceita também
`--admin-snapshot caminho.json` no lugar de `--consultar-api`; o instante da
consulta/snapshot fica no relatório. Nenhum desses comandos publica, importa ou
altera cadastro. `execution_allowed=false` e `publication_approved=false` são
invariantes dos planos; uma recomendação de conferir/publicar precisa passar
pelo preflight operacional com fonte, dados e bytes atuais.

`media_identification.py` reconhece ambientes comuns explícitos e referências
de unidade/torre. Nomes genéricos exigem pasta específica sob áreas comuns;
plantas PH_TIPO/PH_ROOFTOP e master plan ficam como complementos técnicos.
Regras já ambíguas não são sobrescritas por um palpite. O fallback de ambientes
comuns pode ser desativado por perfil com `common_room_hints=false` e respeita
categorias desabilitadas. A regra MGA AC_COBERTURA identifica o índice da vista,
sem confundi-lo com número de apartamento/cobertura privativa.

`classification_workflow.py` reaproveita categoria por checksum, tamanho, MIME
e projeto confirmados; não transfere a vistoria de imagem por nome parecido.
Conflitos de categoria no mesmo conteúdo impedem herança. As filas preservam
as origens e agrupam trabalho apenas dentro do mesmo contexto de projeto,
torre e unidade. Imagens internas ou privadas continuam exigindo vínculo com
a unidade/tipologia. Áreas comuns de uma torre não completam a galeria de outra.

`publication_planning.py` distingue pendência comercial, dados do imóvel,
identidade, descoberta de mídia, vistoria, cadastro e preflight. Ofertas de fontes
distintas permanecem separadas, inclusive financiamento. A falta de marcação de
indisponibilidade não vira disponibilidade nas fontes sem contrato homologado.
Propostas de conciliação exigem unidade, torre, preço e área iguais, além do
nome de referência contido no nome do cadastro; são sugestões de revisão e não
aliases aplicados ao imóvel. A ausência de correspondência atual não é resolvida
copiando valores de uma versão antiga.

O replay do inventário original passou de 3.075 para 2.516 pendências sem categoria.
O plano dos 16 rascunhos aponta oito conciliações de referência, cinco conferências
comerciais e três confirmações de identidade/fonte. Validação: 191 testes aprovados.
