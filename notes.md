# Continuação do robô de extração imobiliária

Estado em 04/12/2026. As varreduras locais e o túnel SSH foram interrompidos a pedido do usuário. **Nenhuma unidade desta rodada foi enviada ou publicada em produção.** Os relatórios de diagnóstico e documentos baixados ficam em `back-end/reports/fontes/`, ignorados pelo Git.

## Objetivo pendente

Executar a extração na máquina local para **todas as fontes abaixo**, identificar cada unidade das tabelas comerciais e dos avulsos, preservar preço total, disponibilidade, tipologia, torre, localização e evidência original, e enviar resultados à produção pela API/MCP. Importar somente rascunhos privados após validação. Construtora e origem comercial são metadados internos: o cliente final não pode ver esses nomes nem informações equivalentes em título, descrição ou resposta pública.

## Fontes e cobertura

| Código | Origem / empresas relacionadas | Link | Estado em 04/12 |
| --- | --- | --- | --- |
| BASE-01 | Empreendimentos / Alliance | https://drive.google.com/drive/folders/1YLnoMqt0exRBUw5sGf6CbbSbGXqfPFxw | Parser específico; 19 PDFs, 614 unidades no último processamento. Revisar campos e unidades fora da PB. |
| BASE-02 | MGA Construções | https://drive.google.com/drive/folders/1STtG3FBmaLAeOPVLxQlZyL_OY7T9617n | Parser MGA existente; reprocessamento interrompido após 3/10 PDFs e 204 unidades. |
| 01 | ARC Space; Lavie / Space com atribuição a confirmar | https://drive.google.com/drive/folders/1KoTUVr7b-yabj3FmsxltctBYI-nqyz_j | Uma tabela identificada; layout e atribuição pendentes. |
| 02 | DRX | https://drive.google.com/drive/folders/1oy3n_5YPCaJkbMtQR6-x6t4EYlA6wH8Z | Oito tabelas; primeira amostra Hyde Park tem unidade e preço; criar parser específico. |
| 03 | Urban Prime; responsável não confirmado | https://drive.google.com/drive/folders/1ijReo1H-NoRDUWVj4y5ishlKhP4Fnr6P | Uma tabela; parser pendente. |
| 04 | Grupo Pirâmide; fontes mistas Dion / MGA / Setai | https://drive.google.com/drive/folders/1oyftGZQJ2PljwIyhiipsc2kuFsyW02rg | Dez tabelas; vincular responsável por empreendimento, nunca pela pasta inteira. |
| 05 | MOSS / Icon | https://drive.google.com/drive/folders/1xwjaaLOZVu3fstFeS2XNAYOwNtIRFMjr | Tabela processada pelo parser genérico, 18 candidatos exigindo revisão. |
| 06 | Compartilhado Tropical / Brascon / MGA | https://drive.google.com/drive/folders/1fuO2fVb8Wfs9UiL-8a6dIqLvBKTxTw_6 | 14 tabelas detectadas; varredura interrompida. Raveo é mapa gráfico de unidades e preços, requer associação por coordenadas. Não atribuir tudo à Tropical. |
| 07 | TF Construtora | https://drive.google.com/drive/folders/1fmX0Mizg-nqieM7yJeYKwtZpRSl8Mt11 | Não reprocessada nesta rodada. |
| 08 | Brascon / imóveis avulsos; responsável por item | https://drive.google.com/drive/folders/1vhslZLYdG5AVq_WUcSfp4E0-k5zKyAQz | Parser específico; tabela de novembro com 5 candidatos, incluindo salas 601 e 603 separadas. Completar cidade, bairro e tipo pendentes. |
| 09 | Elevare / MGA / Tropical | https://drive.google.com/drive/folders/1bjgW5vrVyWG4hARHFIuoq3cj1w8191l3 | Não reprocessada nesta rodada. |
| 10 | Bauten | https://drive.google.com/drive/folders/1A7ExtgonjiVRYLX2j5eRNynUMG3aMqAA | Não reprocessada nesta rodada. |
| 11 | Externas finais; só mídia complementar | https://drive.google.com/drive/folders/1uL6-t71nzMdFxHrUgOmWo1nopsTI6NOj | Sem tabela comercial esperada; conferir inventário, sem criar imóveis de imagens. |
| 12 | Tabela de avulsos / Grupo Holanda como origem | https://drive.google.com/drive/folders/1pd3kQuesg9gyaEfzQ4i53-jxc03nydLE | Parser específico; 6 candidatos, garagem mantida pendente por tipo não suportado. Refinar terrenos e descrições. |
| 13 | Holanda Gold Hotel Tambaú | https://drive.google.com/drive/folders/1usakkzKESKEx1k-JWZ_WwjwvWEqwGD1l | Não reprocessada nesta rodada. |
| 14 | Holanda Gold Hotel Bessa | https://drive.google.com/drive/folders/10AfFqutycPQYoxNoVM7o7q0UA5zEefdu | Não reprocessada nesta rodada. |

## Implementado nesta rodada

- CLI `python back-end/manage.py extrair-fontes`: percorre os perfis cadastrados; `--source CODIGO` seleciona fontes; modo padrão é prévia local; `--aplicar` envia extrações pela API; `--importar-rascunhos` importa apenas candidatos sem pendências. Relatório em `back-end/reports/fontes/extracao.json`.
- Download por Drive API com alternativa de link público quando a API permite listar, mas nega o conteúdo com HTTP 403; limite de 15 MB e validação de assinatura PDF/XLSX.
- Extração local de PDF com texto/OCR, XLSX e CSV; parsers próprios para Alliance, avulsos Brascon e tabela de avulsos Holanda; fallback genérico com aviso obrigatório de revisão.
- Endpoint administrativo `POST /api/admin/robot/extracoes/resultado-local/` para receber resultados estruturados, com validação e estágio idempotente; aliases de rotas genéricas em `/api/admin/robot/extracoes/` e `/unidades/`. O fluxo MGA antigo permanece.
- Cliente da API com token de acesso e renovação via refresh token, sem guardar senha no código. Arquivo de token previsto em `back-end/reports/fontes/api-auth.json` e ignorado pelo Git; **ainda não foi criado**.
- Sete testes novos de parser/API e a suíte completa `apps.robot` (106 testes) passaram em 04/12/2026 com `SECURE_SSL_REDIRECT=False` no ambiente de teste. Com o redirecionamento HTTPS local ativo, dois testes antigos recebem 301 antes da autenticação; isso não indica falha do parser. Ainda falta validar o fluxo real ponta a ponta antes de implantar o backend em produção.

## Próximos passos prioritários

1. Terminar a prévia de cada fonte e registrar totais por arquivo. O último comando amplo foi interrompido; os resultados parciais estão em `preview-outras.json` e `preview-mga-v2.json`. Reexecutar após revisar os parsers.
2. Fazer parsers por layout/empreendimento onde o fallback genérico não encontra ou não distingue unidades. Priorizar DRX, tabelas mistas da fonte 04, mapa gráfico Raveo da fonte 06, TF, Bauten e hotéis Holanda. Reusar normalização, extração de documentos, modelos, validação e API existentes. Para avulsos, identificar cada imóvel individualmente e não inventar construtora, cidade, bairro ou preço.
3. Auditar preço **total** versus entrada, parcelas, condomínio e promoções; disponibilidade; duplicações entre fontes; plantas/tipologias; endereço; e avisos de OCR. Não importar automaticamente arquivos com `PARSER_GENERICO_REQUER_REVISAO` ou outros bloqueios.
4. Completar imagens por unidade para fontes fora da MGA. Hoje a importação dessas fontes desliga o agendamento da galeria; as pastas de imagens já são inventariadas, mas ainda falta associação segura à unidade.
5. Revisar título/descrição de cada rascunho e a resposta pública após importação, usando o filtro de privacidade existente, para garantir que nenhum nome de construtora ou origem comercial apareça ao cliente final.
6. Configurar autenticação e transporte da máquina local para produção. A rede local substitui certificados HTTPS por um emissor corporativo não confiável; **não enviar senha ou token por HTTPS com verificação desativada**. Foi criada uma chave SSH exclusiva em `back-end/reports/fontes/robot_tunnel_ed25519` (ignorada pelo Git), cuja pública está em `authorized_keys` do `ec2-user` de produção. A identidade SSH do servidor foi conferida pelo fingerprint `SHA256:XGEjA6dXc8uPCapbvUCCYCdoRKWk3sMNH5iS/DI8U2g`. Um túnel `127.0.0.1:8765 -> produção:8000` foi testado com HTTP 200 e depois encerrado. Falta automatizar o túnel/Host header, fazer login administrativo por ele e guardar apenas JWT/refresh no arquivo ignorado.
7. Após testes completos, implantar o novo endpoint e executar envio controlado de um documento para verificar ponta a ponta: máquina local → túnel/API → unidade em rascunho na produção → resposta pública sem construtora. Só então executar todas as fontes.

## Comandos de retomada

```powershell
python back-end/manage.py test apps.robot.test_other_sources
python back-end/manage.py extrair-fontes --source BASE-01 --output back-end/reports/fontes/preview-alliance.json
python back-end/manage.py extrair-fontes --source BASE-02 --output back-end/reports/fontes/preview-mga.json
python back-end/manage.py extrair-fontes --output back-end/reports/fontes/preview-todas.json
```

O comando de envio (`--aplicar`) depende do endpoint implantado, de token administrativo local e de transporte seguro funcionando. Não executá-lo antes de concluir esses itens.
