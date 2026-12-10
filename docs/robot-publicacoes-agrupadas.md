# Publicações por empreendimento

Contrato revisado em 10/12/2026. O cadastro `Property` preserva cada unidade, seu preço exato, origem e histórico. A apresentação pública reúne membros publicados pela chave normalizada de **origem comercial, empreendimento, cidade e finalidade**. Torre, tipo, quartos e área não particionam mais o anúncio. Avulsos e cadastros sem agrupamento continuam individuais.

## Preço, identidade e tipologias

`valor` e `valor_exibicao` do anúncio agrupado representam o menor total positivo do catálogo elegível, sem arredondamento. O mínimo não substitui preços individuais. Alterar a unidade mais barata não muda a chave nem a identidade do anúncio. A identificação interna usa o membro publicado mais antigo; a retirada desse membro e mudanças de origem exigem reconferência dos links legados.

A última origem vinculada, ordenada pela criação da importação e ID da linha, veta ofertas com situação explicitamente vendida, reservada, indisponível, bloqueada ou alugada. Isso não confirma vigência comercial: ausência de veto não prova disponibilidade atual. O cadastro e seu status não são alterados por uma consulta pública.

`resumo_tipologias` associa cada tipo e quantidade de quartos às suas faixas de área e preço inicial. Área total, privativa e informada permanecem separadas. Quartos desconhecidos não viram um número presumido. Faixas de tipologias diferentes não são combinadas para descrever um imóvel inexistente.

`preco_base: catalogo` identifica a origem do indicador. `quantidade_unidades` é uma contagem de registros publicados; `unidades_disponiveis` somente aparece com conferência aprovada e vigente. Descrição aprovada pertence ao prédio; sem ela, o resumo estrutural conserva as tipologias. A galeria pública usa até dez fotos de uma única galeria coerente e não mistura interiores privados entre unidades.

O serializer público aplica a política de privacidade ao título, descrição e dados de unidade. A rota `/api/imoveis/<slug>/unidades/` exige equipe autorizada; não oferece identificação individual ao visitante.

## Fila e prévia administrativa

| Rota | Finalidade |
| --- | --- |
| `GET /api/admin/imoveis/empreendimentos/` | Fila paginada de grupos, pendências e unidades internas |
| `GET /api/admin/imoveis/<id>/previa-empreendimento/` | Simulação dos membros salvos publicados e rascunhos |
| `GET/PATCH /api/admin/imoveis/<id>/conteudo-empreendimento/` | Descrição e estoque com aprovação explícita |

Todas exigem equipe autorizada. A prévia devolve `publicacao`, com o DTO sanitizado, e `gestao`, com contagem interna e unidade de referência do preço. Não inclui alterações ainda não salvas. Não publica nem aprova imóveis. A fila ordena grupos com menos motivos de pendência primeiro; esse diagnóstico não equivale ao parecer final do planejador comercial.

O alias Sandro Barros/SETAI Sandro Barros gera sugestão de conciliação. Mesmo nome em origens diferentes não autoriza fundir registros, preços ou acervos. Conferir identidade e condição da oferta antes de alterar a chave.

No painel, **Empreendimentos** é a visão inicial; **Unidades internas** mantém a gestão detalhada. A opção **Publicar um anúncio por empreendimento** explica o agrupamento. O editor inclui a prévia privada e o conteúdo compartilhado, sem remover os rascunhos individuais.

## Limites e operação

O veto de indisponibilidade é uma proteção adicional, não uma nova homologação integral das fontes. Preço, versão, natureza de área, finalidade, disponibilidade e mídia continuam sujeitos às políticas de publicação do robô. A descrição e o estoque não são aprovados automaticamente para reduzir a fila.

Não há migração nova nesta revisão. As instalações precisam das migrações existentes, incluindo `properties.0016_publicationcontent`. Aplicar o build Angular e a API juntos. Estado, prioridades e evidências consolidados em [tasks.md](../tasks.md).

Os procedimentos específicos MGA, endereço e parser permanecem abaixo; registros antigos de aplicação local foram retirados para evitar confundi-los com o estado atual de produção.

## Correção da captura de preços MGA

O parser MGA 1.4 recupera cabeçalhos mesclados antes de recorrer às coordenadas
das palavras. Isso evita separar `R$ 2 .122.036,00` em colunas diferentes no
Elevare. Valores positivos abaixo de R$ 1.000 em uma tabela de venda ficam
marcados com `PRECO_SUSPEITO` e exigem revisão explícita antes da importação.
Essa faixa é uma regra de triagem, não uma inferência do preço correto.

O comando abaixo compara os candidatos com os PDFs de mesmo SHA256. Sem
`--aplicar`, apenas gera a prévia. Com a opção, corrige somente preços de
candidatos não importados e não revisados, com identidade inequívoca; preserva
anúncios, alterações manuais e histórico. A execução mostra tempo e marcos.

```powershell
docker compose exec -T api python manage.py corrigir-precos-mga
docker compose exec -T api python manage.py corrigir-precos-mga --aplicar
```

Para cadastros já importados pelo robô:

```powershell
docker compose exec -T api python manage.py agrupar-publicacoes
docker compose exec -T api python manage.py agrupar-publicacoes --aplicar
docker compose exec -T api python manage.py vincular-imagens --aplicar
```

O agrupamento não publica candidatos e não altera os status existentes. A
migrações 0011 a 0013 de properties devem ser aplicadas antes dos comandos.

## Rodapé e preparação do Elevare

O extrator lê endereço, bairro, previsão de entrega e registro de incorporação
no documento inteiro e aplica os dados às unidades de todas as páginas. Não
propaga o rodapé de um imóvel para outros imóveis de tabelas de avulsos.
Conserva página, método e trecho original como evidência. Andares em células
mescladas da grade são recuperados sem inferir o andar pelo número da unidade.

`Dez/31` é salvo como `2031-12`, sem inventar um dia. Uma previsão futura gera
`em_construcao`, separado do tipo `apartamento`. Depois do mês previsto, a
situação é `entrega_a_confirmar`, sem declarar automaticamente que a obra acabou.

No Elevare, o rodapé informa Rua Josita Almeida, 373, Altiplano Cabo Branco,
registro R-4-170.506 e dezembro/2031. A cidade foi confirmada como João Pessoa
por [documento da Câmara Municipal](https://sapl.joaopessoa.pb.leg.br/media/sapl/public/materialegislativa/2023/170792/_req_-_recolhimento_de_residuos_-_rua_josita_almeida-_altiplano.docx.pdf)
e fornecida em contexto explícito, sem atribuir João Pessoa a qualquer bairro.

```powershell
docker compose exec -T api python manage.py preparar-mga --empreendimento Elevare --contexto apps/robot/fixtures/mga/elevare-context.json --aplicar
```

O comando usa os PDFs locais com o SHA256 original, atualiza os candidatos não
revisados e cria somente rascunhos válidos. Preserva preços de anúncios e
revisões manuais. As imagens são vinculadas por padrão nessa preparação;
somente `--sem-imagens` adia essa etapa explicitamente. Rascunhos de empreendimentos
podem ser salvos com localização pendente; a publicação exige confirmação.

## Diversidade das galerias

O plano 2.0 compara sequências e capas de imóveis com construtoras em comum,
incluindo planos reservados enquanto as imagens são baixadas. Ele prioriza uma
sequência diferente, depois capas menos repetidas e menos posições iguais.
O plano é persistido: repetir o comando não sorteia uma galeria nova.

Continuam válidos os limites: até duas fachadas primeiro, quatro imagens de
lazer e três de internos. O acervo permite de seis a dez imagens quando há
material suficiente. As imagens continuam limitadas ao empreendimento, torre
e unidade elegíveis; avulsos usam somente o próprio acervo. Imagens manuais
são preservadas. Quando o acervo não permite outra sequência, o resultado
registra `ACERVO_SEM_VARIACAO_DE_SEQUENCIA`, sem usar material de outro imóvel.

## Endereço, região, CEP e localização

O endereço original permanece em `endereco`. O organizador separa `logradouro`,
`numero`, `bairro`, `cidade` e `uf`. Altiplano, Cabo Branco, Jardim Oceania,
Tambaú, Brisamar e Bessa estão cadastrados como regiões de João Pessoa, conforme
o [mapa municipal de bairros](https://www.joaopessoa.pb.gov.br/servico/maparegioes/).
Quando o campo de bairro contém mais de um nome reconhecido, vale o primeiro
na ordem do texto: `Altiplano Cabo Branco` resulta em `Altiplano`, enquanto
`Cabo Branco / Altiplano` resulta em `Cabo Branco`. Isso também vale nas respostas
de CEP, impedindo que a consulta recoloque o nome composto no formulário.

O CEP é obtido no ViaCEP por rua e cidade, validando o nome da rua, bairro e UF.
Só é preenchido automaticamente quando há um único CEP correspondente. Os
casos ambíguos ou indisponíveis ficam pendentes, sem escolher arbitrariamente.
As coordenadas vêm do geocodificador e permanecem aproximadas. Coordenadas
existentes são preservadas pelo lote; o botão explícito no admin recalcula.
Consultas são reutilizadas pelo cache para unidades no mesmo endereço.

No admin, o botão “Organizar endereço, CEP e localização” preenche os campos
para conferência e salvamento. O endpoint autenticado correspondente é
`POST /api/localizacao/organizar/`. Novos cadastros do robô organizam os campos
e resolvem CEP/coordenadas após a importação, registrando evidências e pendências.

```powershell
docker compose exec -T api python manage.py organizar-enderecos --empreendimento Elevare --area-total --aplicar
```

Por decisão explícita do operador, a coluna genérica de área do Elevare passa
a preencher `area_total`, mantendo também `area_informada` para rastreabilidade.
A regra foi salva no parser por empreendimento e no contexto do Elevare;
não altera a natureza da área de outros empreendimentos por suposição.

No localhost, os 122 imóveis Elevare ficaram com Rua Josita Almeida, número
373, bairro/região Altiplano, João Pessoa/PB, CEP 58046-490 e coordenadas
aproximadas -7.1383523, -34.8267168. Todos têm área total igual à informada;
as 760 fotos e os seis grupos foram preservados, sem alterar status de publicação.
