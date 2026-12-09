# Relatório de escopo e publicação

Conferência atual: **12/85 tabelas com censo independente (14,1%)**, incluindo DRX **122/122 ofertas em oito tabelas**. Classificação pelo motor 2.0.3: 2.324 categorizados, 1.082 excluídos e 2.487 pendentes. Localização completada em 28 candidatos; valores comerciais preservados nos 4.277. **200 testes aprovados**. As duas revisões de captura descritas a seguir são anteriores a esta conferência.

Diagnóstico multifuente atualizado: [pendências por construtora/fonte](pendencias-construtoras.md). DRX recebeu 66 campos explícitos em 29 candidatos; total permanece em 4.277. O comando `diagnosticar-fontes` detalha bloqueios por empreendimento, sem promover candidatos à publicação. Validação desta revisão: 197 testes aprovados.

Captura revisada em 07/12/2026: **4.277 candidatos**, incluindo dez identificações recuperadas no ARC (220 → 230). Os 85 documentos foram reprocessados sem falhas com os demais parsers preservados. Validação: 194 testes aprovados. Evidência: `back-end/reports/fontes/captura-arc-2026-12-07.json`. Nenhuma publicação realizada nesta revisão; as 33 publicações citadas abaixo pertencem à rodada anterior. Os dez novos candidatos ainda não têm comprovação suficiente de preço e disponibilidade para publicação.

Inventário completo em 06/12/2026; publicação e estoque atualizados em 07/12/2026. Fontes de dados: inventário completo do Drive, extrações locais por versão e leitura administrativa atual.

| Indicador | Quantidade |
| --- | ---: |
| Fontes consultadas | 16 |
| Pastas | 730 |
| Arquivos encontrados e inventariados | 5.893 |
| Arquivos com categoria reconhecida | 2.324 |
| Arquivos pendentes de classificação | 2.487 |
| Arquivos excluídos pelas regras | 1.082 |
| Tabelas comerciais selecionadas | 85 |
| Tabelas extraídas e com versão conferida | 85 |
| Tabelas selecionadas ainda a extrair | 0 |
| Tabelas com censo independente conferido | 12 |
| Tabelas ainda sem censo independente | 73 |
| Ofertas capturadas no escopo atual | 4.277 |
| Candidatos com campos estruturais completos | 633 |
| Novos imóveis aptos a publicar agora | 0 |
| Imóveis publicados na rodada anterior | 33 |
| Novos imóveis publicados nesta conferência | 0 |
| Imóveis publicados no sistema | 279 |
| Rascunhos no sistema | 16 |

## Estado por fonte

| Fonte | Arquivos | Tabelas | Extraídas | Ofertas capturadas | Censo independente |
| --- | ---: | ---: | ---: | ---: | --- |
| BASE-01 / Alliance | 1230 | 18 | 18 | 503 | Pendente |
| BASE-02 / MGA | 588 | 10 | 10 | 299 | Pendente |
| 01 / ARC Space | 99 | 1 | 1 | 230 | Pendente |
| 02 / DRX | 817 | 8 | 8 | 122 | Conferido: 122/122 |
| 03 / Urban Prime | 25 | 1 | 1 | 13 | Conferido |
| 04 / Pirâmide | 112 | 10 | 10 | 224 | Pendente |
| 05 / MOSS/Icon | 63 | 1 | 1 | 22 | Conferido |
| 06 / Compartilhado | 1699 | 14 | 14 | 1920 | Pendente |
| 07 / TF | 154 | 10 | 10 | 73 | Pendente |
| 08 / Brascon avulsos | 87 | 1 | 1 | 5 | Conferido |
| 09 / Elevare | 55 | 1 | 1 | 170 | Pendente |
| 10 / Bauten | 697 | 7 | 7 | 161 | Pendente |
| 11 / Mídia externa | 20 | 0 | 0 | 0 | Não se aplica |
| 12 / Avulsos Holanda | 47 | 1 | 1 | 8 | Conferido |
| 13 / Hotel Tambaú | 79 | 1 | 1 | 177 | Pendente |
| 14 / Hotel Bessa | 121 | 1 | 1 | 350 | Pendente |

## Auditoria anterior de pendências — 06/12/2026

Os números abaixo são históricos, anteriores ao lote de 33 publicações de 07/12. Os motivos se sobrepõem. Restam atualmente 16 rascunhos, detalhados no comprovante da nova rodada.

| Bloqueio | Rascunhos afetados |
| --- | ---: |
| Imagens sem vistoria aprovada vinculada aos bytes | 49 |
| Quantidade de fotos fora do intervalo de 6 a 9 | 36 |
| Disponibilidade não confirmada | 38 |
| Área sem natureza e valor confirmados na fonte | 35 |
| Sem correspondência exata nas tabelas atuais | 11 |

## Interpretação dos números

As 85 tabelas retornaram candidatos e coincidem com os checksums do inventário atual. Isso comprova extração por arquivo, não que todas as unidades das 73 tabelas sem censo foram encontradas. A quantidade de imóveis ainda não encontrados permanece desconhecida.

Os 4.277 candidatos são ofertas documentais: incluem vendidos, reservados, condições distintas e possíveis repetições. Não representam 4.277 imóveis únicos disponíveis. Os 633 candidatos com campos estruturais completos ainda dependem de condições comerciais, identidade, mídia e homologação; não são uma fila de publicação aprovada.

Foram extraídas 18 tabelas atuais Alliance e reutilizadas 67 por checksum. As 19 tabelas antigas Alliance permanecem como histórico e foram retiradas do total ativo. Por isso, a contagem caiu de 4.378 para 4.267; não houve remoção de imóveis em produção.

Em 07/12, a publicação prioritária concluiu seis Soho e 27 Lumini, elevando o catálogo para 279 publicados e reduzindo os rascunhos para 16. Foram adicionadas 60 imagens de áreas comuns revisadas, preservando preços e características. A unidade Soho 401 permaneceu em rascunho por não constar na tabela atual. O contrato específico MGA já aprovado aceita área informada sem natureza presumida e exige correspondência com a tabela vigente; não foi aplicado indiscriminadamente às outras fontes. [Comprovante em JSON](publicacoes-2026-12-07.json).

Metadados dos 5.893 arquivos foram inventariados e reclassificados localmente em 07/12 pelo motor 2.0.3. Dos 3.569 sem categoria, 1.082 estão excluídos das galerias e 2.487 aguardam classificação. A comparação com os snapshots anteriores, as filas por causa e os bloqueios de publicação estão em [automacao-pendencias.md](automacao-pendencias.md). Reclassificação não equivale a vistoria de conteúdo nem a nova varredura do Drive.

## Melhorias implementadas

- Atualização incremental por checksum, evidência existente, nome e projeto, com histórico preservado e sem depender do Drive quando toda a evidência pode ser reutilizada.
- Direcionamento explícito de preço, área total/privativa, contagens, tipo comercial e banheiros para o objeto de cadastro. Valores inválidos são bloqueados; não há soma de áreas ou conversão de parcelas em preço.
- Endereço somente por evidência explícita; cabeçalho com nome do projeto, logradouro e cidade na mesma linha pode complementar a localização. Endereço de sede não é herdado sem esse vínculo.
- Tipo loja/sala convertido para comercial, preservando tipologia. A descrição não inventa zero suítes quando o dado é desconhecido.
- Conferência de publicação disponível para as fontes de tabela única com censo homologado (03, 05, 08 e 12), mantendo os demais bloqueios de dados, versão e mídia.

**Validação atual:** 191 testes do robô aprovados. Alterações de código locais; sem implantação de código. As 33 publicações foram aplicadas e verificadas na API de produção.

[Dados em JSON](relatorio-fontes.json). Os relatórios completos, snapshots e evidências permanecem privados em `back-end/reports/fontes/`.
