# Referências das fontes imobiliárias

Conferência DRX em 07/12/2026: **8/8 tabelas e 122/122 ofertas mapeadas** na versão auditada. `drx-1.2` completa cidade/bairro/endereço somente com trecho explícito do imóvel, preservando conflitos. Marall, Sand e Sonatto não passam a disponíveis por constarem na tabela: são 98 ofertas sem disponibilidade explícita. Sonatto mantém preço promocional e original separados na evidência. A homologação comercial e a revisão de mídia seguem pendentes.

DRX `drx-1.1` agora extrai quartos/suítes da tipologia e vagas apenas quando a coluna de garagem é numérica. VGR permanece textual na evidência e situação desconhecida continua pendente. [Diagnóstico por construtora e fonte](pendencias-construtoras.md), com detalhamento regenerável pelo comando `diagnosticar-fontes`.

Revisão ARC em 07/12/2026: parser `arc-space-1.1`, referência `01:arc-space:comercial`. Dez identificações recuperadas por rótulo sobreposto ou pavimento + área adjacente; 230 candidatos no total. Valores da planta e disponibilidade permanecem bloqueados. As demais fontes mantêm as contagens anteriores.

Catálogo de regras atualizado em 06/12/2026. Nomes e códigos
são internos. A origem não comprova construtora, localização ou disponibilidade.
O catálogo completo por arquivo é gerado em `references` no relatório de extração
ou replay, com ID Drive, nome original, nome canônico, variante, parser e contagens.
Os IDs de pasta oficiais continuam em `apps/robot/sources.py`, sem duplicar cadastro.

| Fonte | Referência / nomes adotados | Pontos específicos e requisitos |
| --- | --- | --- |
| BASE-01 | `BASE-01:<projeto>:comercial` / Alliance | Último preço após situação é total; não confundir parcelas. Terrenos usam área total. Cidades fora da cobertura ficam bloqueadas. |
| BASE-02 | `BASE-02:<projeto>:comercial` / MGA | Tabelas com torres, células mescladas e venda/locação. Elevare usa área total por regra aprovada; Mondo/Mondo 2 têm contexto confirmado. Ausência de preço não prova venda. |
| 01 | `01:arc-space:comercial` / ARC Space | PDF de 24,7 MB extraído em 14 páginas; 230 candidatos com leitor específico. Plantas possuem preços ocultos: somente a tabela alinhada fornece valores. Responsável direto, censo e situação comercial seguem pendentes. |
| 02 | `02:<projeto>:comercial` / Hyde Park, Marall Park, Ocean Art Park, Park Arbory, Park H2orizon, Park Sonatto, Reef Park, Sand Park | Preço total por cabeçalho. Hyde tem `HYDE 09`; Ocean Art distingue loja. Sonatto mantém preço original/promocional e exige conferência. Não usar entrada/chaves como preço. |
| 03 | `03:urban-prime:comercial` / Urban Prime | 13/13 mapeados. Primeiro valor anterior a SINAL é total. Cidade/bairro e tipo/quartos complementados pelo book e plantas compatíveis. Logradouro, natureza da área e disponibilidade seguem pendentes. |
| 04 | `04:<projeto>:<variante>` / catálogo Pirâmide | Rotas distintas para cada layout, descritas abaixo. Não herdar construtora da pasta. |
| 05 | `05:moss:comercial` / MOSS, origem Icon | 22/22 ofertas conferidas: 21 disponíveis publicados e uma reservada excluída. Book fornece localização; mídia e resposta pública verificadas. Versão concluída, sob monitoramento. |
| 06 | `06:<projeto>:<variante>` / compartilhado | Raveo por coordenadas; Eloy financiado por torre; Elevare com parser MGA; avulsos por item. Mapas Get e mapa Eloy geral ainda precisam de leitores próprios. |
| 07 | `07:<projeto>:comercial` / TF | TF Breezy 3 Ruas; TF Connect Residence; TF Essenza Residence; TF Ville Design Residence; TF Jardins 3 Ruas; TF Vivant 2 Residence; Casa no Valentina; Flat Quartz; Residencial Dokimos; Terreno Beach Plaza. |
| 08 | `08:<projeto>:comercial` / Brascon avulsos | Cada imóvel individual; salas 601 e 603 separadas somente pela identificação explícita. Condomínio não é preço de venda. Não completar cidade/bairro por suposição. |
| 09 | `09:elevare:comercial` / Elevare | Mesmo empreendimento nas fontes MGA/06/09, mas ofertas e versões preservadas. Comparação de preços aponta conflito; não atualiza anúncio automaticamente. |
| 10 | `10:<projeto>:<variante>` / Bauten Parque, Ceety Miramar, Farol 137, Flow One, Origami, Tekoá | Preço inteiro ou com centavos; travessões decorativos não são sinal negativo. Vagas rotativas permanecem textuais na evidência. Rodapés não são unidades. Tekoá separa casas/apartamentos e torre A/B. |
| 11 | mídia complementar / Externas finais | Sem tabela e sem criação de imóvel. Exige vínculo manual ao empreendimento/unidade. Não inferir fachada pelo nome genérico. |
| 12 | `12:<projeto>:comercial` / avulsos Holanda | 8/8 ofertas conferidas, incluindo dois terrenos somente por permuta. Garagem não vira terreno; tipo não suportado fica pendente. Permutas sem preço/cadastro não recebem valores ou unidades inventadas. Sem procura de imagens nessa fonte. |
| 13 | `13:gold-hotel-tambau:comercial` / Gold Hotel Tambaú | Coluna Valor Total após financiamento; situação Vendido preservada sem preço. Área Privativa explícita. Validade até 30/11/2026 expirada em 04/12. |
| 14 | `14:gold-hotel-bessa:comercial` / Gold Hotel Bessa | Referência distinta de Tambaú; categorias L/LP/SJ preservadas. Situação vazia não prova disponibilidade. Área Privativa Total exige conferir natureza; entrega textual e validade preservadas. |

## Particularidades da fonte 04

| Referência | Regra observada |
| --- | --- |
| `04:vita-manaira:comercial` | O scanner trouxe “Vita Monteiro”; o cabeçalho do documento identifica “VITA MANAIRA”. Alias exato mantém ambos os nomes. A coluna monetária sem rótulo precisa de homologação; entrada/parcelas ficam separadas. |
| `04:terreno-praia-bela:comercial` | Nome explícito no arquivo e ficha. Lote 17, quadra 12; área 1.050 m² e preço na ficha. “Chácara de Pitimbu” fica no endereço original, sem inventar cidade. |
| `04:sandro-barros:comercial` | Unidade e valor na grade própria; área genérica exige conferir natureza. |
| `04:mondo:comercial` | Colunas separadas de venda e locação das salas; cria candidatos de finalidades distintas sem somar os valores. |
| `04:mirai:comercial` | Leitor específico de blocos A/B/C/D; 24 imóveis em 29 ofertas/ocorrências, incluindo venda e aluguel separados para cinco unidades. Colunas Valor m2 não são preço total. Vendidos/alugados mantêm preço ausente; disponibilidade dos demais, vigência e natureza da área exigem conferência. |
| `04:arian:comercial` | Cabeçalho UNIDAD/E e áreas interna/acessória/total. Preserva códigos como `003A`; não descarta zeros. |
| `04:new-wave:comercial` | Descrição e vaga por unidade; área total explícita. Valores de sinal e financiamento não substituem total. |
| `04:piramide-intermares:venda` | Ficha do apartamento 203, oferta de venda. Endereço e identidade da unidade preservados. |
| `04:piramide-intermares:locacao` | Mesma unidade; aluguel R$ 2.530,00 separado de condomínio e pacote R$ 2.986,91. Não usar o pacote como aluguel líquido. |
| `04:aqua:comercial` | Duas seções com colunas diferentes: lojas e apartamentos. Lojas mantêm área interna/externa/total na evidência. |

## Particularidades da fonte 06

- `06:raveo:comercial`: 230 âncoras de unidades com retângulos e palavras associadas.
  Valores abreviados `$ 2.365` não têm escala comprovada; `valor` permanece vazio.
  Palavras que ultrapassam a célula geram associação ambígua. Só situações textuais
  inequívocas são classificadas; a ausência de “Vendido” não prova disponibilidade.
- `06:eloy-residence:financiamento-torre-a` a `-d`: cabeçalhos preservados entre
  páginas, unidade e torre separadas, condição CAIXA mantida para conferência.
  Área como `55,50 + 9,52` não é somada nem classificada automaticamente.
- `06:eloy-residence:comercial`: mapa geral com preços abreviados ainda pendente.
- `06:get-for-you:comercial`, `06:get-a-way:comercial`,
  `06:get-running:comercial`, `06:get-summer:comercial`,
  `06:get-like:torres-a-b`, `06:get-like:lojas`: leitores de células/faixas agora retornam candidatos. Get For You cruza páginas com contagem de colunas compatível; Eloy preserva torre. Fragmentos, escala de preços e legenda seguem pendentes, sem certificar cobertura integral.
- `06:elevare:comercial`: preservar todas as versões junto às fontes BASE-02 e 09.
- `06:avulsos-construtora-tropical:comercial`: catálogo comercial; a empresa no nome
  não se torna construtora de cada item. Edifício, unidade, tipo, situação e preço
  são lidos por linha. Lotes agrupados mantêm preço do conjunto, sem multiplicação
  por lote. “Campos do Conde” não comprova cidade Conde.

## Particularidades TF e complementos

`TF CONECT` é alias exato de **TF Connect Residence**; `TF JARDINS` é **TF Jardins
3 Ruas**. A grade reconhece `APT.` e `N.º`. Continuações de descrição pertencem
à última unidade explícita. Identificações repetidas, como 004 disponível/vendida,
ficam marcadas em todas as ocorrências. Não escolher arbitrariamente uma delas.

Valores `459.00,00`, `349.00,00` ou `349,000,00` são inválidos; manter preço vazio
e o original para revisão. Áreas de jardim/cobertura não são automaticamente
somadas à área interna. Vaga de moto e vaga rotativa não viram vaga de carro.
O endereço da sede TF no cabeçalho não é endereço do imóvel avulso.

Complementos exigem trecho, página e método. Endereço explícito pode fornecer
cidade/bairro quando esses nomes aparecem no próprio endereço; bairro isolado não
define cidade. Datas numéricas e textuais de entrega/validade são normalizadas.
Conflitos conservam o campo existente e acrescentam aviso. Oferta vencida continua
catalogada, mas exige atualização e conferência comercial antes de importação.

## Imagens e plantas por referência

Fachada/lazer comuns podem ser compartilhados apenas dentro de um projeto
identificado; interiores precisam corresponder à unidade/tipologia/final e torre.
Avulsos exigem pasta da unidade, com lote/quadra quando aplicável. Tekoá casas não
recebe interiores de apartamentos; os dois hotéis nunca compartilham referências.
Plantas técnicas não viram fotos públicas. Mapear a associação não equivale a
baixar, vincular ou vistoriar imagens: isso continua pendente para novos perfis.

Para quantidade/ordem e preservação de galerias manuais, consulte
[`robot-galerias.md`](robot-galerias.md). O fluxo multifuente continua sem agendar
galeria automaticamente; não promover um vínculo de referência a vínculo de imagem
sem evidência de empreendimento e unidade.


## Evolução conferida em 06/12/2026

- `05:moss:comercial`: censo 22/22; 21 disponíveis publicados em produção, uma reservada excluída. Localização vem do book MOSS. Galerias de seis imagens comuns do próprio projeto foram revisadas por URL e SHA256, com backup antes dos ajustes. Referência concluída para a versão auditada, em monitoramento; mudança no documento reabre a conferência.
- `03:urban-prime:comercial`: censo 13/13. Complemento `Urban Prime - Book de Vendas.pdf`, ID `1hMigMzGpNrs01YT7uLPg7aEDAI65T3ai`, SHA256 `e7de5149710861d598bcce1211727765862fe73c00db5231e05d8e58d48ecb19`, conferido visualmente. Página 4: Jardim Oceania, João Pessoa. Plantas: final 01, pavimentos 1–8, 22,32 m² (p.17); final 07, pavimentos 1–7, 25,66 m² (p.20); final 08, pavimentos 1–7, 19,57 m² (p.21); finais 09/10, pavimentos 1–7, 16,32/16,74 m² (p.22). Só a combinação exata unidade/área autoriza tipo flat e um quarto; a planta não prova área privativa nem disponibilidade.
- Página 23 do book Urban: Urbana Construções e Empreendimentos é indicada como empreendedora e ligada ao grupo Construtora Monteiro. Isso não comprova a construtora direta das unidades. Sem logradouro documentado, o endereço segue pendente.
- `08` e `12`: censos 5/5 e 8/8; pendências de campos, garagem e permutas continuam. As demais fontes comerciais ainda precisam de censo independente para medir cobertura; a fonte 11 contém somente mídia.

A matriz atualizada de todas as fontes, suas quantidades e próxima pendência fica em [notes.md](../notes.md). Trechos anteriores descrevem a arquitetura e limitações por layout; esta seção substitui o estado de publicação anterior a 06/12/2026.

As sete referências compartilhadas antes sem candidatos passaram a retornar 1.078 candidatos no total. Isso não atesta estoque disponível: inclui vendidos e registros com campos/identidade pendentes. Quantidades e estado de todas as fontes estão em [notes.md](../notes.md).

Na revisão espacial/OCR posterior, Running passou de 135 para 160 candidatos, Get Like torres de 171 para 337 e Eloy geral de 318 para 324. As seis células térreas Eloy adicionais mantêm áreas compostas/truncadas como evidência, sem inventar soma ou natureza. O replay complementa 193 registros Eloy por identidade e área exatas usando as tabelas de financiamento da mesma torre; mantém preços e condições das referências separados. `table_reading` aponta páginas que precisam de revisão de OCR/sobreposição. Nenhuma dessas métricas certifica disponibilidade ou cobertura integral da fonte.

## Escopo das mídias e conciliação de referência

O motor 2.0.2 registra se uma mídia é comum ao empreendimento, de unidade
explícita, privativa/modelo, ambígua ou técnica. `APTO107`, `Apt 108` e finais
numerados não viram áreas comuns; referências divergentes em nome/pasta exigem
revisão. Torre/bloco explícitos são mantidos no escopo e no agrupamento de
revisão. `Torre A e B` não autoriza escolher uma torre arbitrariamente.

Categorias herdadas por checksum dependem de projeto e contexto compatíveis e
não aprovam publicação. Vistoria reaproveitada de uma imagem de origem requer
SHA256, projeto, categoria e escopo iguais. A conversão/upload continua exigindo
conferência dos bytes efetivamente servidos, como no lote MGA já publicado.

O nome cadastrado `SETAI Sandro Barros` e a referência documental `Sandro Barros`
produziram oito sugestões com unidade, torre, preço e área coincidentes. O
planejador não renomeia o empreendimento nem confirma construtora, vigência ou
disponibilidade com isso. Essas pendências permanecem na revisão comercial.
Detalhes e filas atuais: [automacao-pendencias.md](automacao-pendencias.md).
