# Evolução por construtora e fonte

Última conferência em 07/12/2026: **DRX 122/122 ofertas nas oito tabelas**, por censo visual dos PDFs e SHA256. Agora são 12/85 tabelas com censo no escopo total. DRX `drx-1.2` completou localização de 28 candidatos: cidade e bairro ainda faltam em 94, disponibilidade em 98 e revisão de promoção em 78. O motor 2.0.3 reduziu a fila de classificação de 2.516 para 2.487 arquivos, preservando valores comerciais. Os detalhes abaixo registram também o diagnóstico anterior a essa conferência; [estado atual completo](automacao-pendencias.md).

Atualizado em 07/12/2026 com as 85 tabelas locais já capturadas. Os nomes abaixo identificam fontes comerciais; pastas de corretores, avulsos e projetos não comprovam a construtora de cada imóvel. Nenhuma nova construtora externa foi integrada nesta rodada.

O leitor `drx-1.1` agora encaminha quartos, suítes e garagem numérica explicitamente informados ao cadastro. Foram preenchidos **66 campos em 29 candidatos**: 28 de quartos, 10 de suítes e 28 de vagas. Studio não recebe quantidade de quartos presumida; VGR não recebe vaga numérica. Situação “Consultar” permanece desconhecida. Preços, áreas e identidades anteriores foram preservados.

| Fonte comercial | Candidatos | Principais pendências e próximo trabalho |
| --- | ---: | --- |
| Alliance | 503 | 187 fora da área atendida; 13 conflitos entre quartos e suítes. Conferir tipologias conflitantes e censo das 18 tabelas. |
| MGA | 299 | Cidade ausente em 277; natureza da área pendente em 129; preço pendente em 50. Complementar por empreendimento e conciliar versões. |
| ARC Space | 230 | Localização, natureza de área e disponibilidade pendentes nos 230. Censo e revisão das plantas; preços ocultos não são valores comerciais atuais. |
| DRX | 122 | Cidade/bairro ausentes nos 122; disponibilidade pendente em 98 e promoção a conferir em 78. O enriquecimento de quartos/suítes/vagas já foi implementado. |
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

As contagens de pendências podem se sobrepor: não devem ser somadas como imóveis únicos. Os 4.277 candidatos incluem ofertas repetidas, versões e indisponíveis. Cobertura por unidade ainda depende de censo independente em 81 tabelas. Os dados comerciais acima são um diagnóstico das evidências salvas, não uma nova consulta ao estoque das construtoras.

Prioridade de continuação: completar fichas pequenas de Brascon e Holanda; confirmar área/disponibilidade de Urban Prime; complementar localização da DRX por projeto; depois resolver escala e legendas dos mapas compartilhados. Alliance tem muitos campos completos, mas o censo, a cobertura geográfica e os conflitos precisam ser respeitados. Campos completos não autorizam publicação sem as demais verificações.

O comando abaixo regenera todas as pendências por fonte, empreendimento e versão. O JSON preserva referência, ID do arquivo, SHA256, parser e os nomes de construtora presentes nos campos, sem deduzir a empresa pelo nome da pasta:

```powershell
.venv/Scripts/python.exe back-end/manage.py diagnosticar-fontes --input-report back-end/reports/fontes/progresso-atual.json --output back-end/reports/fontes/diagnostico-fontes-2026-12-07.json --settings=config.test_settings
```

Evidências locais: `captura-drx-2026-12-07.json` e `diagnostico-fontes-2026-12-07.json` em `back-end/reports/fontes/`. Não houve publicação nesta rodada.

Validação: **197 testes aprovados**. Comparação dos 85 documentos confirmou que identidade, preço e área dos candidatos anteriores foram preservados; somente os 66 campos de quartos/suítes/vagas mudaram.
