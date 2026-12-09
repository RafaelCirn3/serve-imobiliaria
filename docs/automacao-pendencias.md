# Automação de pendências e classificação

## Estado atual — motor 2.0.3, 07/12/2026

Reprocessados os **5.893 arquivos** com os modelos atuais, sem mudar os originais, seus hashes ou valores comerciais. Nesta revisão, **29 arquivos saíram da pendência de classificação**: 21 receberam categoria e oito passaram a complemento técnico. Os 84 reaproveitamentos por checksum já existiam na rodada anterior e não são contabilizados como novos ganhos.

| Indicador | Antes desta revisão | Atual |
| --- | ---: | ---: |
| Com categoria | 2.303 | 2.324 |
| Sem categoria e não excluídos | 2.516 | 2.487 |
| Excluídos da galeria pelas regras | 1.074 | 1.082 |
| Classificação resolvida, incluindo exclusões | 57,3% | 57,8% |
| Tabelas com censo independente | 4/85 | 12/85 (14,1%) |

DRX: **122/122 ofertas mapeadas nas oito tabelas conferidas**. O censo foi transcrito das imagens dos PDFs originais e vinculado ao SHA256, sem usar a quantidade retornada pelo parser como prova. A fonte ainda exige homologação comercial e mídia; 98 ofertas continuam sem disponibilidade explícita. Endereços documentados completaram cidade, bairro e endereço em 28 candidatos, totalizando 84 campos. Campos estruturais completos passaram de 609 para 633 no escopo total.

As 4.726 ocorrências de revisão foram agrupadas em **4.214 tarefas**, respeitando projeto, unidade, torre e checksum. Permanecem três vistorias anteriores válidas; o motor agora as preserva somente quando SHA256, projeto, categoria e escopo continuam compatíveis. Arquivos genéricos não receberam aprovação visual presumida.

Regras de valor preservadas: total não é sinal, parcela, condomínio ou preço por m²; promoções continuam separadas na evidência; preço sem escala e áreas sem natureza comprovada continuam pendentes. A comparação dos **85 documentos e 4.277 candidatos** confirmou que preço, áreas, unidade, torre, tipo e finalidade não mudaram. Nenhuma publicação ou alteração remota foi executada. **200 testes aprovados.**

Evidências: [conferências e invariantes comerciais](conferencias-2026-12-07.json), [dados atuais de classificação](automacao-pendencias.json) e [quadro por fonte](pendencias-construtoras.md). Arquivos locais: `inventario-conferido-2026-12-07.json`, `fila-conferida-2026-12-07.json` e `conferencias-2026-12-07.json` em `back-end/reports/fontes/`.

## Histórico — motor 2.0.2

Atualizado em 07/12/2026. Motor 2.0.2. A classificação foi reprocessada localmente sobre o inventário já existente; a consulta administrativa foi refeita pela API. Os números de comparação usam o inventário original, que antecede também os ajustes MGA 2.0.1 da rodada anterior.

| Indicador | Antes | Depois |
| --- | ---: | ---: |
| Arquivos inventariados | 5.893 | 5.893 |
| Arquivos com categoria | 1.746 | 2.303 |
| Arquivos pendentes de classificação | 3.075 | 2.516 |
| Excluídos da galeria pelas regras | 1.072 | 1.074 |

**559 arquivos saíram da fila sem categoria:** 557 receberam categoria e dois foram identificados como técnicos. As regras por checksum contribuíram com 84 classificações, sempre dentro do mesmo empreendimento e sem aprovar publicação.

## Causas e filas de tratamento

| Etapa | Arquivos |
| --- | ---: |
| Vistoriar imagens já categorizadas por metadados | 1573 |
| Identificar conteúdo visual ainda sem categoria | 2297 |
| Manter como documento técnico complementar | 567 |
| Identificar documento sem categoria de galeria | 52 |
| Fora das categorias de galeria | 507 |
| Comprovar vínculo de unidade, torre ou tipologia | 500 |
| Converter formato e revisar | 277 |
| Confirmar empreendimento | 32 |
| Tabela comercial identificada | 85 |
| Conteúdo de origem com vistoria reaproveitada por SHA256 | 3 |

As etapas particionam os arquivos; não são imóveis publicáveis. Há 4.734 ocorrências nas filas de tratamento, agrupadas em **4.222 tarefas**, reduzindo **512 repetições**. A deduplicação respeita checksum, empreendimento, unidade, torre e contexto. Conteúdos de projetos ou unidades diferentes não são fundidos.

## Identificação dos 16 rascunhos

| Próximo passo | Quantidade |
| --- | ---: |
| Conciliar referência/nome com evidências de unidade, torre, preço e área | 8 |
| Conferir ou homologar fonte comercial | 5 |
| Confirmar correspondência com a fonte atual | 3 |

As oito sugestões correspondem ao SETAI Sandro Barros: o nome do cadastro difere do nome da referência. A proposta não é aplicada automaticamente; tipo, localização, vigência e situação comercial continuam sujeitos à conferência. Soho 401 não foi promovido a disponível por estar no cadastro antigo. Os anúncios publicados foram preservados.

O planejador analisou **4.267 ofertas**. A leitura administrativa confirmou **279 publicados e 16 rascunhos**. Não houve novas publicações nesta rodada. `publication_approved` permanece falso nos planos, e `execution_allowed` é falso: a execução exige conferir novamente fonte, cadastro e bytes das imagens.

## Evolução por fonte

| Fonte | Arquivos | Sem categoria antes | Sem categoria depois |
| --- | ---: | ---: | ---: |
| BASE-01 | 1230 | 840 | 776 |
| BASE-02 | 588 | 264 | 132 |
| 01 | 99 | 32 | 26 |
| 02 | 817 | 403 | 132 |
| 03 | 25 | 9 | 8 |
| 04 | 112 | 80 | 76 |
| 05 | 63 | 22 | 15 |
| 06 | 1699 | 1080 | 1034 |
| 07 | 154 | 31 | 31 |
| 08 | 87 | 69 | 66 |
| 09 | 55 | 28 | 13 |
| 10 | 697 | 160 | 154 |
| 11 | 20 | 0 | 0 |
| 12 | 47 | 0 | 0 |
| 13 | 79 | 0 | 0 |
| 14 | 121 | 57 | 53 |

## Regras implementadas

- Nomes explícitos como salão de festas, playground, coworking e recepção podem resolver a categoria de candidatos. Fotos genéricas em lavanderia/praça/snooker só herdam o ambiente quando há ancestral explícito de áreas comuns.
- Interiores, unidades numeradas, finais e modelos privados não são compartilhados como áreas comuns. O prefixo MGA AC_COBERTURA 01 é reconhecido como vista de área comum; não é confundido com cobertura privativa 01.
- PH_TIPO/PH_ROOFTOP e master plan permanecem disponíveis como complementos técnicos, fora de galerias. Nenhum arquivo foi apagado.
- Hashes iguais com categorias conflitantes geram revisão; não se escolhe uma categoria arbitrária. Aprovação de conteúdo exige SHA256, projeto, categoria e escopo compatíveis.
- Acervos de torre A não completam a galeria da torre B. Rótulos com múltiplas torres ou unidades exigem vínculo explícito.
- A política MGA e os contratos das outras fontes continuam distintos. Um censo e campos completos sem disponibilidade confirmada não viram pendência apenas de fotos.

**191 testes aprovados.** Melhorias locais; dados e publicações em produção preservados.

[Dados estruturados em JSON](automacao-pendencias.json). Operação e comandos em [robot-extracao.md](robot-extracao.md).
