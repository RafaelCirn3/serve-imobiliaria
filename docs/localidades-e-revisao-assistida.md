# Localidades e revisão assistida

O catálogo aceita cidades de qualquer UF brasileira. João Pessoa, Cabedelo e Bananeiras continuam como sugestões de cadastro, sem restringir a importação. Os filtros públicos carregam cidades dos imóveis publicados. ViaCEP e geocodificação recebem a UF informada; outros estados não são enviados como Paraíba. Bananeiras preserva o bairro do documento, sem substituir por Centro.

Nome de bairro, pasta ou sede da construtora não comprova município. Nomes iguais em estados diferentes são separados na identidade comercial; as chaves legadas da PB são preservadas.

## Conferência de 10/12/2026

Reprocessadas as evidências salvas de **85 tabelas / 4.277 candidatos**, sem consulta nova ao estoque. Comparação com a entrada original:

| Resultado | Campos |
| --- | ---: |
| UF preenchida | 746 |
| Cidade preenchida | 28 |
| Bairro preenchido | 35 |
| Logradouro preenchido | 20 |
| Número preenchido | 20 |
| Endereço truncado corrigido | 20 |
| Valores sem suporte retirados | 19 |

São **849 preenchimentos e 20 correções**, não 869 imóveis novos. Os 189 vetos geográficos antigos saíram, incluindo os 187 Alliance em Natal e Tibau do Sul/RN. Censo, preço, disponibilidade, vigência e mídia continuam separados.

Farol 137: 20 candidatos receberam localidade e endereço da página 2, que intercala o endereço com a coluna do registro de incorporação. Brascon/The Diamond: o bairro consta no título; a cidade continua pendente. SETAI/Sandro Barros: cidade complementada pelo book identificado por hash. Avulsos Holanda deixam de presumir João Pessoa e de herdar bairro de outra ficha.

Não houve diferenças em unidade, torre, valor, área informada/total/privativa, tipo ou finalidade nos 4.277 candidatos. Produção não foi modificada nesta rodada. [Métricas e pendências por fonte](localidades-fontes-2026-12-10.json).

## Rastreamento da IA

`reconciliar-localidades` recebe um relatório e revisões estruturadas. Cada revisão identifica referência, SHA256, unidade quando necessário, campo, valor, página, trecho literal, assistência e revisor. O manifesto versionado fica em `back-end/apps/robot/fixtures/location-reviews.json`.

O comando distingue `deterministic`, `manual` e `ai-assisted`. **121 ajustes** desta rodada são atribuídos à IA: 101 preenchimentos e 20 correções. Os demais ganhos não contam como IA. A ferramenta não chama um provedor de IA nem treina modelos: registra e reaplica complementos assistidos e revisados.

As alterações aceitas ficam em `raw.resolucoes_localidade` e acompanham o candidato ao estágio de importação. Os diagnósticos informam `resolutions_by_assistance`, `resolutions_by_field` e `ai_assisted_candidates` por referência, permitindo identificar quais lacunas dependeram de assistência e quais regras devem evoluir.

Proteções:

- Hash alterado, referência incompatível, falta de revisão ou trecho inexistente impede aplicação.
- Campos financeiros e disponibilidade não são editáveis por esse mecanismo.
- Valor existente só é corrigido com `expected_before` correspondente.
- Propostas divergentes permanecem pendentes; avulsos exigem unidade inequívoca.
- Fragmentos permitem recompor colunas, mas todas as partes devem existir na mesma página e na ordem indicada.
- Preencher endereço não aprova publicação, mídia, estoque ou condição comercial.

```powershell
.venv/Scripts/python.exe back-end/manage.py reprocessar-fontes --input-report back-end/reports/fontes/progresso-atual.json --output back-end/reports/fontes/captura-localidades-2026-12-10.json --settings=config.test_settings
.venv/Scripts/python.exe back-end/manage.py reconciliar-localidades --input-report back-end/reports/fontes/captura-localidades-2026-12-10.json --output back-end/reports/fontes/localidades-conferidas-2026-12-10.json --revisoes back-end/apps/robot/fixtures/location-reviews.json --settings=config.test_settings
```

Use saídas diferentes e preserve os originais. O segundo comando gera também `*-diagnostico.json`. Repetir uma revisão aplicada não contabiliza novo ganho. Após nova captura, execute a conciliação novamente: documento alterado exige outra revisão, mesmo com o mesmo nome.

A versão `document-locality-2` participa da identidade do estágio, evitando reutilizar silenciosamente a extração antiga. Não sobrescreve candidatos revisados nem imóveis importados. Sincronizar cadastros existentes continua sendo operação separada, com conferência da origem.
