# Apresentação dos empreendimentos — 10/12/2026

A apresentação pública agora separa conteúdo do prédio, dados das unidades e estoque comercial conferido. Preços e áreas das unidades existentes permanecem na tabela `Property`; o novo conteúdo não os substitui.

## Operação no painel

A visão inicial de **Empreendimentos** reúne as unidades salvas e suas pendências. Use **Unidades internas** para editar cada cadastro. Na edição, a **Prévia do anúncio do empreendimento** simula o grupo incluindo rascunhos; a identificação da unidade de referência do preço aparece somente na gestão. Salve as alterações antes de atualizar a prévia. Nenhuma dessas consultas publica imóveis.

1. Salve o imóvel com empreendimento, origem comercial, cidade, finalidade e agrupamento configurados. A chave de agrupamento existente identifica o conteúdo compartilhado.
2. Na edição, abra **Apresentação do empreendimento**. Importe um book PDF de até 32 MB e informe até cinco páginas de apresentação. O extrator atual aceita documentos com até 40 páginas e pode usar OCR.
3. Revise o texto extraído: ele é uma proposta literal, não um resumo aprovado. Retire condições de venda, contatos e trechos que não descrevam o prédio. Confira sua correspondência com o empreendimento.
4. Confirme a descrição e salve. Arquivo, SHA256 e páginas acompanham a evidência. Alterar o texto ou a origem no painel desmarca sua aprovação.
5. Em **Conferência de disponibilidade**, informe a quantidade conciliada, o SHA256 da tabela, a data de conferência e a validade. A aprovação é explícita. Ao vencer, a quantidade deixa de ser apresentada como disponibilidade confirmada.

O PDF importado fica em `back-end/reports/robot-books/<sha256>.pdf`, fora da galeria pública. Importar não publica texto nem imóveis. O estoque deste fluxo exige conferência do operador; não representa sincronização automática contínua com o Drive.

## Comportamento público

- A descrição aprovada aparece também nos anúncios agrupados. Sem aprovação, permanece o resumo estrutural conservador já existente.
- A API pode retornar até dez fotos de uma mesma galeria coerente, eliminando repetições por hash ou arquivo. Não combina interiores privados de unidades diferentes para preencher dez posições.
- A ordem preserva a capa escolhida e prioriza fachada, panorâmica, piscina e lazer conforme os metadados disponíveis. A ordenação não substitui a vistoria visual.
- Novos planos do robô usam `gallery-2.2`, com meta de até dez fotos e preferência por áreas comuns antes de interiores. A falta de acervo não é preenchida com imagens de outro prédio. Planos antigos e galerias existentes não são refeitos automaticamente.
- A política aceita de seis a dez imagens, mantendo a conferência de identidade, situação comercial e bytes das fotos. Dez imagens são uma meta, não uma dispensa das demais regras.
- Quantidade publicada no catálogo e disponibilidade comercial são indicadores distintos. Sem estoque aprovado e vigente, o anúncio informa **unidades no catálogo** e orienta consultar a disponibilidade.
- A home distingue anúncios, unidades catalogadas e estoque confirmado. A contagem confirmada informa quantos empreendimentos têm conferência; não presume cobertura de todo o catálogo.

## Interface e navegação

A busca ganhou atalhos de apartamentos, casas, áreas/lotes, flats e comerciais. No celular eles rolam horizontalmente, enquanto os cards de destaque ocupam a largura disponível. Galeria aceita teclado, miniaturas e gestos. Formulários têm rótulos visíveis e campos adequados para telefone e email.

Foram reduzidos arredondamentos, efeitos e textos promocionais genéricos, com fotografia em destaque e hierarquia tipográfica mais clara. A configuração de cor das seções preserva a imagem de fundo. A seção de destaques vazia não aparece ao visitante, mas continua editável na prévia administrativa. O botão flutuante de captação de imóveis foi retirado da página de detalhes para não competir com o contato sobre o anúncio.

As migrações de texto substituem somente os antigos textos padrão exatos; textos personalizados permanecem preservados.

## API e implantação

| Rota | Uso |
| --- | --- |
| `GET /api/imoveis/resumo-publico/` | Indicadores públicos separados |
| `GET /api/admin/imoveis/empreendimentos/` | Fila agrupada, pendências e unidades internas; somente equipe autorizada |
| `GET /api/admin/imoveis/<id>/previa-empreendimento/` | Prévia privada dos cadastros salvos e rastreio do preço; somente equipe autorizada |
| `GET/PATCH /api/admin/imoveis/<id>/conteudo-empreendimento/` | Conteúdo compartilhado e conferência de estoque; somente equipe autorizada |
| `POST /api/admin/imoveis/<id>/extrair-book/` | Proposta de texto com arquivo, hash e páginas; somente equipe autorizada |

Migrações novas: `properties.0016_publicationcontent`, `banners.0006` e `banners.0007`. Aplicar as migrações antes de iniciar a versão nova da API e publicar o build Angular correspondente. Os testes usam SQLite e mídia temporária; nenhuma alteração de produção foi executada nesta validação.

A revisão de 10/12 não acrescenta migrações. Fila, prévia e resumos por tipologia foram validados com 272 testes de propriedades/robô/conteúdo, build e regressão Chromium desktop/celular. O resultado da suíte completa e sua limitação de symlink no Windows estão em [tasks.md](../tasks.md).

Validação automatizada: 255 testes de propriedades, robô e conteúdo passaram. O build Angular passou. O fluxo completo no navegador verifica computador e celular: busca, formulário, autenticação, imagens, descrição aprovada, dez fotos, expiração de estoque, edição administrativa e personalização. As capturas em `back-end/reports/interface-2026-12-09/` usam dados e fotos de teste; não são anúncios reais.

Retomada concluída em 09/12: os dois fluxos passaram em Chromium, em 1440×900 e emulação móvel de 390×844. A inspeção visual corrigiu a largura dos cards em celular e removeu a captação flutuante da página de detalhes. [Registro estruturado da validação](interface-validacao-2026-12-09.json). Esta conferência não equivale a teste em Safari ou dispositivo físico.
