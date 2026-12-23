# Registro de decisões (ADR)

Toda decisão relevante, com alternativa considerada e motivo. Decisão que mudar
ganha um ADR novo com "supersedes" — nunca se reescreve o histórico.

---

## ADR-001 — Backend em Python/FastAPI no mesmo repositório
**Data:** 2026-09-22 · **Status:** aceita · **Decisor:** usuário

O bot é Python e funciona. Colocar a API em Node exigiria duplicar a lógica de
Shopee (assinatura HMAC), Mercado Livre (createLink com cookie) e filtros — ou
reescrever tudo, arriscando o que está em produção. Com FastAPI, API e worker
compartilham `core/` e a lógica de plataforma existe uma vez só.

**Alternativas:** NestJS + Prisma (stack única com o front, mas duplica lógica);
reescrever o bot em TS (coerência total, risco alto sem ganho operacional).

**Consequência:** duas linguagens no repo. Aceitável — a fronteira é HTTP, e o
frontend segue React/TS como pedido.

---

## ADR-002 — Reaproveitar o Postgres existente
**Data:** 2026-09-22 · **Status:** aceita

A instância da Railway está de pé, é interno-only e já guarda `ofertas`/`envios`.
Instância nova significaria custo adicional e impossibilidade de fazer join entre
métricas e envios — que é exatamente o que o dashboard precisa.

**Consequência:** um banco com três inquilinos (evolution-api em schema próprio,
bot e aplicação em `public`). Migrations passam a ser obrigatórias.

---

## ADR-003 — Config no banco com cache curto, em vez de fila/pub-sub
**Data:** 2026-09-22 · **Status:** aceita

O worker já relê o config a cada ciclo (`load_filtros()`), então leitura dinâmica
custa quase nada: troca-se `open(json)` por query com TTL de 30s. Para ações
imediatas (pausar, rodar agora, sincronizar grupos), a tabela `commands` é a
caixa de entrada drenada a cada loop.

**Alternativas:** Redis pub/sub (mais um serviço, mais um ponto de falha, para
um único worker); WebSocket worker↔API (acoplamento); reiniciar o serviço a cada
mudança (o usuário pediu explicitamente para evitar, e restart refaz o baseline).

**Consequência:** latência de até ~60s entre salvar e aplicar. Aceitável para
configuração de afiliado. Revisitar se surgir múltiplo worker.

---

## ADR-004 — Segredos cifrados no banco; chave-mestra em env var
**Data:** 2026-09-22 · **Status:** aceita

Credenciais de plataforma são operacionais (mudam toda semana — o cookie do ML
expira), então precisam ser editáveis pelo dashboard. Mas continuam segredo: vão
cifradas (AES-GCM) em `platform_credentials`, e `CREDENTIALS_KEY` permanece env
var da Railway. Segredo não virou config pública; virou segredo gerenciável.

A API é **write-only**: não existe rota que devolva valor de credencial, nem para
o admin. Expõe status, validade, último uso, último erro.

**Consequência:** perder `CREDENTIALS_KEY` invalida todas as credenciais — elas
precisam ser recolocadas. `key_version` permite rotação. Sem custódia externa por
ora (KMS seria overengineering aqui); documentado como risco aceito.

---

## ADR-005 — `sales` com comissão embutida, sem tabela `commissions`
**Data:** 2026-09-22 · **Status:** aceita

Em programa de afiliado a comissão é atributo do pedido: um pedido, uma comissão,
mesmo ciclo de vida (pendente → confirmada → estornada). Separar criaria um 1:1
que só adiciona join em toda query de métrica.

**Consequência:** se alguma plataforma pagar comissão desacoplada do pedido
(bônus, campanha de incentivo), entra `commission_entries` separada — sem mexer
em `sales`.

---

## ADR-006 — Polling no frontend, sem WebSocket
**Data:** 2026-09-22 · **Status:** aceita

TanStack Query com refetch de 10–30s. Métrica de afiliado não muda em tempo real
e ninguém fica olhando o painel esperando o número mexer. WebSocket exigiria
estado de conexão, reconexão e autenticação de socket — complexidade sem ganho.

**Consequência:** até 30s de atraso no painel. Revisitar se houver tela de
operação ao vivo.

---

## ADR-007 — `owner_id` desde o início, um usuário só
**Data:** 2026-09-22 · **Status:** aceita

Tabelas nascem com `owner_id` e as queries filtram por ele, com um único admin.
Adicionar usuário depois é inserir linha; adicionar `owner_id` depois seria
migration em todas as tabelas com backfill e revisão de toda query. O custo agora
é uma coluna e um filtro.

---

## ADR-008 — Freios anti-ban preservados, com teto no dashboard
**Data:** 2026-09-22 · **Status:** aceita

A lógica de rajada/hora/dia de `monitor.py` é o que impede o número de ser banido
pelo WhatsApp — custo de errar: perder o chip e os grupos. Ela migra sem
alteração. O dashboard permite ajustar os limites, mas a API valida contra tetos
em `core/safety.py` e recusa valores perigosos com 422.

**Consequência:** o usuário não consegue, pelo dashboard, afrouxar o ritmo além
do seguro. Intencional: o dashboard não pode ser o caminho fácil para queimar o
número. Mudar teto exige deploy — é raro e merece atenção.

---

## ADR-009 — Vendas por API onde houver, CSV onde não
**Data:** 2026-09-22 · **Status:** aceita · **Decisor:** usuário

Shopee expõe relatório de conversão na Open API; Mercado Livre e AliExpress
variam por programa. `core/importers/` abstrai os dois caminhos atrás do mesmo
contrato, com dedup por `(platform_id, external_id)` — reimportar é idempotente,
e migrar de CSV para API depois não duplica histórico.

---

## ADR-010 — Meta Ads: lançamento manual agora, importador projetado
**Data:** 2026-09-22 · **Status:** aceita · **Decisor:** usuário

O usuário roda Meta Ads mas prefere lançar gasto manualmente por ora.
`expenses.source` + `external_id` únicos deixam o importador pronto para plugar
sem duplicar o que foi lançado à mão.

**Consequência:** ROAS depende de lançamento manual em dia. O alerta de "dados
não atualizados" cobre gasto de tráfego sem lançamento há mais de X dias.

---

## ADR-011 — `rogstools` não faz parte deste projeto
**Data:** 2026-09-22 · **Status:** aceita

Serviço Railway no mesmo projeto, mas é app Vite/Supabase de outro contexto
(vars `VITE_SUPABASE_*`, nenhuma referência ao bot). **Não tocar.** Registrado
para que nenhum agente futuro o interprete como parte do sistema.

---

## ADR-012 — Baseline legada não materializa `ofertas`/`envios`
**Data:** 2026-09-22 · **Status:** aceita

A revision `0001` habilita `pgcrypto`/`citext`, mas nunca cria nem altera as
tabelas legadas. Em um banco vazio, as revisions seguintes criam todo o schema
novo e omitem condicionalmente as FKs e colunas que dependeriam de `ofertas` e
`envios`. Em produção, onde as tabelas existem, as relações são criadas.

**Motivo:** criar as legadas na baseline contrariaria a regra de adoção e
duplicaria um DDL que pertence ao worker histórico. A condicional mantém tanto a
segurança de produção quanto o teste de `upgrade head` em banco vazio.

**Detalhes de implementação:** os modelos mantêm `Float` e timestamp sem timezone
nas colunas antigas porque mudar tipos seria destrutivo. O fingerprint de
credencial usa os primeiros 16 bytes do SHA-256 (32 caracteres hexadecimais).
Extensões não são removidas no downgrade por serem objetos globais potencialmente
compartilhados por outros schemas.

**Restauração lógica (2026-10-14):** `scripts/restore_db.py` executa Alembic até
a revisão do manifesto em um banco vazio e materializa por
`Base.metadata.create_all` somente `ofertas`/`envios` que constam no backup.
Não altera a baseline nem cria tabelas administrativas pelo metadata, preservando
as migrations como fonte dos gatilhos, constraints e seeds. O procedimento e
seu teste de restauração em Postgres real estão em `docs/DEPLOYMENT.md`.

---

## ADR-013 — Exclusão de usuário é desativação lógica
**Data:** 2026-09-22 · **Status:** aceita

`DELETE /api/users/{id}` define `is_active=false` em vez de remover a linha. A
FK `audit_logs.user_id` não usa `ON DELETE SET NULL`; uma exclusão física apagaria
a identidade do autor ou falharia depois da primeira ação auditada. Usuário
inativo não autentica e seus access/refresh tokens deixam de ser aceitos.

**Consequência:** o e-mail continua reservado e o usuário permanece disponível
para investigação histórica, embora a API responda `204` como operação de
remoção administrativa.

---

## ADR-014 — Receita: Shopee pela API, Mercado Livre pelo painel
**Data:** 2026-09-23 · **Status:** aceita · **Decisor:** usuário + orquestrador
**Refina:** ADR-009

O ADR-009 previa "API onde houver, CSV onde não". A validação com as contas
reais mudou a segunda metade:

- **Shopee:** `conversionReport` da Affiliate Open API responde com as
  credenciais atuais (HTTP 200, sem erros). Zero conversões em 90 dias,
  confirmado pelo usuário como ausência real de venda, não falha de acesso.
- **Mercado Livre:** não oferece API nem export CSV de comissões. O painel
  `/afiliados/dashboard` é renderizado no servidor e embute todas as abas num
  JSON (`_n.ctx.r` → `appProps.pageProps`). A leitura é desse JSON, não do
  HTML visual, com o cookie de sessão da conta (credencial cifrada, ADR-004).
  Validado: a soma das vendas individuais bate ao centavo com os totais do
  painel (R$ 238,30 de comissão, R$ 3.198,80 de vendas no período testado).

O CSV continua existindo como caminho de reserva e de importação histórica.

**Riscos aceitos:**
- O formato do painel do ML pode mudar sem aviso. Mitigação: reconciliação
  automática entre linhas e totais; divergência vira evento e alerta.
- `purchaseId` falta em parte das vendas do ML. A chave de idempotência é `id`.
- O parâmetro de paginação do ML é desconhecido (10 itens por página). A
  sincronização pede um dia por vez e alerta quando um dia estoura a página,
  em vez de perder venda em silêncio.
- A sessão do ML expira. Tratado como credencial `invalid` + alerta de renovar.

---

## ADR-015 — Atribuição no Mercado Livre por etiqueta de rastreamento
**Data:** 2026-09-23 · **Status:** aceita em 2026-09-24 — **uma etiqueta por bot** (decisão do usuário)

O painel do ML agrega cliques, conversão e ganhos por **etiqueta de
rastreamento** (`earnings.item_list[].tag`). Hoje a conta usa uma só
(`midi5623028`). Com uma etiqueta por bot ou por grupo, o próprio ML entrega a
métrica separada, sem redirect próprio e sem mudar o formato do link enviado.

A venda individual (`sales.item_list`) **não** traz a etiqueta; a atribuição
por etiqueta é agregada (cliques, pedidos e ganhos por etiqueta), não por venda.
Para o produto isso basta: as perguntas são "qual bot/grupo rende mais", não
"quem comprou o quê".

Na Shopee, o equivalente é `utmContent`, que volta por conversão.

**A decidir na fase 7:** granularidade (etiqueta por bot ou por grupo) e o
limite de etiquetas que a conta do ML aceita.

---

## ADR-016 — Deduplicação de alertas por índice único parcial
**Data:** 2026-09-23 · **Status:** aceita · **Corrige:** desenho de `alerts` em DATABASE.md

O desenho original de `alerts` usava `UNIQUE (owner_id, dedup_key, status)`.
Os dois requisitos do ciclo de vida — no máximo um alerta ativo por causa, e
histórico ilimitado de resolvidos — eram violados por ele:

- `open` e `acknowledged` são status diferentes, então a constraint aceitava
  **dois alertas ativos** para a mesma causa;
- ao resolver pela segunda vez um alerta com a mesma chave (o cookie do ML que
  expira toda semana), já existiria um `resolved`, e o UPDATE seria recusado.

A migration `0004` troca a constraint por um índice único **parcial**:
`(owner_id, dedup_key) WHERE status IN ('open','acknowledged')`. A garantia de
"um ativo por causa" fica no banco, protegendo também contra dois jobs de
detecção concorrentes.

**Consequência:** o `downgrade` da 0004 recria a constraint antiga e falha se já
houver dois alertas resolvidos com a mesma chave — ou seja, depois de uso real
a 0004 é de mão única. Aceito: voltar ao desenho antigo reintroduziria o bug.

**Processo:** a spec pedia para relatar antes de criar migration; o agente criou
e relatou depois. A mudança foi revisada e mantida por ser a correção certa de
um erro do orquestrador.

---

## ADR-017 — Granularidade da atribuição: bot no ML, bot+grupo na Shopee; sem redirect
**Data:** 2026-09-24 · **Status:** aceita · **Decisor:** usuário

- **Mercado Livre: uma etiqueta de rastreamento por bot.** Menos etiquetas para
  criar e manter no painel do ML. Consequência aceita: no ML o dashboard mostra
  desempenho por bot, não por grupo dentro do bot.
- **Shopee: identificador automático de bot e grupo no link** (`subIds` do
  `generateShortLink`, que volta como `utmContent` no `conversionReport`). O
  cliente não vê diferença no link.
- **Sem redirect próprio (`/r/{code}`)**: ele trocaria o link que chega aos
  grupos, e o usuário pediu atribuição sem mudança visível. Cliques vêm das
  plataformas (o painel do ML traz cliques por etiqueta), não de um contador
  nosso. A tabela `clicks` fica sem uso por ora.

**Pendência técnica:** a venda individual do ML não traz a etiqueta. O painel
agrega por etiqueta e tem um filtro por etiqueta (`generalAudiences.filterTag`),
mas o parâmetro de URL desse filtro é desconhecido. Descobri-lo exige um spike
com cookie válido da conta — feito pela credencial cifrada do dashboard, não
por cookie colado na conversa.

---

## ADR-018 — Teto diário opcional; teto por hora e intervalo seguem obrigatórios
**Data:** 2026-09-24 · **Status:** aceita · **Decisor:** usuário · **Refina:** ADR-008

Em 2026-09-23 a produção passou a rodar **sem teto diário** (`max_ofertas_por_dia`
e `max_ofertas_globais_por_dia` = `0`, commit `a829256`, de outro desenvolvedor
direto na `master`). A trava do dashboard exigia teto diário entre 1 e 120 e
recusaria essa configuração — inclusive ao converter os canais em bots.

Decisão: `0` nos dois tetos diários significa **desligado** e é aceito. O que
continua obrigatório, com os mesmos tetos de `core/safety.py`, é o ritmo curto:
`max_ofertas_por_hora ≤ 15`, `max_ofertas_globais_por_hora ≤ 20`, intervalo
`≥ 2 min`, rajada `≤ 5`. Com 6/hora, o máximo prático é ~144/dia por grupo.
Valor diário **positivo** continua limitado a 120/150.

**Consequência:** o dashboard deixa de impedir a remoção do teto diário. O
risco de ban passa a ser contido só pelo ritmo por hora e pelo intervalo.

---

## ADR-019 — Integração contínua das mudanças feitas direto na `master`
**Data:** 2026-09-24 · **Status:** aceita · **Decisor:** usuário

Outro desenvolvedor (miura) altera o bot direto na `master`, que é o que roda em
produção, enquanto o dashboard é construído em `feat/dashboard`. Decisão: o
orquestrador integra essas mudanças na branch do dashboard sempre que aparecerem,
**preservando o comportamento de produção** (é a verdade da operação), e avisa o
usuário a cada integração. Antes de qualquer deploy, `git fetch` e verificação de
divergência com `origin/master` são obrigatórios.

## ADR-020 — Sem modo legado: o worker só publica bots do dashboard
**Data:** 2026-09-24 · **Status:** aceita · **Decisor:** usuário · **Substitui:** o
fallback para `config.json`/env descrito em BOT_INTEGRATION (fase 6)

O bot antigo continua rodando em produção até o deploy; a versão nova não precisa
reproduzi-lo. Decisão: **tudo que o worker publica vem do dashboard.**

- Sem bot `active` com telefone e grupo, o worker fica ocioso e avisa no log uma
  vez. Não há mais fallback para `config.json`, `WHATSAPP_GROUP_ID*` nem para as
  credenciais de plataforma da env.
- O envio usa a instância Evolution do **telefone do bot** (`phones.evolution_instance`),
  não `EVOLUTION_INSTANCE`.
- Credenciais só da conta vinculada ao bot. O ciclo só busca e publica ofertas das
  plataformas em que o bot tem conta ativa com credencial não invalidada: sem
  conta, o link sairia sem comissão.
- A API só ativa um bot que o worker consegue rodar: telefone com instância, ao
  menos um grupo e ao menos uma conta com credencial. A mensagem diz o que falta.
- A env do worker fica só com infraestrutura: `DATABASE_URL`, `EVOLUTION_API_URL`,
  `EVOLUTION_API_KEY`, `CHECK_INTERVAL`, `REENVIO_QUEDA_MINIMA`, `LOG_LEVEL`.
- `config.json`/`config.auto.json` servem só ao seed, que os importa como bots
  pausados.

Consequência: pausar todos os bots **para** a publicação (antes, devolvia ao
legado). O deploy configura e ativa os bots no dashboard **antes** de trocar o
worker — o código antigo ignora a tabela `bots` — para não haver janela sem envio.

---

## ADR-021 — Uma oferta por bot é entregue a todos os seus grupos
**Data:** 2026-09-29 · **Status:** aceita · **Decisor:** usuário

Com mais de um grupo, rodar um ciclo completo por grupo fazia o primeiro grupo
consumir sempre a janela do freio anti-ban e deixava os seguintes sem ofertas.
Decisão: o ciclo seleciona a oferta uma vez por bot e a envia aos grupos que
ainda não a receberam; o freio por número conta uma oferta distinta, mesmo que
gere várias mensagens.

**Consequência:** dois grupos dobram o volume de mensagens do número. Para
reduzir esse volume, o controle é o limite por hora do bot; o intervalo segue
entre ofertas, não entre as mensagens da mesma oferta.

---

## ADR-022 — Mudanças da V1 portadas como comportamento geral e opções por bot
**Data:** 2026-09-30 · **Status:** aceita

As melhorias do Miura feitas na V1 foram trazidas para a V2 sem `cozinha.py` ou
IDs fixos de grupo. Validação de cupom, link afiliado, cookie da conta e
bloqueios são comportamentos gerais. Alternância de loja e exceções de filtro do
Mercado Livre são opções em `settings.filters`, editáveis no dashboard e
aplicadas ao bot inteiro, inclusive quando ele publica em mais de um grupo.

---

## ADR-023 — Bot de teste fora do freio anti-ban da conta
**Data:** 2026-10-02 · **Status:** aceita · **Decisor:** usuário

O dashboard passa a ter bots de teste, para validar uma configuração antes de
importá-la para um bot de produção. Os grupos de teste normalmente não têm
pessoas, e o dono decidiu que os envios de teste não devem tirar cota da
produção. Decisão: no freio anti-ban, os controles da conta (intervalo entre
ofertas, rajada, `max_ofertas_globais_por_hora` e `max_ofertas_globais_por_dia`)
ignoram envios de bots de teste quando avaliam um bot de produção, e um bot de
teste é avaliado só contra os próprios envios. Os controles por grupo continuam
contando todos os envios do grupo dentro da mesma conta (escopo explicitado no ADR-028).

**Consequência:** um bot de teste no mesmo número soma mensagens ao volume real
do chip, fora do teto global. O risco fica limitado pelos tetos do próprio bot de
teste (os mesmos de `core/safety.py`) e pelos tetos por grupo, que continuam
valendo quando um teste aponta para um grupo de produção. A importação copia
`settings` e `message_template`, nunca `settings.attribution`, e guarda a
configuração anterior do destino em `bot_config_backups` para desfazer.

---

## ADR-024 — Mais vendidos como origem opcional de produtos
**Data:** 2026-10-02 · **Status:** aceita · **Decisor:** usuário

O bot procurava novidades e descartava produto com mais de 20 vendas
(`max_vendas`). O dono quer recomendar produtos que comprovadamente vendem.
Decisão: cada bot escolhe `filters.origem_produtos` (`novidades`, padrão e
comportamento anterior; `mais_vendidos`; `ambos`). Mais vendido só entra com
desconto conhecido e acima do mínimo do bot, e na Shopee com `min_vendas`; o
`max_vendas` não se aplica a ele. Fora de `novidades`, os produtos de cada loja
são enviados por pontuação (demanda 45%, desconto 35%, nota 10%, comissão 10%).

Fontes, medidas em 2026-10-02: a API oficial do Mercado Livre (`/highlights`,
`/trends`) responde 403 PolicyAgent mesmo com token de aplicativo, então o ML usa
a página pública `/mais-vendidos` (top 20 por categoria), guardada por 30 minutos
para não multiplicar acessos com o cookie da conta. A Shopee usa a API de
afiliados com `sortType: 2`; o `sortType: 1` usado até aqui é relevância, não
"mais recentes".

**Consequência:** a mudança só vale para quem trocar a opção, de preferência
primeiro num bot de teste (ADR-023). A deduplicação por grupo impede repetir o
mesmo mais vendido, salvo queda de preço.

---

## ADR-025 — Classificador de público selecionável por bot, com falha aberta
**Data:** 2026-10-13 · **Status:** aceita · **Decisor:** usuário

O dono vai comparar Jev e Claude Haiku antes de escolher o classificador. Cada bot
seleciona `filters.classificador_publico` (`jev`, padrão; `haiku`), quando tem
`publico_alvo` preenchido. Haiku usa o SDK oficial da Anthropic, com modelo e
parâmetros fixos conforme a especificação da etapa 2; ambas as chaves são opcionais
e ficam somente no worker ou no `.env` local para a comparação.

Cache e avisos de chave ausente são separados por provedor. A rejeição persistida
inclui o classificador, permitindo reavaliar após uma troca. Sem a chave selecionada
ou em falha/recusa, a classificação não bloqueia o envio e não troca de provedor;
os filtros locais, deduplicação e freio anti-ban continuam valendo.

O script de comparação não envia mensagens nem acessa o banco. Avalia a capacidade
de barrar produtos fora do público pela precisão e revocação de `nao` no limiar
informado, excluindo respostas `None` das métricas de qualidade e contando-as à parte.
Nenhuma escolha de provedor em produção foi feita nesta etapa.

---

## ADR-026 — Sincronização financeira e conciliação por conta e data
**Data:** 2026-10-13 · **Status:** aceita

Uma sincronização sem vendas novas é bem-sucedida, mas a última venda importada
não muda. A saúde de sincronização e o histórico passam a usar um registro de
sucesso em `audit_logs` (`sale_import`, `sync_success`), independente das vendas
e de `platform_credentials.last_success_at` (também atualizado ao gerar links).
Persistimos origem automática/manual, dono, conta e contagens, sem credenciais.
Usar a auditoria existente evita uma migration e preserva o histórico além da
retenção dos eventos técnicos. Falhas continuam nos eventos existentes e não
avançam a data de sucesso. Não fabricamos histórico de sincronizações passadas.

A conciliação do ML compara **comissão** das linhas com comissão do painel. O
bruto do painel e o bruto das linhas podem ter bases distintas de itens e
quantidades; com comissão igual, diferença de bruto não é falha financeira.
Os dois brutos permanecem no diagnóstico quando a comissão diverge.
O evento é emitido uma vez por conta/data e a chave do alerta inclui essa data,
com o índice parcial da ADR-016 garantindo um único alerta ativo. Uma causa
resolvida dessa mesma data não reabre a cada reimportação.

**Atualização 2026-10-13 — escolha do classificador.** Com os 99 produtos que o
Nina enviou, marcados em `scripts/dados/produtos_nina_enviados.csv` (29 fora do
público, 70 dentro; marcação feita pelo Claude a pedido do dono), o Jev no corte
0,6 acertou 91/99: barrou 27 dos 29 fora do público e 6 do público, quase todos
chuveiros e torneira, casos de fronteira. O Haiku 5.5 acertou no máximo 86/99
(corte 0,4) e barra eletrodomésticos e móveis em qualquer corte. Decisão: Jev,
corte 0,6. `TYPESAFE_API_KEY` está no `nina-worker`; o filtro está ligado no bot
de teste e o Nina segue sem ele até a importação.

---

## ADR-027 — Conta acima do usuário no Nina Bot
**Data:** 2026-10-14 · **Status:** aceita · **Decisor:** usuário (fase S1)

A operação pertence a `tenants`, e cada usuário pertence a uma conta. `owner_id`
mantém o nome e passa a referenciar `tenants.id`; `created_by`, `requested_by` e
`audit_logs.user_id` continuam referenciando o usuário autor. Papéis admin,
operator e viewer valem dentro da conta. `is_platform_admin` é uma permissão
separada, usada apenas para administrar a plataforma e configurar instâncias.

A migration 0007 cria uma conta interna por usuário existente com o mesmo UUID
(`tenants.id = users.id`), sem reescrever donos operacionais. Só o usuário de
`ADMIN_EMAIL` (sem distinguir maiúsculas) vira platform admin; sem correspondência,
é escolhido o admin ativo mais antigo (`created_at`, UUID como desempate). A
migração promove no máximo um usuário; o seed garante o de `ADMIN_EMAIL`.
Usuários novos de uma conta nunca herdam essa permissão. Um admin comum não pode
trocar e-mail, senha, papel ou atividade de um platform admin, nem removê-lo.
Contas de clientes são externas. Auditoria e eventos carregam a conta, com
eventos de sistema sem dono visíveis apenas a platform admins. Login, refresh
e acesso autenticado recusam contas suspensas; a suspensão pausa bots ativos,
e a reativação mantém os bots pausados até decisão do cliente. Comandos pendentes,
sincronização de vendas e detectores de alerta também respeitam a suspensão.
Ações da plataforma ficam na auditoria da conta afetada, com o usuário autor.

O produto se chama Nina Bot; repositório, serviços Railway e emissor JWT não
mudam. A plataforma gera instâncias Evolution para clientes; nomes livres
continuam permitidos a platform admins para preservar os telefones da Nina.

---

## ADR-028 — Freio anti-ban e deduplicação escopados por tenant
**Data:** 2026-10-14 · **Status:** aceita · **Decisor:** usuário (fase S1)

Intervalo, rajada e tetos da conta contam apenas envios dos seus bots de produção,
mais envios sem bot vinculados a grupos da conta. Quando o histórico não tem
`group_id`, o WhatsApp ID do grupo é usado como fallback, preservando os envios
legados. Um `group_id` conhecido distingue contas mesmo com JID igual.
Bots de teste seguem com escopo próprio nos controles globais. A contagem continua
uma oferta por slot, mesmo com múltiplos grupos. Tetos por grupo, cupons,
deduplicação, histórico de SKU/nome/preço e ordem de envio também exigem a conta,
e são compartilhados entre os bots de produção e teste **dessa conta**. Se dois
clientes publicarem no mesmo grupo físico, cada um tem seu próprio teto.
Consultas sem `tenant_id` falham; o freio sem runtime bloqueia com
"sem bot em execução". A contagem no painel da plataforma usa o mesmo helper.
Nenhum limite de `core/safety.py` foi alterado.

Para a operação da Nina, com os bots sob a mesma conta e os grupos legados
cadastrados, o resultado é o mesmo de antes. Testes comparam os cenários do freio
anterior e verificam que o teto, a deduplicação e o último envio de uma conta não
afetam outra, inclusive com o mesmo JID.
Antes do deploy, o dono deve conferir essa condição nos dados de produção.

O recado do Instagram respeita o mesmo escopo de intervalo e vira opt-in por bot.
Todos os bots existentes recebem `content.recado_instagram=true` na migração;
novos bots recebem false. Os novos recados registram bot e grupo, mantendo
mensagem, horário de silêncio e intervalo de quatro horas.

---

## ADR-029 — Token por instância Evolution com fallback de envio
**Data:** 2026-10-14 · **Status:** aceita · **Decisor:** dono (fase S1b)

Cada telefone tem uma instância própria. O dashboard cria a instância sem
informar token; o servidor gera o segredo. A API guarda esse token cifrado com
AES-GCM e `CREDENTIALS_KEY`, junto de fingerprint e data da gravação. Só status
e fingerprint são expostos; token, ciphertext e corpos contendo segredo nunca
entram em resposta pública, log, evento ou auditoria.

Gerenciamento (criar, consultar, QR, estado e grupos) usa `EVOLUTION_API_KEY`.
Envio usa o token da instância. Sem token, usa a chave geral para preservar a
Nina durante a transição; 401 do token permite uma única tentativa com a chave
geral e emite `evolution_instance_token_rejected` com nível warning e tenant.
O guard rejeita 401 antes do envio; nenhum outro erro permite repetir a mensagem.

O telefone é bloqueado para conexão e o nome é reservado e flushed no banco
antes da chamada externa. Falha de criação reverte a reserva; conflito de nome
no provedor recupera token de uma tentativa anterior. Nome e token são commitados
antes da consulta adicional de QR, preservando o vínculo se o QR falhar. Nomes
livres de platform admin aceitam só letras ASCII, números, ponto, hífen e
underscore, até 64 caracteres. Alterar nome limpa o token da instância anterior.

Número pode ser null até conectar; ao conectar, a API preenche pelo `ownerJid`
se ainda ausente. O dashboard acompanha o estado a cada 3 s, renova QR a cada
30 s ou na expiração e fecha o painel quando conectado. O contrato aceita hash
string de v2 e objeto apikey antigo. A migration 0008 depende de 0007; nenhum
limite anti-ban ou algoritmo de deduplicação é alterado.

---

## ADR-030 — Cobrança manual por livro-razão de eventos
**Data:** 2026-10-14 · **Status:** aceita · **Decisor:** dono (fase S2)

A plataforma registra planos e assinaturas manualmente, sem gateway, restrição
de uso, pausa automática ou mudança no worker. Cada conta externa pode ter uma
assinatura; contas internas não têm assinatura e ficam fora de todas as métricas
de SaaS. O catálogo começa com o plano mensal gratuito `beta`.

Toda criação ou alteração passa por `core.billing_store.change_subscription`.
O lock da conta serializa alterações, inclusive a criação inicial. Assinatura,
evento de MRR e auditoria são confirmados na mesma transação. O livro-razão
`subscription_events` só admite inserção (trigger recusa UPDATE e DELETE);
eventos no mesmo instante são ordenados por id. Não existe histórico financeiro
retroativo fabricado para contas anteriores à S2: a primeira edição cria o contrato
e seu evento naquele instante. A migration não cria assinaturas para contas existentes.

O preço contratado é independente do catálogo. Trocar o preço do plano não muda
assinaturas; trocar de plano adota preço e periodicidade do destino, salvo valores
explícitos. Plano inativo não aceita novos contratos nem migrações para ele; contratos
existentes continuam editáveis. BRL é a moeda suportada nesta fase, evitando somar
moedas distintas no MRR. Limites são informativos; ausência da chave significa ilimitado.

`core/billing.py` permanece a definição oficial: MRR mensal/anual só para `active`
e `past_due`; pagantes são reconstruídos pelo último evento no instante analisado.
Churn compara pagantes da abertura e do fechamento do mês em Brasília, incluindo
rebaixamentos para gratuito; cancelar e reativar no mesmo mês não é churn.
Expansão e contração só contam quem permaneceu pagante; denominadores zero
retornam null. O frontend apenas apresenta as métricas e usa números para desenhar
o gráfico, preservando strings decimais em valores, formulários e tooltips.

Na S3, webhooks do gateway chamarão a mesma função transacional. Cadastro público,
pagamentos e bloqueios por inadimplência ou limites ficam para essa fase.

---

## ADR-031 — Comissão mínima opt-in e cupom Shopee na vaga existente
**Data:** 2026-10-19 · **Status:** aceita · **Decisor:** usuário

Vendas com comissão de centavos não valem o envio, e o cupom da Shopee quase
nunca saía porque a captura quebrava. Decisão: `filters.comissao_minima_reais`
(padrão 0, desligado) descarta a oferta cuja comissão estimada, preço vezes
taxa, fique abaixo do piso. A taxa da Shopee passa a vir em toda busca. Sem
taxa, a oferta segue — o Mercado Livre não informa comissão na página, e
cortá-lo zeraria a loja. Dentro de cada loja, a maior estimativa vai na frente;
sem taxa, a ordem anterior fica no fim. O score de mais vendidos só desempata.

O cupom afiliado (Shopee `voucherOfferV2` com `offerLink`) só disputa a vaga
do ciclo com `content.cupom_venda_indireta` ligado. Conta 1 no freio. Com o teto
`max_cupons_por_dia` cheio, o cupom é pulado e o produto segue. Sem a flag, o
cupom não rouba a vaga do produto a cada ciclo (isso mascarava a prioridade MELI).

---

## ADR-032 — Prioridade de loja opt-in, com reserva no mesmo ciclo
**Data:** 2026-10-19 · **Status:** aceita · **Decisor:** usuário
**Atualizado:** 2026-11-10

A comissão do Mercado Livre costuma compensar mais que a da Shopee, mas o ciclo
revezava quem começava a fila. Decisão: `filters.prioridade_loja` (`alternar`,
padrão; `mercado_livre`; `shopee`). O padrão preserva o revezamento. Com uma
loja escolhida, ela vai na frente e a outra fica de **reserva no mesmo ciclo**.
A exclusão total (2026-10-25) silenciava o bot quando o `createLink` do Mercado
Livre falhava; a reserva volta a ocupar a vaga nesse caso. `uma_loja_por_ciclo`
continua exclusivo e alternado.

Com a preferida empilhada, varrer todas as ofertas dela após falha de afiliado
atrasava o blip (createLink com timeout alto, tentado por grupo). Desde 2026-11-10:
a primeira falha de afiliado na preferida **libera a reserva no mesmo ciclo**;
401/403 bloqueia o restante da plataforma neste ciclo; a oferta sem link grava
`visto` com motivo `afiliado` e não retenta createLink nos ciclos seguintes.
O link MELI é cacheado por URL dentro do ciclo.

---

## ADR-033 — Cupom de venda indireta afiliado, na vaga que já existe
**Data:** 2026-10-25 · **Status:** aceita · **Decisor:** usuário
**Atualizado:** 2026-11-11

O cupom é resgatável/aplicável e só sai com link afiliado. Shopee: voucher com
`offerLink`. Mercado Livre: scrape httpx de `/cupons` (cookie da conta) extrai
`campaign_id`, monta
`lista.mercadolivre.com.br/_Container_{id}?coupon_campaign_id={id}` e passa no
createLink → `meli.la`. A página genérica `/cupons` **não** é enviada (não
passa em `link_rastreado`). Sem Playwright e sem clicar em Aplicar. Cache 30 min;
captcha/HTML vazio falha soft sem invalidar cookie. createLink error 111
(URL fora do programa) pula o cupom e **não** invalida o cookie.

**Cadência no dashboard:** `content.aceitar_cupons` liga/desliga o envio;
`content.intervalo_cupom_minutos` (padrão 90, mín. 15) define o intervalo entre
cupons (pode repetir o mesmo); cupom **novo** sai na hora. `cupons_meli` é
reforço manual. **Cupom e produto são trilhas separadas** no mesmo ciclo: um
cupom devido + até `max_ofertas_por_ciclo` produtos. Intervalo/rajada de produto
ignoram envios de cupom; tetos hora/dia continuam contando os dois (anti-ban).
Sem link afiliado, o item é pulado. Mensagem urgência (Shopee `🚨` / MELI `🔥`).
Imagem ML: `assets/cupom_meli.png`.

---

## ADR-034 — Kanban pessoal por usuário na aba Controle
**Data:** 2026-11-02 · **Status:** aceita · **Decisor:** dono

A aba Controle ganha `/tarefas`: quadro estilo Trello para organizar trabalho
operacional. Decisão: o painel é **pessoal**. Cada board pertence a
`owner_id` (tenant) + `user_id` (autor). Usuários da mesma conta não compartilham
quadros nesta fase — nem o admin lê o quadro alheio. Qualquer papel autenticado
usa o próprio kanban.

O primeiro acesso sem boards cria “Meu quadro” com listas A fazer / Em andamento /
Feito. Há vários boards por usuário, cartões com prazo/prioridade/etiquetas,
checklists e comentários. Board/lista/cartão arquivam; anexos, realtime,
compartilhamento e automações ficam de fora.

---

## ADR-035 — Fila manual de produtos ML enquanto a descoberta HTML/API falha
**Data:** 2026-11-23 · **Status:** aceita · **Decisor:** dono

Medido em 2026-11-23: a página pública `/mais-vendidos` (e `/ofertas`, lista)
responde HTTP 200 para `/gz/account-verification` com o cliente httpx do worker,
com e sem cookie, inclusive no PC de casa. O navegador logado ainda mostra o
ranking. A API oficial `GET /highlights/MLB/category/{id}` com token de usuário
que inclui `urn:ml:mktp:metrics:/read-only` e refresh continua 403
`PA_UNAUTHORIZED_RESULT_FROM_POLICIES` (conta de afiliado / app não certificado).
createLink com o cookie da conta continua válido.

Decisão: não Playwright, não proxy residencial, não PC ligado 24h. O bot ganha
`content.produtos_meli` (até 50 linhas `URL | título | preço | …`, TTL 48 h).
Um bookmarklet no Opera copia o ranking da página que o dono já vê. O worker
mescla essa fila no `MercadoLivreScraper.buscar` e usa o createLink existente.
Após o primeiro bloqueio HTML, pausa de ~45 min evita martelar o cookie a cada
ciclo. Cupons manuais (`cupons_meli`) continuam só para cupom.

Consequência: o envio de ML depende de colar a fila (1×/dia ou quando esvaziar),
preferindo o bot de teste antes da produção. Se existir conta de vendedor com KYC
depois, reteste de `/highlights` fica como trabalho separado.

---

## ADR-036 — Espelho WhatsApp (Nina 1 plataforma, validação por bot)
**Data:** 2026-11-24 · **Status:** aceita · **Decisor:** dono

Descoberta automática do ML segue bloqueada (ADR-035). Nina 1 (Business) é a
capturadora **única da plataforma** (`is_platform_listen`): escuta a allowlist
global de grupos/canais e alimenta qualquer conta do dashboard. O chip de
envio continua sendo o telefone de cada bot (Nina 2 / cliente).

Decisão: allowlist de origem é da plataforma (não cada cliente escolhe Nina 1).
Webhook Evolution `MESSAGES_UPSERT` → captura neutra `mirror_captures` → fan-out
para todo bot `active` em **qualquer** tenant → `mirror_inbox` por bot.
No drain, por bot: classificar loja → exigir conta afiliado daquele bot →
`passa_filtros_espelho` (nicho/bloqueios; sem preço/desconto) →
`garantir_afiliado` no runtime do bot → freio → mensagem no **template do bot**
(com foto reenviada quando houver; **sem** prefixo `Espelho · origem`) →
envio. Da origem só entram título, De/Por, cupom (se a linha acompanhar o
link de compra) e URL de marketplace; convite WhatsApp, PIX e disclaimer
são descartados. Link nunca é compartilhado entre tenants. Mensagens
`fromMe` e JIDs dos destinos do bot são ignoradas (anti-eco). Canal Shopee
(`@newsletter`) pode ser frágil. Foto: prioriza CDN/`og:image` do produto;
fallback webhook base64/getBase64. `sendMedia` recebe **base64 cru**.

Afiliado ML: `meli.la` de terceiros **não** é reenviado. O fluxo resolve
`meli.la` → landing `/social/{tag}?ref=…` → primeira PDP `/p/MLB…` no HTML →
`createLink` com cookie/tag da **conta do bot**. Sem `sub_id` da conversão,
o espelho pula a oferta (não publica comissão alheia).

Consequência: `PUBLIC_API_BASE_URL` + `EVOLUTION_WEBHOOK_SECRET` na API e no
worker. O telefone com rótulo **Nina 1** é a escuta chumbada (`is_platform_listen`
sincronizado pelo rótulo). Todo bot **ativo** entra no fan-out automaticamente
(sem toggle de espelho); filtro opcional só por `source_group_names` + nicho/
contas do bot.

---

## ADR-045 — Fila do espelho: o mais novo primeiro
**Data:** 2026-11-27 · **Status:** aceita · **Decisor:** dono

Com o freio em 5/hora e mais oferta que isso passando o nicho, a fila cresce.
O lote lia as 160 pendentes mais antigas e só então procurava cupom: cupom
recém-postado nem era visto e saía com até 60 min, já esgotado (relato do dono
em 2026-11-27). Agora: cupons dos últimos 20 min são buscados à parte, o mais
novo primeiro; produto também sai do mais novo para o mais antigo. Pending com
cupom passa a `skipped:cupom_velho` com mais de 20 min e o resto vira
`skipped:produto_velho` com mais de 2 h. O freio não muda.

**Alternativas:** manter FIFO e só aumentar a janela — o cupom ainda esperava a
vez atrás de produto velho; reservar vagas da hora para cupom — tira vaga de
produto sem resolver a idade.

---

## ADR-044 — Cupom da origem: mensagem completa e envio urgente
**Data:** 2026-11-26 · **Status:** aceita (ordem da fila e prazo do cupom revistos no ADR-045) · **Decisor:** dono

Preço postado na origem já inclui cupom; omitir o código mente o valor (ex.:
18:15 na Loe → 21:32 no bot, código morto). Extração cobre `NO PIX com cupom`,
`Por apenas:`, `🎟️ Use o cupom: CODE`. Dreno do espelho a cada 5s; lote com
cupom em FIFO; freio fura intervalo, rajada e **teto/hora do grupo** quando há
código digitável; tetos globais hora/dia da conta permanecem. Pending com cupom
com mais de 60 min vira `skipped:cupom_velho`.

**Alternativas:** só priorizar na fila sem furar teto/hora do grupo — ainda
atrasava horas; OCR da imagem — fora de escopo.

---

## ADR-043 — Allowlist de origem do espelho no dashboard (máx. 3)
**Data:** 2026-11-26 · **Status:** aceita · **Decisor:** dono

Muitos grupos de origem inchavam a fila (oferta de 11h30 saindo às 18h47) e
cupom esgotava. A allowlist da plataforma passa a ser editável em
Plataforma → Espelho, teto de **3** nomes ativos, persistida em
`platform_settings`. Precedência: banco → `MIRROR_SOURCE_GROUPS` → padrão
em código. Ao salvar, pending cuja origem saiu da lista é `skipped`.

**Alternativas:** só subset por bot (`source_group_names`) — não reduz a
captura global nem a fila das outras contas; editar só env na Railway —
sem picker e sem limpar pending.

**Consequência:** sync dos grupos da Nina 1 continua necessário para nomes
baterem; catálogo do picker = padrão + grupos ativos do telefone de escuta.

---

## ADR-037 — Só espelho: scraper/API de produtos desligado
**Data:** 2026-11-24 · **Status:** aceita (complementada em 2026-11-27) · **Decisor:** dono

A operação deixa de descobrir ofertas por HTML/API **de marketplace** (Shopee,
ML, Amazon, Magalu, fila `produtos_meli`, cupons scrapeados dessas lojas). A
fonte principal continua o espelho WhatsApp (ADR-036).

Decisão: `ENABLE_SCRAPER_DISCOVERY` padrão **off**. `monitor.ciclo` e o job
`bots-db` / "Rodar agora" viram no-op sem a flag. Código dos scrapers permanece
no repo para religar com a env se o dono pedir. Recado do Instagram, sync de
vendas, alertas e heartbeat seguem.

**Complemento V3 (2026-11-27):** fontes **Promobit/RSS** (`feed_sources`) são
permitidas: coletor enfileira no `mirror_inbox` e o bot dispara no mesmo tubo
do espelho (freio/nicho). Não religa scraper de loja nem Baileys.

Consequência: em produção não setar `ENABLE_SCRAPER_DISCOVERY` (ou deixar
ausente). Testes ligam a flag no `conftest`.

---

## ADR-042 — Dedup por produto no espelho; cartão Gio atrás de flag
**Data:** 2026-11-25 · **Status:** aceita · **Decisor:** dono

Vários grupos de origem postam o mesmo kit com preços e `meli.la` diferentes.
O espelho tratava cada mensagem como oferta nova (`mirror:{inbox_id}`).

Decisão: manter a allowlist larga. A identidade é `product_key` (MLB, shop.item
Shopee, ASIN, Magalu). Em 24 h (`pacing.dedup_horas_produto`), o mesmo SKU no
mesmo grupo não sai de novo, salvo queda ≥ `REENVIO_QUEDA_MINIMA`. No lote, a
cópia mais barata vence. Freio anti-ban não muda.

Cartão só com a foto (formato Gio): `content.cartao_so_foto` default false;
ligar no bot de teste antes da produção. Evolution fail-closed (400 se a
miniatura falhar); o worker cai no `sendMedia`. Carimbo de marca na miniatura
(estilo Loe) fica para uma fase seguinte.

Validado no grupo de teste em 2026-11-25. Sem título o WhatsApp descarta a
prévia; a Evolution põe U+200B como título e sobra só a foto e o domínio. A
miniatura é gerada pela Evolution com sharp (o Baileys deixava em branco). O
worker manda sempre JPEG em base64 e descarta o GIF de "imagem não encontrada"
que a CDN do ML devolve com status 200. Erro 400 ou 500 no cartão anexa a foto.

## ADR-041 — Título de vitrine não é nome de produto
**Data:** 2026-11-24 · **Status:** aceita · **Decisor:** dono

O `og:title` do link curto da Shopee vinha como "Direto do estoque da Shopee |
Shopee 2026". O espelho tratava isso como o nome da página e trocava o item
do anúncio por essa frase.

Decisão: título que só nomeia a loja ou essa vitrine não entra na oferta. O
nome do anúncio permanece. Se a página tiver o nome do item e o anúncio só
tiver a vitrine, usa-se o nome da página. Se os dois forem vitrine, a oferta
não sai.

## ADR-040 — A fila do espelho não atravessa a noite
**Data:** 2026-11-24 · **Status:** aceita · **Decisor:** dono

Oferta adiada pelo freio ficava `pending` e saía no dia seguinte, quando o
preço e o anúncio já tinham passado. O dono pediu para esvaziar essa fila
todo dia às 23:59, depois que o envio entra no silêncio.

Decisão: às 23:59 de Brasília o worker marca como `skipped` / `passou_o_dia`
tudo que ainda está pendente e chegou antes desse horário. O registro fica.
O que a Nina 1 capturar depois das 23:59 permanece na fila e sai quando o
silêncio acaba. Se o worker reiniciar até uma hora depois, a limpeza ainda
corre. O ciclo do espelho também recusa pendência anterior ao último 23:59,
para um job perdido não publicar oferta velha.

## ADR-039 — Enfeite do título pela OpenAI
**Data:** 2026-11-24 · **Status:** aceita · **Decisor:** dono

O título da oferta é o nome do item na página. Com `OPENAI_API_KEY` só no
worker, esse nome ganha dois pontos, uma frase curta e um ou dois emojis. A
chamada manda apenas o título, no modelo `gpt-5.6-luna` (o `gpt-4.1-nano`
foi desligado e a API respondia 404). A linha só entra se
conservar marca e modelo e se for diferente do título do grupo de origem. Sem
chave, em falha ou em linha que troca o nome, a oferta sai com o título da
página. Se esse título for igual ao do grupo, a oferta não sai. A API e o
dashboard não recebem a chave.

## ADR-038 — Prévia nativa do link na Shopee e no Mercado Livre
**Data:** 2026-11-24 · **Status:** aceita · **Decisor:** dono

A foto anexada abre em tela cheia. O dono pediu a imagem do link: o toque abre
a loja. Uma página nossa no lugar do `meli.la` chegou no grupo sem foto.

A mensagem leva o link de afiliado e a foto do produto anexada. A primeira
mídia do carrossel que não é vídeo. Sem essa foto, a oferta não é enviada.
Cupom continua com o card impresso, que é a imagem dele.

`GET /api/p/{token}` permanece só para os links que já saíram com o endereço
da prévia. Mensagem nova não usa esse endereço.

## ADR-048 — Produção de Conteúdo (vídeos curtos com IA)
**Data:** 2026-12-15 · **Status:** aceita · **Decisor:** dono

O Espelho envia ofertas no WhatsApp; falta uma esteira de **vídeo curto** do
mesmo produto para redes. ContentBot é entidade nova (`content_bots`), ligada
a um bot do Espelho (`source_bot_id`) cuja `mirror_inbox` alimenta a seleção
(até 3/dia, ontem→hoje, sem repetir item nem tipo em 3 dias).

Provedores free: Agnes `agnes-video-2.5-flash` (promo Angel User) e Zhipu
`cogvideox-flash`, mais stub local. Camada `VideoProvider`; **nunca** fallback
automático para modelo pago. Se a promo Agnes passar a cobrar, o job fica
`error` (`promo_ou_cobranca`). Fidelidade ao anúncio: só image-to-video com
foto do produto; sem foto, não gera. Chave cifrada write-only. MP4 baixado para
`data/content_videos`. Worker `content.ciclo` separado do `mirror.ciclo`.

## ADR-047 — Origem do espelho escolhida por bot
**Data:** 2026-12-14 · **Status:** substituída em parte pela ADR-049 (escuta e teto de 3) · **Decisor:** dono

O teto de 3 grupos (ADR-043) é a escuta padrão de todo bot sem lista própria.
Um nicho novo (tech) precisa de canais que não cabem nesses 3, sem despejar
essa origem na fila do Achadinhos. A interseção `source_group_names` ∩
allowlist da plataforma (ADR-036) não deixava o bot ouvir um canal de fora.

Decisão: `mirror.source_group_names` vazio continua na allowlist da plataforma.
Preenchido, a lista é só daquele bot — o nome entra no fan-out mesmo fora dos
3, e os outros bots não recebem. Ao salvar o bot, pending dele que saiu da
lista vira `skipped:origem_fora_allowlist`. Salvar os 3 da plataforma não
esvazia a fila de um bot que tem lista própria. A Nina 1 segue sendo a única
escuta: ela precisa estar no canal e o nome tem que bater com o grupo
sincronizado. Nicho, afiliado e freio não mudam.

**Alternativas:** subir o teto global de 3 — o bot sem lista (produção e
clientes) passaria a enfileirar tech; um telefone de escuta por bot — outro
chip e outro webhook.

## ADR-046 — Cache de afiliado é por bot, nunca global
**Data:** 2026-12-08 · **Status:** aceita · **Decisor:** dono

No worker único, o cache de `meli.la` (chave só plataforma+URL) fazia o bot
que convertia primeiro entregar o link dele aos outros bots — inclusive de
outras contas. O grupo do Rodrigo chegou a publicar o afiliado do João.

Decisão: a chave do cache e o bloqueio por 401 incluem o `bot_id`. O
`AffiliateLink` carrega `bot_id`; espelho e monitor recusam link de outro
bot. Cada dreno do espelho limpa aviso/cache/bloqueio. Credencial de
plataforma só resolve conta com o mesmo `owner_id` do runtime. Perder um
envio por falha de createLink é aceitável; misturar comissão entre contas
não é.



## ADR-049 — Papel do telefone: espelha, envia ou os dois
**Data:** 2026-12-18 · **Status:** aceita · **Decisor:** dono

O número que **enviava** ofertas foi banido. A escuta era um telefone só,
chumbado pelo rótulo "Nina 1", com allowlist global de até 3 grupos editada na
aba Plataforma; quem enviava e quem ouvia não ficava claro no dashboard.

Decisão:
- `phones.role` ∈ `listen` (só espelha), `send` (só envia, padrão) e `both`.
  O papel é escolhido no cadastro do telefone; o rótulo não tem mais efeito.
- Cada telefone de escuta tem sua lista `phones.mirror_sources` (nomes de
  grupo, até 40). Vários números podem ouvir grupos diferentes e alimentar o
  mesmo número de envio. Mensagem de grupo fora da lista do telefone não é
  capturada (nem baixa mídia).
- Escuta de conta interna alimenta os bots de todas as contas; escuta de
  cliente alimenta só os bots da própria conta.
- `mirror.source_group_names` do bot restringe dentro das fontes visíveis;
  vazio = todas. Acaba o teto de 3 — a validade da fila (2 h produto, 20 min
  cupom) limita oferta velha.
- O número do bot precisa ser `send` ou `both`: 422 no `phone_id` e ativação
  bloqueada. Virar `listen` um número que envia para bots → 409.
- Saem `GET/PUT /api/platform/mirror/source-groups` e `MIRROR_SOURCE_GROUPS`
  (só a migration 0023 ainda lê, para preservar a lista em produção).
- **Freio anti-ban inalterado**: os tetos seguem por conta; vários números de
  envio da mesma conta dividem o mesmo limite.

A migration 0023 transforma a Nina 1 em `listen` com a allowlist efetiva mais
as listas próprias dos bots, e grava a allowlist explícita nos bots que não
tinham lista — o envio do dia do deploy fica igual. `is_platform_listen` segue
sincronizado com o papel durante a transição.

**Alternativas:** manter a Nina 1 e só subir o teto — não separa leitura de
envio, que é o que protege o número; teto anti-ban por telefone — dobraria o
volume da conta com dois números de envio (recusado pelo dono).

## ADR-050 — Nicho por catálogo pronto, como no Pega Oferta
**Data:** 2026-12-23 · **Status:** aceita · **Decisor:** dono

O nicho era uma lista de palavras digitada por bot; vazia, caía numa lista
padrão escondida de casa e beleza (com geladeira). O dono tirava "geladeira"
das palavras e ela continuava passando, sem entender de onde vinha. O Pega
Oferta resolve isso com nichos prontos marcados por botão.

Decisão:
- Catálogo fixo em `core/nichos.py` (16 nichos, baseado no do Pega Oferta, com
  "Decoração & Natal" vindo da lista padrão do Nina). Igual para todas as
  contas; muda por código, com teste.
- `filters.nichos` guarda os ids marcados; id desconhecido → 422. O nicho
  passa se o nome do produto tiver uma palavra dos nichos marcados **ou** de
  `palavras_chave`, que vira "Palavras extras" na tela.
- Palavra terminada em `!` só casa a palavra inteira e aceita 2 letras
  (`tv!`, `pet!` não pega "peteca"). Vale no catálogo e no que o dono digitar.
- Nada marcado e nenhuma palavra extra mantém a lista padrão — nenhum bot em
  produção muda de comportamento com o deploy. A tela avisa quando é o caso.
- `bloquear_produtos` continua vencendo o nicho; o motivo do descarte passa a
  dizer a palavra que bloqueou.
- Freio anti-ban inalterado.

**Alternativas:** guardar o catálogo no banco por conta — editável, mas cada
conta divergiria e a tabela `niches` atual não tem palavras; trocar a lista
padrão por "tudo passa" quando nada está marcado (como o "Todos" do Pega) —
mudaria o envio de bots existentes sem o dono pedir.

## ADR-051 — Preço e desconto opcionais no espelho; frete e cashback não são preço
**Data:** 2026-12-23 · **Status:** aceita · **Decisor:** dono

Desconto mínimo e faixa de preço só valiam na busca automática; no espelho,
qualquer oferta do nicho passava. O Pega Oferta aplica os dois nas mensagens
espelhadas. Além disso, a leitura de preço da mensagem pegava o frete ou o
cashback como preço: dos 61 casos de teste do Pega, 29 davam errado no Nina.

Decisão:
- A leitura de preço do espelho tira frete ("frete grátis", "+ frete R$ 12")
  e cashback/valor mínimo ("acima de R$ 99", "cashback de R$ 10") antes de
  procurar o preço. Só frete na mensagem: o frete vira o preço (como no Pega).
- `filters.espelho_filtra_preco`, desligado por padrão. Ligado, valem
  `desconto_minimo`, `preco_minimo` e `preco_maximo` (cada um só se > 0);
  sai a oferta sem preço na mensagem; sem preço antigo o desconto é 0%.
- Cupom não passa pela checagem de preço. O nicho é checado antes; o motivo
  do descarte diz o valor ("desconto 9% (mínimo 20%)").
- Os três campos saem do "Avançado" e vão para "O que passa", com aviso de
  que, desligado, valem só para a busca.
- Freio anti-ban inalterado.

**Alternativas:** ligar por padrão — os bots em produção estão com desconto
mínimo 15% e começariam a perder ofertas sem preço antigo sem o dono pedir;
campos separados para o espelho — duplicaria configuração que o dono já
entende como "o que passa".

## ADR-052 — Nicho por grupo de origem, nota mínima e frase-resumo
**Data:** 2026-12-23 · **Status:** aceita · **Decisor:** dono

Terceira fase da comparação com o Pega Oferta. No Pega, a fonte tem um nicho
("PROMO CASINHA" é Casa) e a oferta dela entra no nicho mesmo sem palavra no
título; há uma nota de 0 a 100 com "nota mínima"; e cada grupo mostra uma
frase com o que ele recebe.

Decisão:
- `mirror.nicho_por_fonte` (grupo de origem → id do catálogo), **por bot**:
  as fontes de conta interna alimentam todas as contas, então o nicho não
  pode ficar no telefone de escuta. O nome casa como na lista de fontes (sem
  acento/emoji, nome parecido vale; nome igual vence). A fonte só libera o
  nicho se ele estiver marcado no bot; bloqueios, lojas, preço e nota
  continuam valendo. Id desconhecido → 422.
- `filters.nota_minima` (0 a 100, padrão 0 = não filtra), mesma conta do
  Pega: desconto até 50 (60% vale tudo), preço antigo confirmado, cupom, foto
  (a mensagem de origem trouxe imagem), loja (ML/Amazon/Magalu 10, Shopee 5)
  e título de 15 a 140 letras, 10 cada. Cupom não é avaliado, como na
  checagem de preço (ADR-051).
- Frase-resumo no topo da ficha do bot (nichos, preço se ligado no espelho,
  nota, ritmo), atualizada enquanto se edita.
- O `mirror_sent` diz quando a oferta passou pelo grupo de origem e passa a
  usar o motivo e o produto do próprio item (antes, com mais de um item no
  lote, mostrava os do último item avaliado).
- Freio anti-ban inalterado.

**Alternativas:** nota só nas redes sociais, como no Pega — o Nina não tem
redes sociais; o dono pediu a nota por bot. Nicho no telefone de escuta —
um cliente mudaria o nicho das fontes da conta interna para todos.
