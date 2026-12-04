# Extração imobiliária por referência

Manual operacional atualizado em 04/12/2026. Este documento substitui os relatórios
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

O download respeita 15 MB e valida assinatura PDF/XLSX; a alternativa pública
é usada quando a Drive API retorna 403 no conteúdo. São aceitos PDF, XLSX e CSV.
O leitor limita PDFs a 40 páginas e OCR a 16 milhões de pixels. A fonte ARC de
24,7 MB continua bloqueada; não se deve elevar esses limites sem uma estratégia
limitada de processamento.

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
