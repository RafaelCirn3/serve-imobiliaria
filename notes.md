# Andamento do motor imobiliário

Atualizado em 04/12/2026. Etapa 1 executada nas 16 fontes; etapa 2 em desenvolvimento
e etapa 3 com diagnóstico de duplicações. Nenhum envio, importação ou publicação
em produção foi executado nesta retomada.

## Documentação atual

- [Operação, arquitetura, contratos e limites](docs/robot-extracao.md).
- [Nomes das referências, particularidades e requisitos de cada fonte](docs/robot-referencias.md).
- [Mapeamento de metadados](back-end/apps/robot/README.md).
- [Galerias](docs/robot-galerias.md), [sincronização MGA](docs/robot-mga-sincronizacao.md)
  e [publicações agrupadas](docs/robot-publicacoes-agrupadas.md).

Os relatórios antigos do MVP/V2 foram substituídos pelo manual atual. Documentos
de outras funcionalidades, fixtures, migrações, lançadores em uso e evidências
originais foram preservados.

## Artefatos locais

`back-end/reports/fontes/preview-todas.json` conserva a prévia de entrada com
2.324 candidatos. `revisao-referencias.json` contém o replay dos parsers atuais,
catálogo `references`, documentos/evidências e grupos `possible_duplicates`.
Esses arquivos são privados e ignorados pelo Git. Totais são candidatos, incluindo
vendidos, ofertas distintas e possíveis repetições; não são anúncios homologados.

O replay atual encontrou **2.861 candidatos em 85 referências documentais**;
**2.491 têm avisos ou preço pendente**. Foram sinalizados **170 grupos entre fontes**,
dos quais **120 têm preços diferentes**. A queda de 167 para 161 na Bauten remove
rodapés indevidamente interpretados como unidades e recupera a leitura de preços
inteiros/unidades em outros documentos. Raveo inclui 230 âncoras sem preço homologado;
os totais incluem vendidos e não medem estoque disponível.

| Fonte | Tabelas tentadas | Candidatos | Com avisos/sem preço | Situação |
| --- | ---: | ---: | ---: | --- |
| BASE-01 / Alliance | 19 | 614 | 272 | Parser específico; auditoria pendente. |
| BASE-02 / MGA | 10 | 299 | 277 | Fluxo existente preservado. |
| 01 / ARC Space | 1 | 0 | 0 | Bloqueada por tamanho, sem evidência extraída. |
| 02 / DRX | 8 | 122 | 122 | Específico; promoção/disponibilidade exigem conferência. |
| 03 / Urban Prime | 1 | 13 | 13 | Linhas nativas; campos de contexto pendentes. |
| 04 / Pirâmide | 10 | 208 | 208 | Todas retornaram candidatos; Mirai permanece fallback. |
| 05 / MOSS/Icon | 1 | 18 | 18 | Fallback com revisão. |
| 06 / Compartilhado | 14 | 645 | 645 | Raveo, Eloy financiado, Elevare e avulsos; sete mapas sem unidades. |
| 07 / TF | 10 | 73 | 73 | Todas retornaram candidatos; inclui vendidos/preços inválidos. |
| 08 / Brascon avulsos | 1 | 5 | 4 | Completar campos com evidência. |
| 09 / Elevare | 1 | 170 | 170 | Parser MGA em perfil separado; conferir versões entre fontes. |
| 10 / Bauten | 7 | 161 | 161 | Unidades reais separadas de rodapés; homologar áreas/vagas. |
| 11 / Externas finais | 0 | 0 | 0 | Somente mídia complementar; sem imóvel criado. |
| 12 / Avulsos Holanda | 1 | 6 | 1 | Garagem segue pendente. |
| 13 / Hotel Tambaú | 1 | 177 | 177 | Específico; inclui vendidos e tabela vencida. |
| 14 / Hotel Bessa | 1 | 350 | 350 | Específico; situações vazias exigem conferência. |

## Entregue nesta revisão

- Referências estáveis por fonte, nome canônico e variante; aliases exatos conservam
  nomes originais. Casas/apartamentos, hotéis, venda/locação e financiamento por
  torre permanecem separados.
- Parsers para TF, Urban Prime, Bauten, hotéis, tabelas específicas Pirâmide,
  financiamento Eloy e catálogo de avulsos compartilhado. DRX permanece específico.
- Raveo: identificação por coordenadas; preço total bloqueado até confirmar escala.
- Complementos documentais de endereço, entrega e validade, com evidências e
  conflitos preservados. Preços malformados e rodapés falsamente lidos como unidades
  deixaram de virar valores/unidades válidos.
- Replay local sem rede nem gravação de imóveis; entrada/evidências preservadas.
  Comparação entre fontes sinaliza duplicações/preços divergentes, sem fusão.
- Limpeza: removidos os dois relatórios Markdown superados e nove arquivos de
  diagnóstico DRX duplicados. Os oito JSONs de evidência duplicados foram comparados
  por SHA256 com as cópias preservadas na baseline antes da remoção.

## Próximas etapas e impedimentos

1. Concluir layouts ainda pendentes: fonte 01 (PDF 24,7 MB acima do limite de 15 MB),
   mapas Get e mapa geral Eloy na fonte 06, MOSS e Mirai ainda com fallback.
2. Homologar os novos leitores e seus campos; confirmar escala Raveo, disponibilidade,
   vigência, natureza da área, preços inválidos TF e identidade/localização dos avulsos.
3. Revisar duplicações entre MGA/compartilhado/Elevare; preços diferentes não autorizam
   atualizar anúncios. Não importar automaticamente candidatos com bloqueios.
4. Associar imagens/plantas por projeto, unidade, torre/final/tipologia e lote/quadra.
   Fora da MGA, o fluxo local não agenda galeria automaticamente.
5. Auditar privacidade nos títulos, descrições e respostas públicas antes de divulgar.
6. Configurar transporte/autenticação e realizar ensaio de um documento em rascunho;
   só depois ampliar envio. Endpoint novo ainda precisa de implantação compatível.

## Transporte para produção

Handoff anterior registrou túnel `127.0.0.1:8765 → produção:8000`, depois encerrado,
e fingerprint SSH `SHA256:XGEjA6dXc8uPCapbvUCCYCdoRKWk3sMNH5iS/DI8U2g`.
A chave exclusiva e `api-auth.json` não estavam presentes neste checkout na retomada.
Não reutilizar esse relato como confirmação de conexão ativa ou autorização técnica
do servidor atual. A rede local apresentou emissor HTTPS corporativo não confiável;
não enviar credenciais com verificação TLS desativada. Guardar somente JWT/refresh
em arquivo ignorado; nunca senha em código ou relatório.

## Retomar e validar

Na raiz, com ambiente Python configurado:

```powershell
.venv/Scripts/python.exe back-end/manage.py reprocessar-fontes --input-report back-end/reports/fontes/preview-todas.json --output back-end/reports/fontes/revisao-referencias.json --settings=config.test_settings
.venv/Scripts/python.exe back-end/manage.py test apps.robot --settings=config.test_settings
.venv/Scripts/python.exe back-end/manage.py makemigrations --check --dry-run --settings=config.test_settings
git diff --check
```

O replay não refaz consulta/OCR; mudança no leitor de documentos exige nova extração
dos bytes originais. Não executar `--aplicar` antes das validações/transporte acima.

Validação desta revisão: **123 testes do robô aprovados**, compilação Python sem
erros, nenhuma migração pendente e nenhum link local quebrado nos guias atualizados.
`git diff --check` não encontrou erros de whitespace. O ensaio real de envio/API em
produção continua pendente; o replay foi integralmente local.
