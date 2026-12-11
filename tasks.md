# Execução do projeto SERVE

Atualizado em 10/12/2026. Este arquivo concentra decisões, estado conhecido e próximas tarefas. Os manuais em `docs/` explicam os contratos; os JSONs preservam as evidências. Contagens históricas não substituem consulta atual às fontes.

Revisão posterior em produção via MCP: versão `2575b95` implantada, galeria MOSS ampliada de seis para dez fotos, galeria manual SETAI selecionada de 18 para dez e descrições de book conferidas para os dois empreendimentos. Os oito rascunhos SETAI receberam descrição compartilhada, mas ainda exigem reconferência de preço/vigência e disponibilidade. Brisas e Alteza receberam agrupamento. Permanecem 279 unidades publicadas e 16 rascunhos, sem nova publicação ou aprovação de estoque. [Comprovante resumido](docs/revisao-producao-2026-12-10.json).

## Etapa atual: preparação por empreendimento

MCP geral: implementadas submissão de campos por IA externa, anexos privados com retorno visual, vinculação de fotos a rascunhos e serviço remoto autenticado na API. As ferramentas MGA foram mantidas como compatibilidade. [Contrato e conexão](docs/mcp-geral.md). O comando `enviar-evidencias` transfere a conciliação ao estágio privado do servidor, sem importar ou publicar imóveis.

Implantação posterior concluída em 10/12: código `1daec74`, API/frontend/MCP reconstruídos, 85 tabelas e 4.277 candidatos enviados ao estágio privado com zero erros. MCP público validado com SDK oficial, 16 ferramentas e envio/leitura visual de anexo privado. Mantidos 12 anúncios, 279 unidades publicadas e 16 rascunhos; zero novas importações de imóveis ou publicações. [Comprovante](docs/producao-mcp-2026-12-10.json). As observações de execução local abaixo descrevem a rodada anterior à implantação.

Conciliação em 10/12: removida a limitação às três cidades, preservando cidade/bairro/UF do documento. Reavaliadas 85 tabelas e 4.277 candidatos: **849 campos preenchidos, 20 endereços corrigidos e 19 valores sem suporte retirados**. Os 187 Alliance em RN não são bloqueados por geografia. Rastreados **121 ajustes assistidos por IA**, sem contar regras determinísticas como IA. Preços, áreas, tipos e finalidades preservados. [Funcionamento](docs/localidades-e-revisao-assistida.md), [relatório por fonte](docs/localidades-fontes-2026-12-10.json). Alterações locais, sem publicação ou escrita em produção.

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

Inventário/extração/classificação: evidências de 06–07/12/2026. Última conferência de produção em 10/12: revisão `2575b95`, 279 registros publicados e 16 rascunhos; apresentação pública com 12 anúncios, dez grupos de empreendimento e 279 unidades de catálogo. Nenhum estoque confirmado aprovado nessa conferência. Comparados os 295 cadastros ao backup e verificadas as 82 imagens dos 12 anúncios, sem divergências comerciais ou falhas de carregamento.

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
| Alliance | 503 | Geografia liberada: 180 Ibiá Pipa em Tibau do Sul/RN e sete Aura em Natal/RN. Restam 13 conflitos quartos/suítes, censo das 18 tabelas e conferências comerciais/mídia. |
| MGA | 299 | Cidade ausente em 277; natureza da área pendente em 129; preço pendente em 50. Complementar por empreendimento e conciliar versões. |
| ARC Space | 230 | Localização, natureza de área e disponibilidade pendentes nos 230. Censo e revisão das plantas; preços ocultos não são valores comerciais atuais. |
| DRX | 122 | Cidade/bairro ausentes em 94; disponibilidade pendente em 98 e promoção a conferir em 78. O enriquecimento de quartos/suítes/vagas já foi implementado. |
| Urban Prime | 13 | Censo 13/13; natureza da área e disponibilidade pendentes nos 13. Confirmar logradouro e condições comerciais, depois mídia. |
| Pirâmide | 224 | 19 indisponíveis fora da fila de complementação. Cidade dos oito Sandro Barros documentada pelo book; restam 173 sem cidade. Disponibilidade, tipologia e demais campos continuam por referência. |
| MOSS / Icon | 22 | Versão concluída: 21 disponíveis publicados e uma reservada excluída. Monitorar alteração do documento; não reabrir tarefas por alertas históricos do parser. |
| Compartilhado | 1.920 | 352 indisponíveis fora da complementação. Restam 1.187 com preço pendente, 1.359 com natureza de área pendente e 1.363 sem disponibilidade comprovada. Priorizar escala/legenda por referência Get, Raveo e Eloy. |
| TF | 73 | 30 indisponíveis fora da complementação. Nos 43 restantes, natureza de área e disponibilidade pendentes; cidade ausente em 41. Preservar preços malformados para conferência. |
| Brascon avulsos | 5 | Censo 5/5; bairro The Diamond recuperado do título da ficha. Restam bairro em dois, tipo em dois e cidade em um; não presumir João Pessoa pelo bairro. |
| Elevare | 170 | Conflitos de endereço/bairro nos 170; cidade ausente nos 170 e preço em 48. Conciliar versões MGA/06/09 sem escolher preço arbitrariamente. |
| Bauten | 161 | Farol 137: localização dos 20 candidatos recuperada da página 2. Restam 141 sem cidade; vigência, área e versão comercial exigem conferência. Detalhes no relatório de localidades. |
| Mídia complementar | 0 | Vincular arquivos apenas a referências comprovadas; não cria ofertas comerciais. |
| Avulsos Holanda | 8 | Censo 8/8. Retiradas cidade/UF presumidas e bairro herdado das duas fichas Prime; confirmar localidade por documento. Permutas e garagem continuam exigindo tratamento próprio. |
| Gold Hotel Tambaú | 177 | 112 indisponíveis fora da complementação; 65 com vigência expirada e layout a homologar. Obter tabela atual antes de liberar ofertas. |
| Gold Hotel Bessa | 350 | 28 indisponíveis fora da complementação; 322 com vigência expirada, disponibilidade e natureza de área pendentes. Conferir cidade e nova versão. |

As contagens acima são diagnósticos das evidências salvas, não uma nova consulta ao estoque. DRX: a revisão mais recente completou localização em 28 candidatos; faltam 94, com disponibilidade pendente em 98 e promoção em 78. Os censos confirmados são DRX (oito tabelas), Urban Prime, MOSS/Icon, Brascon e Holanda: 12 no total. As demais 73 tabelas exigem censo.

## Pendências anteriores preservadas

Captação de proprietários, persistência/idempotência de leads, ViaCEP, endereço estruturado, filtros dependentes, Leaflet e layout responsivo estão implementados. Restam verificações no ambiente real:

- [ ] Confirmar entrega efetiva da notificação Gmail SMTP ao destinatário configurado; os testes locais usam transporte em memória.
- [ ] Revisar ruas, números, complementos e coordenadas do catálogo legado sem inferir precisão ausente.
- [ ] Conferir filtros, mapas e cobertura do geocodificador no catálogo real de João Pessoa, Cabedelo e Bananeiras.
- [ ] Validar dispositivo físico e Safari; a regressão cobre Chromium desktop e celular emulado.

## Continuação das localidades

- [x] Aceitar municípios e UFs brasileiras documentados no extrator, cadastro, busca, ViaCEP e geocodificação.
- [x] Preservar o bairro de Bananeiras em vez de forçar Centro.
- [x] Identificar complementos assistidos por IA com hash, página, trecho, campo, valor anterior e revisão.
- [x] Conferir invariantes comerciais nos 4.277 candidatos e bloquear reaproveitamento de revisão quando muda a fonte.
- [ ] Obter documentos complementares que identifiquem os municípios ausentes: MGA 277, ARC 230, DRX 94, Pirâmide 173, Compartilhado 1.406, TF 71, Brascon um, Elevare 170, Bauten 141, Holanda oito e Hotel Bessa 350. Essas contagens incluem indisponíveis e versões; não equivalem a imóveis únicos.
- [ ] Conciliar os cadastros já importados com a nova evidência antes de sincronizar produção. Esta rodada não altera os 295 registros em produção.

Validação das localidades: 299 testes de propriedades, robô, localizações e conteúdo aprovados; build Angular aprovado e sem migrações novas. Regressão Chromium desktop/celular aprovada, incluindo cadastro em Recife/PE, cidade dinâmica e bairros correspondentes. Relatórios detalhados ficam em `back-end/reports/fontes/localidades-conferidas-2026-12-10*.json` e o resumo versionado em [localidades-fontes-2026-12-10.json](docs/localidades-fontes-2026-12-10.json).

## Referências e validação

- [Arquitetura e comandos](docs/robot-extracao.md), [contratos por referência](docs/robot-referencias.md), [censo](docs/robot-cobertura-construtoras.md).
- [Agrupamento e prévia](docs/robot-publicacoes-agrupadas.md), [conteúdo do empreendimento](docs/apresentacao-empreendimentos.md), [galerias](docs/robot-galerias.md), [sincronização MGA](docs/robot-mga-sincronizacao.md).
- Evidências: [escopo](docs/relatorio-fontes.json), [classificação](docs/automacao-pendencias.json), [invariantes](docs/conferencias-2026-12-07.json), [publicações](docs/publicacoes-2026-12-07.json).

Relatórios privados, backups e transcrições permanecem em `back-end/reports/`, ignorados pelo Git. Nenhuma credencial integra esta documentação. Os históricos Markdown redundantes foram absorvidos aqui; os contratos especializados e comprovantes continuam separados.

Validação local: testes Django dentro de `back-end` com `--settings=config.test_settings`, build em `front-end` e `front-end/tests/run-local.py` na raiz. O navegador utiliza banco e mídia descartáveis.

Resultado desta revisão: **272 testes** de propriedades, robô e conteúdo aprovados; build Angular aprovado; regressão em Chromium desktop e celular aprovada, incluindo fila e prévia privada. Sem migrações pendentes. Na suíte completa, 311 dos 312 testes passaram; o teste de escape de mídia por link simbólico não executou sua verificação porque o Windows recusou criar o link (`WinError 1314`). Revalidar esse teste em ambiente com suporte a symlinks. Capturas em `back-end/reports/contexto-2026-12-10/`.

Conferência documental do caso SETAI: o snapshot local `back-end/reports/setai/audit-current.json` contém oito unidades de fonte, oito vinculadas localmente e oito rascunhos importados em produção, sem linhas de extração não conciliadas. É evidência histórica; não substitui releitura atual de disponibilidade nem comprova que todas as origens semelhantes podem compartilhar o anúncio.

## Evolução do catálogo MCP — 11/12/2026

Implementadas dez ferramentas administrativas adicionais: listagem, consulta, duplicidades, criação de rascunho, edição, anexo de imagem, validação, publicação, despublicação e indicadores. Reutilizam `AdminPropertySerializer`, JWT/perfil de equipe e agrupamento existentes. Incluem auditoria persistente por usuário e snapshots, idempotência e revalidação transacional antes de publicar. Migração nova: `properties.0017`. [Contrato e limites](docs/mcp-geral.md).

Deploy na VPS excluído desta rodada por orientação expressa do usuário em 11/12. Nenhum imóvel de produção é alterado por esta implementação local. Publicação exige conteúdo/estoque com aprovação vigente e fotos revisadas; anexar foto mantém vistoria pendente.

Validação desta evolução: 14 testes direcionados aprovados; suíte completa com 339 testes, dos quais 338 passaram e um teste preexistente de links simbólicos foi impedido pelo Windows (`WinError 1314`, `apps.common.tests.ProductionMediaTests.test_cannot_escape_media_root_even_through_symlinks`). `manage.py check` e `makemigrations --check --dry-run` aprovados. As dez ferramentas e o encaminhamento do JWT foram conferidos em testes do MCP; criação, edição, imagem, duplicidades, publicação/despublicação e privacidade pública foram exercitados na API local. A suíte usa SQLite; o bloqueio entre processos com PostgreSQL não foi exercitado neste ambiente. Docker local indisponível (daemon desligado); sem build de containers nem testes na VPS.

## Preparação completa do catálogo MCP — 11/12/2026

- [x] Acrescentar 35 ferramentas de preparação (61 no servidor), com contrato `admin-catalog-2` exportado dos schemas reais.
- [x] Gerir mídia: listar, visualizar bytes nativos, classificar, ordenar, definir capa, revisar com hash/evidências e remover vínculo com auditoria.
- [x] Versionar conteúdo compartilhado e registrar aprovação/rejeição documental, com invalidação após edição.
- [x] Registrar evidências comerciais e distinguir confirmação vigente, tabela, sujeito a confirmação, desconhecido e indisponível.
- [x] Atualizar valores/áreas com correspondência documental e histórico; preservar as pendências originais e registrar suas resoluções comprovadas.
- [x] Acrescentar propostas de perfis individuais, terrenos/lotes e empreendimentos; aprovação humana explícita por superusuário, com auditoria e versões imutáveis.
- [x] Diagnosticar agrupamento/duplicidades, corrigir identidade mediante evidências, simular impacto e publicar elegíveis com resultados parciais explícitos.
- [x] Implementar fila persistente e inicialmente pausada, com um slot, prioridades, revisão, cancelamento, retomada após concessão expirada e permissões reconferidas na execução.
- [x] Reaproveitar Celery/Redis e o worker com concorrência um; oferecer execução de uma tarefa por comando administrativo.
- [x] Exibir aviso comercial na API, nos cards e na ficha quando houver novas referências comerciais; manter fontes e revisões fora das respostas públicas.
- [x] Cobrir ciclo individual/coletivo, importação idempotente de múltiplas unidades, mídia, revisão, autorização, auditoria, fila, recuperação e integração real MCP→HTTP JWT→Django.
- [x] Preparar [relatório histórico dos cinco casos e plano pausado das quatro importações](docs/homologacao-catalogo-mcp-2026-12-11.json), sem criar tarefas de produção ou inventar IDs.
- [x] Homologar com dados e bytes atuais do servidor: a operação local posterior desta data consultou o contrato `admin-catalog-2` por HTTPS com TLS validado, revisou mídia real e realizou chamadas administrativas auditadas. Brisas já estava publicado; o snapshot anterior não foi usado como estado atual. Ver [recibo da operação local](docs/operacao-mcp-local-2026-12-11.json).
- [ ] Aprovar administrativamente as políticas concretas aplicáveis antes de usá-las; nenhuma proposta foi ativada silenciosamente.
- [ ] Executar o teste de concorrência real em PostgreSQL e revalidar o teste de links simbólicos em Linux/ambiente compatível.

Migrations: `properties.0018` a `0020`. A configuração de fila é persistente no banco, não na memória do Celery. Importação usa candidatos previamente extraídos pelos fluxos existentes, e preparação não aprova evidências ou mídia automaticamente. Nenhuma publicação existente foi alterada nesta rodada. A implantação na VPS continua fora do escopo, conforme orientação do usuário.

Documentação: [contrato e operação](docs/mcp-geral.md), [schemas MCP](docs/mcp-contrato-admin-catalog-2.json), [relatório de testes](docs/testes-catalogo-mcp-2026-12-11.json).

Verificação final desta evolução: **38 testes direcionados aprovados**, incluindo integração HTTP real com JWT; suíte completa com **364 testes: 362 aprovados, um erro ambiental preexistente de symlink no Windows e um teste de concorrência PostgreSQL pulado no SQLite**. Build Angular de produção aprovado; Django sem problemas e migrations sem divergência. O código foi separado em commits de domínio/fila, ferramentas/contrato MCP, apresentação pública e documentação/homologação. Relatórios detalhados locais continuam em `back-end/reports/`; o resumo versionado registra as limitações sem declarar homologação atual de produção.

## Operação local e catálogo — 11/12/2026

MCP `serve-local` configurado e exercitado por STDIO com 61 ferramentas e renovação de JWT a partir de recibo privado. O serviço HTTP não herda essa credencial. Cinco testes direcionados aprovados. Sem deploy de containers ou alteração na VPS.

Foram criados 119 rascunhos a partir de cinco extrações privadas do Drive: Vita 44, Arian 64, Mirai cinco ofertas de venda e cinco de aluguel, Praia Bela um terreno. Oito linhas SETAI existentes foram conciliadas sem reimportação. Disponibilidade e preços dos 134 rascunhos tratados foram confirmados explicitamente pelo operador até junho de 2027, com vigência registrada até 30/06/2027 23:59:59 -03:00 e datas históricas das tabelas preservadas.

Publicadas oito unidades SETAI em um único anúncio; mediante confirmação de que era o mesmo estoque, o anúncio manual duplicado retornou a rascunho com histórico e mídia preservados. Uma unidade Arian foi publicada; outras 63 receberam resultado parcial explícito por galeria. Os perfis propostos seguem sem aprovação humana no backend. Campos sem comprovação, áreas sem natureza declarada e fotos de terrenos permanecem pendentes.

Conferência final: 414 cadastros, 288 publicados, 126 rascunhos e 14 anúncios públicos. Nenhum dos 126 rascunhos restantes é elegível segundo o diagnóstico atual. O resumo comercial conta 72 unidades confirmadas nos dois novos grupos públicos, incluindo os 63 rascunhos Arian; nove unidades foram efetivamente publicadas nesta rodada. [Recibo resumido e pendências](docs/operacao-mcp-local-2026-12-11.json); [configuração local](docs/mcp-local.md).
