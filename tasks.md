# Execução do projeto SERVE

Atualizado em 10/12/2026. Este arquivo concentra decisões, estado conhecido e próximas tarefas. Os manuais em `docs/` explicam os contratos; os JSONs preservam as evidências. Contagens históricas não substituem consulta atual às fontes.

## Etapa atual: preparação por empreendimento

A captura das 85 tabelas selecionadas está concluída; o censo independente cobre 12 delas. A prioridade é concluir os empreendimentos com poucas pendências antes de ampliar os layouts complexos.

- [x] Abrir o portfólio pela fila de empreendimentos, mantendo a visão de unidades internas.
- [x] Mostrar pendências e origem por grupo, priorizando grupos com menos motivos de revisão.
- [x] Disponibilizar prévia administrativa dos cadastros salvos, incluindo rascunhos, sem publicá-los.
- [x] Identificar internamente a unidade de origem do menor preço, preservando os valores individuais.
- [x] Vincular tipo, quartos e faixas de área na apresentação, separando área total e privativa.
- [x] Excluir ofertas explicitamente indisponíveis na última tabela vinculada da apresentação pública, sem apagar cadastros.
- [x] Sinalizar grupos relacionados, inclusive Sandro Barros/SETAI Sandro Barros, sem fundir origens automaticamente.
- [x] Consolidar os relatórios Markdown repetidos e corrigir a documentação de agrupamento.

## Contrato comercial

Um anúncio por empreendimento, origem comercial conciliada, cidade e finalidade. Torres, áreas e tipos diferentes permanecem nos registros internos e nos resumos das respectivas tipologias. Venda e aluguel são separados. Origens diferentes exigem conciliação de identidade e condição comercial.

O preço inicial é o menor total positivo elegível dos membros do catálogo; o valor não é arredondado. Sinal, parcela, condomínio ou preço por m² não substituem o total. Presença no catálogo não confirma estoque atual. Ofertas explicitamente vendidas, reservadas ou indisponíveis não compõem preço e faixas; evidência desconhecida continua desconhecida.

Descrição do prédio e estoque exigem aprovação explícita e proveniência. Estoque exige validade. Galeria de seis a dez fotos, com vínculo e bytes conferidos, prioriza fachada, panorâmica, piscina e lazer. Interiores privados de unidades diferentes não são combinados. Identificação individual não pertence à ficha pública.

Não apagar unidades para reduzir a fila. A prévia não aprova conteúdo, mídia, disponibilidade nem publicação. Alterar somente o menor preço não muda a identidade do anúncio; mudanças de identidade ou retirada do representante exigem conferir os links antigos.

## Próximas entregas, por facilidade

| Ordem | Trabalho | Onde | Critério de conclusão |
| --- | --- | --- | --- |
| 1 | Conciliar oito rascunhos Sandro Barros/SETAI | Fila administrativa, referências e evidências Pirâmide | Identidade, origem e condição comprovadas; sem fusão automática por nome |
| 2 | Completar Brascon e Holanda | Complementos por referência em `apps/robot/` | Localização/tipo/área documentados; permuta e garagem sem preço inventado |
| 3 | Concluir Urban Prime | Book, plantas e tabela vinculada | Área, logradouro, estoque e mídia conferidos |
| 4 | Complementar DRX por projeto | Parser e contexto documental | Resolver localização restante, disponibilidade e promoções; preservar censo 122/122 |
| 5 | Publicar grupos elegíveis | Planejador, editor e política de publicação | Releitura da fonte, preço e imagens aprovados; verificação pública e comprovante |
| 6 | Ampliar leitura espacial/OCR | Compartilhado, ARC e demais referências | Censo independente, página/SHA256 e comparação dos valores antes/depois |
| 7 | Medir progresso por empreendimento | Diagnósticos e painel | Preparados/publicados, bloqueios resolvidos e tempo por grupo |

- [ ] Conciliar versões e as 170 sugestões históricas de duplicação entre fontes sem escolher preço arbitrariamente.
- [ ] Ampliar o censo independente para as 73 tabelas restantes. A saída do parser não quantifica unidades ainda ausentes.
- [ ] Homologar OCR com células mescladas, legendas, escala de preço e páginas escaneadas; manter alertas nos casos ambíguos.
- [ ] Conferir elegibilidade comercial integral dos membros usados no preço inicial. O veto à indisponibilidade explícita não comprova vigência de preço ou estoque.
- [ ] Revalidar links quando o representante deixa o catálogo; avaliar identidade persistente de empreendimento.
- [ ] Conferir descrição, estoque vigente e mídia no catálogo real antes de novas publicações.

## Escopo conhecido e limites

Inventário/extração/classificação: evidências de 06–07/12/2026. Última conferência de implantação em 10/12: revisão `d8e0781`, 279 registros publicados e 16 rascunhos; apresentação pública com 12 anúncios, dez empreendimentos e 279 unidades de catálogo. Nenhum estoque confirmado aprovado nessa conferência. Esta revisão de código não altera produção.

| Indicador | Quantidade |
| --- | ---: |
| Fontes / pastas / arquivos | 16 / 730 / 5.893 |
| Categorizados / excluídos das galerias / pendentes | 2.324 / 1.082 / 2.487 |
| Classificação resolvida, incluindo exclusões | 57,8% |
| Tabelas selecionadas / extraídas | 85 / 85 |
| Com censo independente / sem censo | 12 / 73 |
| Cobertura de censo das tabelas | 14,1% |
| Ofertas candidatas, incluindo versões e indisponíveis | 4.277 |
| Candidatos com campos estruturais completos | 633 |
| Tarefas de revisão deduplicadas na conferência | 4.214 |
| Novas ofertas liberadas na última conferência de captura | 0 |
| Novas publicações nesta revisão de código | 0 |

Extração de 100% das tabelas selecionadas não significa 100% dos imóveis encontrados ou publicáveis. Bloqueios se sobrepõem; candidatos não equivalem a anúncios únicos.

## Fontes e próxima pendência

| Fonte comercial | Candidatos | Principais pendências e próximo trabalho |
| --- | ---: | --- |
| Alliance | 503 | 187 fora da área atendida; 13 conflitos entre quartos e suítes. Conferir tipologias conflitantes e censo das 18 tabelas. |
| MGA | 299 | Cidade ausente em 277; natureza da área pendente em 129; preço pendente em 50. Complementar por empreendimento e conciliar versões. |
| ARC Space | 230 | Localização, natureza de área e disponibilidade pendentes nos 230. Censo e revisão das plantas; preços ocultos não são valores comerciais atuais. |
| DRX | 122 | Cidade/bairro ausentes em 94; disponibilidade pendente em 98 e promoção a conferir em 78. O enriquecimento de quartos/suítes/vagas já foi implementado. |
| Urban Prime | 13 | Censo 13/13; natureza da área e disponibilidade pendentes nos 13. Confirmar logradouro e condições comerciais, depois mídia. |
| Pirâmide | 224 | 19 indisponíveis fora da fila de complementação. Nos demais, disponibilidade pendente em 205, cidade em 181 e bairro em 171. Tratar cada layout separadamente. |
| MOSS / Icon | 22 | Versão concluída: 21 disponíveis publicados e uma reservada excluída. Monitorar alteração do documento; não reabrir tarefas por alertas históricos do parser. |
| Compartilhado | 1.920 | 352 indisponíveis fora da complementação. Restam 1.187 com preço pendente, 1.359 com natureza de área pendente e 1.363 sem disponibilidade comprovada. Priorizar escala/legenda por referência Get, Raveo e Eloy. |
| TF | 73 | 30 indisponíveis fora da complementação. Nos 43 restantes, natureza de área e disponibilidade pendentes; cidade ausente em 41. Preservar preços malformados para conferência. |
| Brascon avulsos | 5 | Censo 5/5; bairro ausente em três, tipo em dois e cidade em um. Completar fichas individuais com evidência. |
| Elevare | 170 | Conflitos de endereço/bairro nos 170; cidade ausente nos 170 e preço em 48. Conciliar versões MGA/06/09 sem escolher preço arbitrariamente. |
| Bauten | 161 | Cidade ausente nos 161; vigência expirada e natureza da área pendente em 127; bairro ausente em 88. Solicitar/conferir versão comercial atual e completar localização por projeto. |
| Mídia complementar | 0 | Vincular arquivos apenas a referências comprovadas; não cria ofertas comerciais. |
| Avulsos Holanda | 8 | Censo 8/8; duas permutas sem identidade/preço de venda e uma pendência de natureza da área. Tratar permuta e garagem conforme tipos suportados. |
| Gold Hotel Tambaú | 177 | 112 indisponíveis fora da complementação; 65 com vigência expirada e layout a homologar. Obter tabela atual antes de liberar ofertas. |
| Gold Hotel Bessa | 350 | 28 indisponíveis fora da complementação; 322 com vigência expirada, disponibilidade e natureza de área pendentes. Conferir cidade e nova versão. |

As contagens acima são diagnósticos das evidências salvas, não uma nova consulta ao estoque. DRX: a revisão mais recente completou localização em 28 candidatos; faltam 94, com disponibilidade pendente em 98 e promoção em 78. Os censos confirmados são DRX (oito tabelas), Urban Prime, MOSS/Icon, Brascon e Holanda: 12 no total. As demais 73 tabelas exigem censo.

## Pendências anteriores preservadas

Captação de proprietários, persistência/idempotência de leads, ViaCEP, endereço estruturado, filtros dependentes, Leaflet e layout responsivo estão implementados. Restam verificações no ambiente real:

- [ ] Confirmar entrega efetiva da notificação Gmail SMTP ao destinatário configurado; os testes locais usam transporte em memória.
- [ ] Revisar ruas, números, complementos e coordenadas do catálogo legado sem inferir precisão ausente.
- [ ] Conferir filtros, mapas e cobertura do geocodificador no catálogo real de João Pessoa, Cabedelo e Bananeiras.
- [ ] Validar dispositivo físico e Safari; a regressão cobre Chromium desktop e celular emulado.

## Referências e validação

- [Arquitetura e comandos](docs/robot-extracao.md), [contratos por referência](docs/robot-referencias.md), [censo](docs/robot-cobertura-construtoras.md).
- [Agrupamento e prévia](docs/robot-publicacoes-agrupadas.md), [conteúdo do empreendimento](docs/apresentacao-empreendimentos.md), [galerias](docs/robot-galerias.md), [sincronização MGA](docs/robot-mga-sincronizacao.md).
- Evidências: [escopo](docs/relatorio-fontes.json), [classificação](docs/automacao-pendencias.json), [invariantes](docs/conferencias-2026-12-07.json), [publicações](docs/publicacoes-2026-12-07.json).

Relatórios privados, backups e transcrições permanecem em `back-end/reports/`, ignorados pelo Git. Nenhuma credencial integra esta documentação. Os históricos Markdown redundantes foram absorvidos aqui; os contratos especializados e comprovantes continuam separados.

Validação local: testes Django dentro de `back-end` com `--settings=config.test_settings`, build em `front-end` e `front-end/tests/run-local.py` na raiz. O navegador utiliza banco e mídia descartáveis.

Resultado desta revisão: **272 testes** de propriedades, robô e conteúdo aprovados; build Angular aprovado; regressão em Chromium desktop e celular aprovada, incluindo fila e prévia privada. Sem migrações pendentes. Na suíte completa, 311 dos 312 testes passaram; o teste de escape de mídia por link simbólico não executou sua verificação porque o Windows recusou criar o link (`WinError 1314`). Revalidar esse teste em ambiente com suporte a symlinks. Capturas em `back-end/reports/contexto-2026-12-10/`.

Conferência documental do caso SETAI: o snapshot local `back-end/reports/setai/audit-current.json` contém oito unidades de fonte, oito vinculadas localmente e oito rascunhos importados em produção, sem linhas de extração não conciliadas. É evidência histórica; não substitui releitura atual de disponibilidade nem comprova que todas as origens semelhantes podem compartilhar o anúncio.
