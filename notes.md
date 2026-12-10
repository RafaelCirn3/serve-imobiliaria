# Andamento do motor imobiliário

## Integração da branch robo na main — 10/12/2026

Fetch de `origin` conferido. Integrado o commit `ce0af87` de `origin/robo`, com leitores/comandos ICON e SETAI, mantendo o despacho por fonte e os complementos da main. O construtor de unidades compartilhado conserva o comportamento MGA; os comandos por construtora informam a fonte explicitamente. A política de publicação foi conciliada com os limites de galeria atuais.

Validação: **268 testes aprovados**, build Angular aprovado e nenhuma migração nova a gerar. O replay das **85 tabelas e 4.277 candidatos** preservou empreendimento, unidade, torre, tipo, finalidade, preço e áreas. Ajustes locais de responsividade e exibição foram incluídos na main. Esta integração no Git não executa importações, publicações de imóveis ou implantação em produção.

## Atualização em produção — 09/12/2026

Via Remote Desktop Commander, o servidor foi atualizado de `c0a3960` para **`9368ba6`**, última versão disponível em `origin/main` nesta conferência. API e frontend recompilados e reiniciados; migrações `properties.0016` e `banners.0006/0007` aplicadas. Backup do banco e imagens anteriores preservados no servidor. Configurações locais de produção foram mantidas.

Conferência pública: **12 anúncios, 10 empreendimentos, 279 unidades no catálogo**. O administrativo preservou **279 publicados e 16 rascunhos**. Nenhum estoque foi aprovado automaticamente: a contagem confirmada permanece nula até conferência das fontes. Os ajustes locais posteriores a `9368ba6` continuam pendentes de envio ao Git e não integram esta implantação.

## Apresentação e experiência de uso — 09/12/2026

Implementados conteúdo compartilhado por empreendimento, importação de páginas do book para revisão, estoque comercial com validade explícita e galeria de até dez fotos. A home distingue anúncios/unidades catalogadas de estoque confirmado, com atalhos de busca por tipo. A interface foi revista para computador e celular, preservando preços, áreas e a aprovação comercial. [Operação, limitações e implantação](docs/apresentacao-empreendimentos.md).

Validação: build Angular e 255 testes de propriedades, robô e conteúdo aprovados. Testes de navegador usam banco e mídia temporários. A implantação em produção, as migrações e a aprovação dos conteúdos reais permanecem etapas separadas.

## Conferências e classificação — 07/12/2026

Etapa atual: concluir censos por fonte e tratar categorias com evidência explícita. **DRX: 122/122 ofertas mapeadas em 8/8 tabelas**, censo visual por SHA256; aprovação comercial e mídia seguem separadas. Escopo total: **12/85 tabelas com censo (14,1%)**, 73 ainda a conferir. DRX `drx-1.2` também passou a aproveitar endereços explícitos: 84 campos em 28 candidatos, sem modificar valores ou áreas.

Motor **2.0.3**: 2.324 arquivos categorizados, 1.082 excluídos da galeria e 2.487 pendentes. Nesta revisão, 29 pendências resolvidas. Três vistorias anteriores foram preservadas por SHA256/projeto/categoria compatíveis. Os 4.277 candidatos mantiveram preço, áreas e identidade na comparação de todos os 85 documentos. **200 testes aprovados**. [Conferências](docs/conferencias-2026-12-07.json) e [classificação atual](docs/automacao-pendencias.md).

## Evolução de múltiplas fontes — 07/12/2026

DRX `drx-1.1`: **66 campos completados em 29 candidatos** (28 quartos, 10 suítes, 28 vagas), sem presumir quartos de studios ou vagas rotativas. Novo comando `diagnosticar-fontes` quantifica pendências por fonte e empreendimento, preservando ID, versão e evidência. Indisponíveis ficam fora da complementação; MOSS concluída segue em monitoramento. As 85 tabelas foram reprocessadas sem falhas; total permanece em **4.277 candidatos**. [Quadro completo de construtoras/fontes e prioridades](docs/pendencias-construtoras.md).

## Captura — 07/12/2026

Etapa atual: ampliar a identificação com evidências por unidade. O leitor ARC `arc-space-1.1` recuperou **10 candidatos**: 502 e 648 em rótulos sobrepostos; 1801, 1802, 1807, 1808 e 1812–1815 em plantas com pavimento explícito e área adjacente. ARC passou de **220 para 230**; total de **4.267 para 4.277 candidatos**. As 85 tabelas foram reprocessadas sem falhas. Preços ocultos continuam descartados; os novos candidatos aguardam disponibilidade, preço e demais requisitos de publicação. Cobertura integral da fonte ainda não certificada.

Relatório ativo: `back-end/reports/fontes/progresso-atual.json`; evidência desta revisão: `back-end/reports/fontes/captura-arc-2026-12-07.json`. Validação: **194 testes aprovados**. Produção permanece no último estado conferido: 279 publicados e 16 rascunhos; nenhuma publicação executada nesta revisão de captura.

Atualizado em **07/12/2026**. Etapa atual: automação da classificação e identificação dos bloqueios de publicação. Inventário reclassificado: **2.516 arquivos ainda sem categoria**, ante 3.075 no snapshot original; 512 ocorrências duplicadas agrupadas. Estoque administrativo confirmado em **279 publicados e 16 rascunhos**. [Relatório de automação](docs/automacao-pendencias.md) e [dados JSON](docs/automacao-pendencias.json). As 33 publicações da rodada anterior permanecem preservadas.

## Histórico de publicação MOSS — 06/12/2026

**21 imóveis MOSS publicados, correspondendo a 21/21 ofertas disponíveis da versão conferida.** A unidade 205, reservada, permaneceu excluída. O catálogo administrativo passou de 225 para **246 publicados**; restam **49 rascunhos**, sem criação de registros duplicados. No site, as 21 unidades aparecem em um anúncio agrupado, representado pelo ID 275.

A fonte comercial foi consultada novamente e confrontada com o censo de 22/22 ofertas e seu SHA256. Cadastros foram relidos antes das alterações. Após a publicação, consultas anônimas conferiram o agrupamento, privacidade dos dados e bytes das imagens. Os preços foram preservados.

Três rascunhos já tinham galerias elegíveis. Nos outros 18, foram feitas 26 substituições e 18 remoções de imagens excedentes ou sem vínculo aprovado, com backup dos originais. Cada imóvel ficou com seis fotos revisadas de fachada e áreas comuns do próprio MOSS, acompanhadas de aviso de imagens ilustrativas. Interiores sem equivalência comprovada e imagens com identificação comercial visível não foram liberados.

O fechamento é um **retrato da versão auditada e da produção no momento da conferência**, não garantia permanente de estoque. Mudança do documento reabre a homologação. A fonte 05 saiu da fila ativa e passou ao monitoramento de alterações.

## Evolução de cada fonte

As contagens abaixo são candidatos, incluindo vendidos, ofertas diferentes e possíveis repetições. Percentuais de mapeamento só são declarados quando existe censo independente dos documentos originais.

| Fonte | Candidatos | Estado e próxima pendência |
| --- | ---: | --- |
| BASE-01 / Alliance | 503 | 18 tabelas atuais de dezembro extraídas; 19 tabelas anteriores preservadas como histórico. Conferir estoque, cobertura por unidade e censo. |
| BASE-02 / MGA | 299 | Fluxo existente preservado; atualizar disponibilidade e reconciliar versões. Mondo não consta na tabela atual: não publicar usando evidência antiga. |
| 01 / ARC Space | 230 | PDF de 24,7 MB extraído em 14 páginas. Leitor específico separa âncoras de salas/módulos e tabela por coordenadas, descartando preços ocultos da planta. Censo, OCR e disponibilidade pendentes. |
| 02 / DRX | 122 | Oito tabelas lidas; homologar promoções, preços e disponibilidade. |
| 03 / Urban Prime | 13 | **13/13 mapeados**. Book complementa cidade/bairro e plantas por unidade + metragem. Faltam logradouro, natureza da área, disponibilidade e imagens. |
| 04 / Pirâmide | 224 | Dez tabelas com candidatos. Mirai distingue 29 ofertas de 24 imóveis, incluindo venda/aluguel e inativos; conferir demais layouts e condições. |
| 05 / MOSS/Icon | 22 | **22/22 mapeados; 21/21 disponíveis publicados.** Uma reservada excluída. Versão concluída, em monitoramento. |
| 06 / Compartilhado | 1.920 | Leitura espacial recuperou mais 197 candidatos: Get For You 191, Get-A-Way 156, Running 160, Summer 97, Eloy geral 324, Get Like torres 337 e lojas 10. Conciliação documentada completou 965 campos em 193 registros Eloy. Escala, disponibilidade e partes de áreas compostas seguem pendentes. |
| 07 / TF | 73 | Dez tabelas lidas; resolver preços malformados, repetições e situação comercial. |
| 08 / Brascon avulsos | 5 | **5/5 mapeados**, um estruturalmente completo. Completar localização/tipo dos quatro restantes com evidência. |
| 09 / Elevare | 170 | Perfil separado; reconciliar documentos também presentes nas fontes BASE-02 e 06. |
| 10 / Bauten | 161 | Rodapés separados de unidades; homologar área, vagas e disponibilidade nas sete tabelas. |
| 11 / Externas finais | 0 | Fonte de mídia complementar, sem tabela comercial; vincular imagens apenas a referências comprovadas. |
| 12 / Avulsos Holanda | 8 | **8/8 mapeados**, cinco estruturalmente completos. Garagem precisa de tipo suportado; duas permutas exigem tratamento próprio, sem inventar preço. |
| 13 / Hotel Tambaú | 177 | Parser específico; inclui vendidos e tabela vencida. Atualização comercial necessária. |
| 14 / Hotel Bessa | 350 | Parser específico; situações vazias exigem confirmação, sem presumir disponibilidade. |

Total ativo atual: **4.277 candidatos em 85 tabelas**, com versão conferida por checksum. A queda de 4.378 para 4.267 decorre da substituição das tabelas Alliance atuais, sem remoção de imóveis em produção. Há 170 grupos de possíveis duplicações entre fontes. As 81 tabelas ainda sem censo independente não permitem quantificar unidades que faltam encontrar.

## Melhorias do motor

- Publicação com leitura administrativa atual, conferência da fonte e das imagens por URL/SHA256, releitura antes do PATCH e verificação pública posterior. Falha tenta devolver a rascunho sem sobrescrever edição concorrente identificada.
- Reparo restrito a galerias legadas de rascunhos MOSS importados pelo robô, com identidade/estado conferidos e backup antes de alterações. Não é ferramenta genérica para substituir galerias manuais.
- Comprovante por versão integra extração, censo, disponibilidade, mídia e publicação; fontes concluídas saem da fila ativa. Alteração do hash impede reaproveitar o fechamento.
- Urban Prime 1.1: book visualmente conferido nas páginas 4, 17, 20–23; plantas vinculadas somente à unidade e metragem compatíveis. Divergência gera `PLANTA_DIVERGENTE`. Relação com grupo empresarial não é convertida em construtora direta.
- Complementos por referência conservam arquivo, hash, página, trecho e método. Dados conflitantes permanecem sinalizados; preço, área privativa e disponibilidade não são inventados.

## Ordem de continuação

1. Completar automação dos mapas: recuperar fragmentos por coordenadas e interpretar legendas comprovadas, mantendo alertas quando houver ambiguidade.
2. Automatizar complementos por referência para Brascon, Avulsos Holanda e Urban Prime, reconciliando versões repetidas entre fontes.
3. Ampliar censos e homologação comercial, revisar mídias e publicar somente novos imóveis que passem por todos os critérios. Nesta rodada foram conferidos os 49 rascunhos e nenhum ficou elegível.

## Documentação e evidências

- [Operação, arquitetura e comandos](docs/robot-extracao.md).
- [Referências e requisitos por fonte](docs/robot-referencias.md).
- [Metadados](back-end/apps/robot/README.md), [galerias](docs/robot-galerias.md), [MGA](docs/robot-mga-sincronizacao.md) e [agrupamento público](docs/robot-publicacoes-agrupadas.md).

Relatórios privados, ignorados pelo Git, ficam em `back-end/reports/fontes/`: `progresso-fontes.json`, `comprovantes-publicacao-2026-12-06.json`, `admin-final-2026-12-06.json`, `urban-inventario-2026-12-06.json` e evidências do book. Em `publicacao-moss/`, os relatórios `publicacao-2026-12-06.json`, `publicacao-restantes-2026-12-06.json` e `revisao-galerias-2026-12-06.json` documentam os lotes, junto aos backups e à vistoria. Tentativas anteriores sem autenticação são históricas e foram superadas pela execução concluída. A senha não foi gravada; credenciais de sessão ficam somente no arquivo privado ignorado.

Relatórios Markdown superados do MVP/V2 e diagnósticos DRX duplicados foram removidos anteriormente após comparação com as cópias preservadas. Evidências, backups, migrações e arquivos operacionais continuam necessários.

## Reprocessamento e validação

```powershell
.venv/Scripts/python.exe back-end/manage.py reprocessar-fontes --input-report back-end/reports/fontes/atualizadas-input.json --output back-end/reports/fontes/progresso-atual.json --publication-receipts back-end/reports/fontes/comprovantes-publicacao-2026-12-06.json --settings=config.test_settings
.venv/Scripts/python.exe back-end/manage.py test apps.robot --settings=config.test_settings
```

**176 testes do robô aprovados**. Relatório atual: `progresso-atual.json`, baseado em `atualizadas-input.json`. Os relatórios e evidências anteriores permanecem preservados. Melhorias locais, sem implantação de código nesta rodada.

## Automação ampliada nesta rodada

`shared_maps.py` reaproveita os validadores de valores, áreas, pendências e duplicidades. A associação é restrita à referência e ao formato observado: não transforma ausência de marcação em disponibilidade. Valores abreviados continuam no campo de evidência, sem multiplicação por mil. Get Like Lojas usa Investimento antes de Sinal; o tipo suportado é comercial, com tipologia Loja.

`arc.py` evita usar textos ocultos de preços nas plantas. Identificações são ancoradas em SALA/MÓDULO e coordenadas; tabela com UNIDADE/POSIÇÃO/M2/VALOR fornece preços apenas em linhas alinhadas, no formato monetário explícito do documento. OCR, disponibilidade e natureza da área continuam exigindo conferência. Âncoras repetidas da mesma unidade ficam reunidas com suas evidências; preços conflitantes são bloqueados.

O download aceita PDF até 32 MB, demais formatos até 15 MB; permanecem 40 páginas e 16 milhões de pixels. O CLI reutiliza o extrator/OCR na execução e páginas em cache por hash e opções. Fonte 05 mantém o fechamento histórico por comprovante. As demais contagens da matriz ficaram iguais; não foram certificadas novas fontes em 100%.

## Escopo total e cadastro — auditoria de 06/12/2026, anterior ao lote prioritário

O Drive atual possui **5.893 arquivos em 730 pastas**. Todos foram inventariados; 1.746 têm categoria, 3.075 aguardam classificação e 1.072 foram excluídos pelas regras. Existem **85 tabelas comerciais selecionadas; 85 extraídas, zero ainda a extrair**. Isso não equivale a cobertura integral das unidades: somente quatro tabelas (48 ofertas) têm censo independente verificado; 81 ainda precisam dessa conferência.

O catálogo continua com **246 publicados e 49 rascunhos**. Foram encontrados **zero novos elegíveis e zero novos publicados** nesta rodada. Todos os 49 rascunhos têm pendência de vistoria vinculada às imagens; 36 também estão fora do intervalo de fotos. Disponibilidade, área e localização continuam bloqueando parte do conjunto. Motivos se sobrepõem; o relatório detalha as contagens sem somá-las como imóveis distintos. O agrupamento MOSS foi novamente verificado publicamente.

`property_values.py` centraliza preço, áreas, contagens e tipos aceitos pelo cadastro. Área informada só é direcionada para total/privativa mediante natureza explícita; valores inválidos e conflitos geram pendências. Banheiros documentados passam ao objeto. Brascon deixou de tratar área total como privativa. Loja/sala usa tipo comercial e mantém tipologia. A descrição não anuncia zero suítes quando o dado está ausente. Cabeçalhos com projeto, rua e cidade na mesma linha complementam a localização com evidência; endereço de sede não é herdado automaticamente.

Os comandos `inventariar-fontes`, `atualizar-extracoes` e `relatorio-escopo` tornam a atualização e a mensuração reproduzíveis. A atualização reutiliza somente evidência existente da mesma versão/nome/projeto e preserva tabelas retiradas como histórico. O comando de publicação verifica também as fontes 03, 08 e 12 quando o censo, versão e tabela única são confirmados; isso não dispensa mídia, disponibilidade e campos completos.

## Publicação prioritária concluída — 07/12/2026

Foram publicados **seis Soho e 27 Lumini**, com verificação pública após cada alteração. O total passou de **246 para 279 publicados** e de 49 para **16 rascunhos**, mantendo os mesmos 295 cadastros. Preços, áreas, identidade e localização foram preservados. As duas publicações agrupadas expõem seis e 27 unidades, respectivamente.

As 33 galerias ficaram com seis imagens revisadas de fachada/áreas comuns do próprio empreendimento. Foram adicionadas 60 imagens: uma por Soho e duas por Lumini. Originais e metadados foram preservados antes da operação; imagens novas têm fonte Drive, hash de origem e hash dos bytes efetivamente servidos. Não foram usados interiores sem equivalência comprovada.

Foi utilizado o contrato MGA previamente aprovado (`mga-publication-1.1`): aceita área informada positiva, sem classificá-la como total/privativa por suposição, e dados de localização já confirmados no cadastro. A tabela atual precisa conter a unidade, com identidade, preço e área coerentes; avisos de indisponibilidade, OCR e conflitos continuam bloqueando. A auditoria geral anterior usava o contrato mais restrito de outras fontes e permanecia como fotografia de sua data; esta execução resolveu mídia e aplicou a política específica MGA já existente.

Pendências atuais: oito SETAI Sandro Barros, cinco Mondo, um Soho (401), um Brisas do Atlântico e um Alteza. Soho 401 está ausente da tabela comercial atual e permaneceu rascunho. Não se presume disponibilidade com base apenas no cadastro antigo. As outras pendências exigem evidência comercial/área ou acervo próprio antes de publicar.

Comando reutilizável: `publicar-mga-prioritarios`, descrito em [robot-mga-sincronizacao.md](docs/robot-mga-sincronizacao.md). O classificador 2.0.1 reconhece prefixos MGA de áreas comuns que antes eram ignorados, mantendo a vistoria visual separada. **176 testes aprovados**. Código local; as publicações foram aplicadas efetivamente pela API de produção.

Evidências privadas em `back-end/reports/fontes/prioridade-mga-2026-12-07/`: `antes.json`, `revisao-original.json`, `novas-imagens.json`, `vistoria-remota.json`, `publicacao-soho.json`, `publicacao-lumini.json` e `verificacao-final.json`. O estoque administrativo final fica em `admin-final-2026-12-07.json`.

## Classificação e fila de identificação — motor 2.0.2

O replay sobre os 5.893 arquivos preservou o inventário original e ampliou categorias reconhecidas de 1.746 para 2.303. As pendências sem categoria caíram de 3.075 para 2.516; 84 classificações foram recuperadas por checksum e projeto, sem transferir aprovação visual. Foram agrupadas 512 ocorrências duplicadas em tarefas de tratamento, respeitando empreendimento, torre, unidade e contexto. Arquivos genéricos e contextos ambíguos continuam em revisão; nenhum arquivo foi apagado.

`reclassificar-fontes` gera `inventario-classificado.json` e `fila-classificacao.json`. `planejar-publicacoes` gera `plano-publicacao.json`, pode consultar a API administrativa com `--consultar-api` e nunca publica. Os 16 rascunhos foram distribuídos em oito conciliações propostas de referência, cinco conferências comerciais e três confirmações de identidade/fonte. Propostas exigem coincidência de unidade, torre, preço e área e não alteram automaticamente o cadastro. Fonte, cadastro e imagens precisam de conferência atual antes de executar publicação.

Resultados detalhados por fonte, limites e comandos: [automacao-pendencias.md](docs/automacao-pendencias.md) e [robot-extracao.md](docs/robot-extracao.md). **191 testes aprovados**; nenhuma alteração de imóvel/publicação nesta rodada.
