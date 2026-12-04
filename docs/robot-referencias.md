# Referências das fontes imobiliárias

Catálogo de regras observado nos documentos locais em 04/12/2026. Nomes e códigos
são internos. A origem não comprova construtora, localização ou disponibilidade.
O catálogo completo por arquivo é gerado em `references` no relatório de extração
ou replay, com ID Drive, nome original, nome canônico, variante, parser e contagens.
Os IDs de pasta oficiais continuam em `apps/robot/sources.py`, sem duplicar cadastro.

| Fonte | Referência / nomes adotados | Pontos específicos e requisitos |
| --- | --- | --- |
| BASE-01 | `BASE-01:<projeto>:comercial` / Alliance | Último preço após situação é total; não confundir parcelas. Terrenos usam área total. Cidades fora da cobertura ficam bloqueadas. |
| BASE-02 | `BASE-02:<projeto>:comercial` / MGA | Tabelas com torres, células mescladas e venda/locação. Elevare usa área total por regra aprovada; Mondo/Mondo 2 têm contexto confirmado. Ausência de preço não prova venda. |
| 01 | `01:arc-space:comercial` / ARC Space | Responsável Lavie/Space não confirmado. PDF de 24,7 MB bloqueado pelo limite de 15 MB. Obter versão menor ou projetar leitura limitada; layout ainda não homologado. |
| 02 | `02:<projeto>:comercial` / Hyde Park, Marall Park, Ocean Art Park, Park Arbory, Park H2orizon, Park Sonatto, Reef Park, Sand Park | Preço total por cabeçalho. Hyde tem `HYDE 09`; Ocean Art distingue loja. Sonatto mantém preço original/promocional e exige conferência. Não usar entrada/chaves como preço. |
| 03 | `03:urban-prime:comercial` / Urban Prime | Linhas nativas separam 13 unidades que a grade PDF mescla. Primeiro valor anterior a SINAL é total. Tipo, cidade, bairro e disponibilidade precisam de evidência. |
| 04 | `04:<projeto>:<variante>` / catálogo Pirâmide | Rotas distintas para cada layout, descritas abaixo. Não herdar construtora da pasta. |
| 05 | `05:moss:comercial` / MOSS, origem Icon | Fallback com revisão obrigatória. Validar natureza da área, tipologia, preço e vínculo com pastas de flats antes de homologar. |
| 06 | `06:<projeto>:<variante>` / compartilhado | Raveo por coordenadas; Eloy financiado por torre; Elevare com parser MGA; avulsos por item. Mapas Get e mapa Eloy geral ainda precisam de leitores próprios. |
| 07 | `07:<projeto>:comercial` / TF | TF Breezy 3 Ruas; TF Connect Residence; TF Essenza Residence; TF Ville Design Residence; TF Jardins 3 Ruas; TF Vivant 2 Residence; Casa no Valentina; Flat Quartz; Residencial Dokimos; Terreno Beach Plaza. |
| 08 | `08:<projeto>:comercial` / Brascon avulsos | Cada imóvel individual; salas 601 e 603 separadas somente pela identificação explícita. Condomínio não é preço de venda. Não completar cidade/bairro por suposição. |
| 09 | `09:elevare:comercial` / Elevare | Mesmo empreendimento nas fontes MGA/06/09, mas ofertas e versões preservadas. Comparação de preços aponta conflito; não atualiza anúncio automaticamente. |
| 10 | `10:<projeto>:<variante>` / Bauten Parque, Ceety Miramar, Farol 137, Flow One, Origami, Tekoá | Preço inteiro ou com centavos; travessões decorativos não são sinal negativo. Vagas rotativas permanecem textuais na evidência. Rodapés não são unidades. Tekoá separa casas/apartamentos e torre A/B. |
| 11 | mídia complementar / Externas finais | Sem tabela e sem criação de imóvel. Exige vínculo manual ao empreendimento/unidade. Não inferir fachada pelo nome genérico. |
| 12 | `12:<projeto>:comercial` / avulsos Holanda | Garagem não vira terreno; tipo não suportado fica pendente. Lote/quadra identificam terrenos; descrições e preço precisam de revisão individual. Sem procura de imagens nessa fonte. |
| 13 | `13:gold-hotel-tambau:comercial` / Gold Hotel Tambaú | Coluna Valor Total após financiamento; situação Vendido preservada sem preço. Área Privativa explícita. Validade até 30/11/2026 expirada em 04/12. |
| 14 | `14:gold-hotel-bessa:comercial` / Gold Hotel Bessa | Referência distinta de Tambaú; categorias L/LP/SJ preservadas. Situação vazia não prova disponibilidade. Área Privativa Total exige conferir natureza; entrega textual e validade preservadas. |

## Particularidades da fonte 04

| Referência | Regra observada |
| --- | --- |
| `04:vita-manaira:comercial` | O scanner trouxe “Vita Monteiro”; o cabeçalho do documento identifica “VITA MANAIRA”. Alias exato mantém ambos os nomes. A coluna monetária sem rótulo precisa de homologação; entrada/parcelas ficam separadas. |
| `04:terreno-praia-bela:comercial` | Nome explícito no arquivo e ficha. Lote 17, quadra 12; área 1.050 m² e preço na ficha. “Chácara de Pitimbu” fica no endereço original, sem inventar cidade. |
| `04:sandro-barros:comercial` | Unidade e valor na grade própria; área genérica exige conferir natureza. |
| `04:mondo:comercial` | Colunas separadas de venda e locação das salas; cria candidatos de finalidades distintas sem somar os valores. |
| `04:mirai:comercial` | Fallback pendente de homologação; blocos A/B e situações Alugado/Vendido precisam ser preservados e auditados. |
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
  `06:get-like:torres-a-b`, `06:get-like:lojas`: mapas e páginas OCR requerem
  alinhamento específico de unidade, torre, preço e legenda. Zero candidatos não
  significa zero estoque; manter os documentos como pendência de layout.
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
