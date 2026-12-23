# Contrato da API

FastAPI. Base `/api`. JSON, `snake_case`. Todas as datas em ISO-8601 UTC.
OpenAPI gerado em `/api/docs` — este documento define o contrato; o gerado
reflete a implementação. Divergência entre os dois é bug.

## Nina Bot multi-conta — S1

O dono operacional é `user.tenant_id`; a autoria é `user.id`. Todas as rotas
operacionais consultam apenas a conta do usuário, incluindo usuários, eventos e
auditoria. Recurso de outra conta retorna 404. `role=admin` administra sua conta;
`is_platform_admin` é uma permissão separada, sem acesso às operações dos clientes
nas rotas comuns.

`GET /api/auth/me` e o usuário de `POST /api/auth/login` incluem
`tenant: {id, name, is_internal}` e `is_platform_admin`. Conta suspensa recebe
403 `TENANT_SUSPENDED` em login, refresh e acessos autenticados. Usuários criados
em `/api/users` herdam a conta do autor, com `is_platform_admin=false`; não se
aceita alteração de tenant ou dessa permissão nas rotas comuns.

| Método e rota | Acesso | Contrato |
|---|---|---|
| `GET /api/platform/tenants` | Platform admin | Lista `{id,name,status,is_internal,created_at,users_count,active_bots_count,successful_sends_30d}` |
| `POST /api/platform/tenants` | Platform admin | `{name,admin_email,admin_name,admin_password}` → 201; cria conta externa e primeiro admin em transação; email repetido → 409 |
| `PATCH /api/platform/tenants/{tenant_id}` | Platform admin | `{name?,status?}`; suspender pausa bots ativos e audita; própria conta → 409; reativar não ativa bots |
| `POST /api/phones/{phone_id}/instance` | Admin da conta | Reserva nome `nb-<8 do tenant>-<8 do telefone>` antes de criar; guarda token cifrado e devolve `QRCodeResponse`; recupera token ausente de instância existente; conectado → 409 `ALREADY_CONNECTED`; indisponível → 503 |
| `POST /api/phones/{phone_id}/instance/token/sync` | Admin da conta | Busca e regrava token da instância; devolve `PhoneResponse`; sem instância → 409 `NO_INSTANCE`; instância/token inexistente → 404; audita só fingerprint |
| `GET /api/phones/{phone_id}/status` | Usuário da conta | `PhoneResponse` com estado consultado na Evolution; `connecting` significa aguardando leitura do QR; preenche número ausente por `ownerJid` ao conectar; indisponível → 503 |

Cada telefone tem `role`: `listen` (só espelha), `send` (só envia, padrão)
ou `both` (ADR-049). Telefones que escutam têm `mirror_sources` (nomes de
grupo, até 40, sem duplicar ignorando maiúsculas). `GET /api/phones/mirror-sources`
lista `{name, phone_id, phone_label}` das fontes que a conta enxerga — as
próprias e as das contas internas (rótulo "Plataforma"). O `phone_id` de um bot
precisa ser `send` ou `both` (422); virar `listen` um telefone que envia para
bots → 409. Webhook público
`POST /api/webhooks/evolution?token=` (segredo `EVOLUTION_WEBHOOK_SECRET`)
só aceita telefone que escuta e grupo da lista dele; grava `mirror_captures`
(texto + `has_media`) e enfileira `mirror_inbox` para os bots ativos que
recebem daquele telefone. O worker envia no template do bot, com link afiliado e
foto da mensagem original (Evolution `getBase64` → `sendMedia`, só memória;
fallback CDN do produto) — sem citar o grupo de origem.

`PhoneCreate`/`PhoneUpdate` aceitam `evolution_instance` somente de platform
admin; campo presente, inclusive null, de outro usuário → 403. Instância usada
por outro telefone → 409. Remover telefone apaga os grupos dele (e vínculos
`bot_groups`); ainda bloqueia se algum bot usa o telefone como envio (`phone_id`).
Remover telefone não remove instância na Evolution.
Nome informado por platform admin aceita apenas `^[A-Za-z0-9._-]{1,64}$`.
Trocar a instância remove o token anterior. Número é opcional (null) até conectar.
`PhoneResponse` inclui apenas `has_instance_token` e `instance_token_fingerprint`,
sem token ou ciphertext. O dashboard consulta estado a cada 3 s e renova QR a
cada 30 s ou na expiração, com validade padrão de 60 s. QR de WhatsApp conectado
também retorna 409 `ALREADY_CONNECTED`. Falha de criação desfaz a reserva no banco;
403 de nome já usado recupera a instância da tentativa anterior. Outros erros de
criação 4xx retornam 400; falha de rede/servidor retorna 503. Depois da criação,
nome e token permanecem gravados mesmo se a consulta de QR falhar.

`settings.content.recado_instagram` é bool, padrão false. Migration 0007 liga
nos bots existentes. Eventos com `tenant_id=NULL` só aparecem a platform admins;
auditoria sempre exige o tenant do usuário, inclusive para platform admins.

## Convenções

**Autenticação.** JWT no header `Authorization: Bearer <token>`. Access token
de 30 min, refresh de 7 dias em cookie `HttpOnly`/`Secure`/`SameSite=Strict`.
Toda rota exige auth, exceto `/api/auth/login`, `/api/health`, `/api/p/{token}`
e o redirect `/r/{code}`.

**Erros.** Sempre o mesmo envelope, nunca stacktrace, nunca detalhe de SQL:
```json
{ "error": { "code": "VALIDATION_ERROR", "message": "...", "fields": {"amount": "deve ser >= 0"} } }
```
Códigos: `UNAUTHORIZED` 401 · `FORBIDDEN` 403 · `NOT_FOUND` 404 ·
`VALIDATION_ERROR` 422 · `CONFLICT` 409 · `RATE_LIMITED` 429 · `INTERNAL` 500.

**Listagem.** `?page=1&page_size=50&sort=-created_at`, resposta
`{ "items": [...], "total": 0, "page": 1, "page_size": 50 }`.

**Filtros de métrica.** Aceitos em toda rota `/api/metrics/*` e em listagens
onde façam sentido — é o conjunto que o produto pede:
`from`, `to` (date), `bot_id`, `platform_id`, `account_id`, `group_id`,
`campaign_id`, `niche_id`, `phone_id`. Combináveis; `AND` entre si.

**Rate limiting.** `/api/auth/login`: 5/min por IP. Rotas de escrita: 60/min por
usuário. `/api/p/{token}` e `/r/{code}`: 600/min por IP.

**Erros no OpenAPI.** Todas as rotas declaram 401, 403, 404, 409, 422, 429 e 500
com o schema `ErrorEnvelope`, que é o que a API realmente devolve. O `fields`
carrega o detalhe por campo; nos 409 de entidade em uso, os nomes de quem a usa
vêm na `message`.

**Regra absoluta.** Nenhuma resposta contém cookie, token, secret, senha ou
string de conexão. Não há rota que devolva o valor de uma credencial — nem para
o admin. Credencial é write-only.

---

## Auth

```
POST   /api/auth/login      {email, password} → {access_token, token_type, user}
POST   /api/auth/refresh    (cookie)          → {access_token, token_type}
POST   /api/auth/logout
GET    /api/auth/me                           → User
```

Todo access token e refresh token carrega a versão de sessão do usuário. `POST
/api/auth/logout` incrementa essa versão no servidor e, portanto, encerra
imediatamente a sessão em **todos os aparelhos**, além de apagar o refresh
cookie. Trocar a senha ou desativar o usuário tem o mesmo efeito. Tokens
emitidos antes desse mecanismo são recusados e exigem um novo login. Mesmo sem
token válido, logout responde `204` e limpa o cookie sem revelar se a sessão
existia.

## Usuários

Todas as rotas abaixo exigem papel `admin`. As listagens usam o envelope
paginado das convenções; `password_hash` nunca é serializado.

```
GET    /api/users                             → {items,total,page,page_size}
POST   /api/users                             → User
PATCH  /api/users/{id}                        → User
DELETE /api/users/{id}                        → 204  (desativação lógica)
```

Um admin não pode excluir a si próprio, desativar a própria conta nem rebaixar
o próprio papel. Essas operações respondem `409 CONFLICT`. A exclusão é lógica
(`is_active=false`) para preservar a autoria imutável de `audit_logs`; tokens do
usuário desativado deixam de ser aceitos imediatamente.

## Plataformas e contas

```
GET    /api/platforms                         → [Platform]  (com capabilities)
GET    /api/accounts?platform_id=&status=     → [PlatformAccount]
POST   /api/accounts                          → PlatformAccount
GET    /api/accounts/{id}                     → PlatformAccount
PATCH  /api/accounts/{id}
DELETE /api/accounts/{id}                     → 409 se houver bot vinculado
POST   /api/accounts/{id}/activate | /pause
```

```jsonc
// PlatformAccount — note que credentials traz só metadado
{
  "id": "uuid", "platform": {"id":1,"slug":"mercadolivre","name":"Mercado Livre"},
  "label": "Conta ML 01", "external_id": "1234", "status": "active",
  "config": {"affiliate_tag": "nina01"},
  "credentials": [
    { "kind": "cookie", "status": "expired", "expires_at": "2026-09-20T10:00:00Z",
      "last_rotated_at": "2026-08-01T10:00:00Z", "last_used_at": "2026-09-22T17:10:00Z",
      "last_success_at": "2026-09-19T22:04:00Z",
      "last_error": "HTTP 401 createLink", "needs_renewal": true }
  ],
  "health": {"status": "error", "message": "Cookie expirado — renove para voltar a gerar links"}
}
```

### Credenciais (write-only)

```
PUT    /api/accounts/{id}/credentials/{kind}   {value} → 204
       // grava cifrado, zera erro, marca last_rotated_at, escreve audit_log
DELETE /api/accounts/{id}/credentials/{kind}   → 204
POST   /api/accounts/{id}/credentials/{kind}/test → {ok, checked_at, message}
       // faz uma chamada real e barata na plataforma e atualiza status
GET    /api/accounts/{id}/credentials          → [CredentialStatus]   (metadado apenas)
```

`PUT` é o que substitui "entrar no servidor para trocar o cookie": cola-se o
valor novo no dashboard e o `test` confirma na hora se funcionou. O valor entra;
nunca sai.

## Telefones e grupos

```
GET    /api/phones                            → [Phone]  (com status da evolution-api)
POST   /api/phones · PATCH · DELETE
GET    /api/phones/{id}/qrcode                 → {qrcode_base64, expires_at}
POST   /api/phones/{id}/instance               → {qrcode_base64, expires_at}
POST   /api/phones/{id}/instance/token/sync    → Phone
GET    /api/phones/{id}/status                → Phone
POST   /api/phones/{id}/sync-groups            → 202 {command_id}   (descoberta)

GET    /api/groups?phone_id=&status=&bot_id=   → [Group]
POST   /api/groups                             → Group   (cadastro manual)
POST   /api/groups/from-invite                 {phone_id, invite_link} → Group (201; existente do dono: 200)
PATCH  /api/groups/{id}
```

`Group` inclui `is_announce` e `bot_is_admin` — se `is_announce && !bot_is_admin`,
a resposta traz `"warning": "Grupo somente-admins e o bot não é admin: mensagens
não serão entregues"`. Hoje isso só existe como log na partida do bot.

`from-invite` aceita link `https://chat.whatsapp.com/<código>` ou código de convite.
Consulta `GET /group/inviteInfo/{instance}?inviteCode=...` na Evolution v2 (`id`/`subject`),
sem entrar no grupo: o telefone precisa já ser membro. Convite inválido ou indicação
de não membro: 422; Evolution indisponível: 503. O cadastro é auditado como o manual.

## Bots

```
GET    /api/bots?status=&niche_id=&phone_id=&include_archived=false&is_test=  → [Bot]
POST   /api/bots                              → Bot
GET    /api/bots/{id}                         → Bot
PATCH  /api/bots/{id}
DELETE /api/bots/{id}
POST   /api/bots/{id}/duplicate               → Bot   (copia settings, grupos e contas)
POST   /api/bots/{id}/activate | /pause | /disable
POST   /api/bots/{id}/run-now                 → 202 {command_id}
GET    /api/bots/{id}/runs                    → [AutomationRun]
GET    /api/bots/{id}/health                  → BotHealth
PUT    /api/bots/{id}/groups    {group_ids:[]}
PUT    /api/bots/{id}/accounts  {account_ids:[]}
```

Ativar um bot, tanto por `POST .../activate` quanto por `PATCH` com
`status="active"`, exige telefone vinculado e ao menos um grupo ativo no
vínculo que não esteja arquivado. Sem isso a API responde `409 CONFLICT` com
`"Vincule um telefone e ao menos um grupo antes de ativar o bot"`. Para não
alterar silenciosamente a intenção do operador, a API também recusa com o mesmo
`409` a remoção do telefone ou do último grupo publicável de um bot ativo; o
operador deve pausá-lo antes de remover esses vínculos.

```jsonc
// Bot.settings — schema versionado, valida o que hoje mora em config.json
{
  "schema_version": 1,
  "filters": { "preco_minimo": 20, "preco_maximo": 5000, "desconto_minimo": 15,
               "espelho_filtra_preco": false,
               "lojas": ["Mercado Livre","Shopee"], "categorias_meli": ["MLB1574"],
               "termos_busca": [], "nichos": ["casa"], "palavras_chave": [], "bloquear_produtos": [],
               "bloquear_termos": [], "excecoes_bloqueio": [],
               "max_vendas": 20, "max_idade_oferta_horas": 0 },
  "pacing":  { "max_ofertas_por_ciclo": 1, "intervalo_minutos_entre_ofertas": 5,
               "max_ofertas_por_rajada": 3, "janela_rajada_minutos": 15,
               "pausa_entre_rajadas_minutos": 35,
               "max_ofertas_por_hora": 6, "max_ofertas_por_dia": 80,
               "max_ofertas_globais_por_hora": 8, "max_ofertas_globais_por_dia": 90 },
  "content": { "aceitar_cupons": true, "aceitar_campanhas": false,
               "max_cupons_por_dia": 2, "baseline_ciclos": 5 },
  "schedule":{ "check_interval": 60, "quiet_hours": {"start":"23:00","end":"07:00"} },
  "attribution": { "ml_tag": "nina_casa" }
}
```

**Nicho (ADR-050).** `filters.nichos` guarda ids do catálogo fixo
(`GET /api/niches/catalog` → `[{id, nome, palavras}]`, igual para todas as
contas); id desconhecido → 422. O nicho passa se o nome do produto tiver uma
palavra dos nichos marcados ou de `palavras_chave` (palavras extras). Nada
marcado e nenhuma palavra = lista padrão de casa e beleza. Palavra terminada
em `!` só casa a palavra inteira. `bloquear_produtos` vence o nicho.
`GET /api/v3/mirror-inbox` aceita `bot_id` para ver a esteira de um bot.

**Preço no espelho (ADR-051).** `filters.espelho_filtra_preco` (padrão
`false`) faz `desconto_minimo`, `preco_minimo` e `preco_maximo` valerem também
no espelho; cada um só barra se for maior que 0. Ligado, sai a oferta sem preço
na mensagem; sem preço antigo, o desconto conta 0%. Cupom não passa por essa
checagem. Frete e cashback nunca são lidos como preço.

**Nicho por fonte e nota (ADR-052).** `mirror.nicho_por_fonte` é um objeto
`{"Nome do grupo de origem": "<id do catálogo>"}` (até 40; id desconhecido →
422): a oferta dessa fonte passa no nicho sem palavra no nome, se o nicho
estiver em `filters.nichos`. `filters.nota_minima` (0 a 100, padrão 0 = não
filtra) barra oferta espelhada com nota menor; cupom não é avaliado.

`attribution.ml_tag` é opcional e identifica o bot nos agregados do Mercado
Livre. Aceita de 3 a 40 caracteres (`a-z`, `0-9`, `_` e `-`). A etiqueta precisa
ser criada previamente no painel de afiliados do Mercado Livre; a API do ML não
oferece uma operação para criá-la nem para validar sua existência.

**Guarda de segurança no `pacing`.** A API valida contra tetos definidos em
`core/safety.py` (ex.: `max_ofertas_por_hora ≤ 15`, `intervalo ≥ 2 min`). Acima
disso responde `422` com aviso explícito de risco de ban. Esses freios são o que
protege o número do WhatsApp — o dashboard não pode ser o caminho fácil para
desarmá-los por engano.

### Bots de teste e configuração

`BotResponse` inclui `is_test`, `archived_at` e `test_source_bot_id`. A listagem
omite arquivados; `include_archived=true` os inclui e `is_test` filtra o tipo.

- `POST /api/bots/test` (admin): `{name, slug?, source_bot_id?, phone_id?, group_ids: [], account_ids?, niche_id?}`.
  Cria pausado; herda configuração/template e, se omitidos, nicho/contas da origem.
  `attribution` é sempre padrão. Slug omitido é derivado do nome e único.
- `POST /api/bots/{test_bot_id}/import-config` (admin): `{target_bot_id}`. Retorna o destino.
  Guarda backup, substitui settings/template e arquiva o teste na mesma transação.
  Preserva attribution, identidade, status e vínculos do destino. Só aceita origem de teste,
  destino de produção e bots não arquivados; conflitos retornam 409 `CONFLICT`.
- `POST /api/bots/{id}/archive` (admin): descarta teste sem excluir seu histórico.
- `GET /api/bots/{id}/config-backups?page=1&page_size=50`: resposta paginada, mais recentes primeiro;
  itens com `id, reason, source_bot_id, source_bot_name, created_at, created_by`.
- `POST /api/bots/{id}/config-backups/{backup_id}/restore` (admin): retorna o bot;
  guarda a configuração substituída com motivo `restore`, restaura settings/template
  preservando attribution atual. Auditoria `restore_config`.

Escritas seguem `limit_authenticated_write`. Auditorias: `create_test`, `import_config`,
`archive` e `restore_config`. Arquivados não podem ser ativados (inclusive PATCH),
duplicados, usados como origem/destino nem executar `run-now`. DELETE de teste é recusado:
use archive. Duplicação mantém `is_test`. O worker relê o banco após TTL de 30 segundos.

## Produção de Conteúdo (ADR-048)

Bots de vídeo (`content_bots`) ligados a um bot do Espelho. Chave de API
write-only (AES-GCM). Jobs em `content_video_jobs`; download só com status
`approved`. Worker `content.ciclo` (não o espelho).

| Método | Rota | Notas |
|---|---|---|
| GET | `/content/bots` | Lista da conta |
| POST | `/content/bots` | Admin; cria `paused` |
| GET/PATCH | `/content/bots/{id}` | PATCH settings/status; ativar (não-stub) exige chave |
| PUT | `/content/bots/{id}/credentials` | 204; só fingerprint na auditoria |
| GET | `/content/jobs` | Paginação; filtro `content_bot_id`, `status` |
| POST | `/content/jobs/{id}/approve` | Só `pending` com arquivo |
| POST | `/content/jobs/{id}/reject` | Só `pending` |
| GET | `/content/jobs/{id}/download` | Só `approved` → MP4 |
| GET | `/content/media/{token}` | URL temporária da foto (Agnes); sem JWT |

## Métricas

```
GET /api/metrics/overview      → KPIs do período + variação vs. período anterior
GET /api/metrics/timeseries?metric=&granularity=day|week|month
GET /api/metrics/by-platform | /by-account | /by-bot | /by-group | /by-campaign | /by-niche
GET /api/metrics/funnel        → envios → cliques → pedidos → compradores
GET /api/metrics/anomalies     → quedas de conversão e custos fora da curva
```

```jsonc
// GET /api/metrics/overview?from=2026-09-01&to=2026-09-22
{
  "period": {"from":"2026-09-01","to":"2026-09-22"},
  "kpis": {
    "revenue":      {"value":"12450.00","previous":"9800.00","change_pct":27.0},
    "commission":   {"value":"934.00","previous":"720.00","change_pct":29.7},
    "commission_pending": {"value":"112.00","previous":"80.00","change_pct":40.0},
    "orders":       {"value":312,"previous":250,"change_pct":24.8},
    "buyers":       {"value":287,"previous":230,"change_pct":24.8},
    "spend":        {"value":"400.00","previous":"400.00","change_pct":0.0},
    "traffic_spend":{"value":"300.00","previous":"300.00","change_pct":0.0},
    "profit":       {"value":"534.00","previous":"320.00","change_pct":66.9},
    "roi":          {"value":1.335,"previous":0.80,"change_pct":66.9},
    "roas":         {"value":41.5,"previous":32.7,"change_pct":26.9},
    "cost_per_sale":   {"value":"1.28","previous":"1.60","change_pct":-20.0},
    "cost_per_buyer":  {"value":"1.39","previous":"1.74","change_pct":-20.0},
    "cost_per_join":   {"value":"0.85","previous":null,"change_pct":null},
    "group_joins":  {"value":352,"previous":null,"change_pct":null},
    "clicks":       {"value":null,"previous":null,"change_pct":null},
    "conversion":   {"value":0.041,"previous":0.038,"change_pct":7.9},
    "sends":        {"value":1680,"previous":1540,"change_pct":9.1}
  },
  "warnings": ["Sem dados de venda para AliExpress no período"]
}
```

Valores monetários são **string decimal**, não float — float em JSON perde
centavo. `null` em `previous`/`change_pct` significa "sem base de comparação".
`warnings` é como a API diz "este número está incompleto" sem esconder o número.

Dias e buckets das métricas usam `America/Sao_Paulo`. Timeseries inclui todos os
períodos solicitados, com zero para medidas aditivas sem linhas; razões sem
denominador continuam `null`. Ao incluir o dia atual, a comparação anterior termina
no mesmo trecho decorrido (por exemplo, Hoje às 12h compara com ontem até 12h).
Despesas têm somente data, portanto seus limites continuam sendo dias inteiros.

Nas quebras, medidas sem vínculo com a dimensão são `null` (ex.: despesa por grupo,
envios por plataforma), assim como razões que dependam delas. `id: null` e
`name: "Sem atribuição"` preservam valores sem vínculo. `is_test: true` identifica
linhas de bots de teste e grupos exclusivos deles, com números reais; o Overview
continua excluindo testes salvo seleção explícita de `bot_id`. Ao somar a quebra,
linhas de teste são diagnósticas e ficam fora do total de produção.

## Despesas

```
GET    /api/expenses?from=&to=&category_id=&campaign_id=&bot_id=&platform_id=
POST   /api/expenses · PATCH · DELETE
GET    /api/expense-categories · POST
POST   /api/expenses/import      multipart CSV → {imported, skipped, errors[]}
```

## Campanhas

```
GET/POST/PATCH/DELETE /api/campaigns
GET    /api/campaigns/{id}/metrics   → gasto, entradas em grupo e custo por entrada (ROAS da campanha: /api/metrics/by-campaign)
```

## Tarefas (kanban pessoal)

Quadro pessoal por usuário autenticado (`owner_id` = tenant + `user_id` = autor).
Ninguém vê o quadro de outro usuário, nem admin da mesma conta. O primeiro
`GET /api/task-boards` vazio cria “Meu quadro” com listas A fazer / Em andamento / Feito.

```
GET/POST                /api/task-boards
GET/PATCH/DELETE        /api/task-boards/{board_id}
POST                    /api/task-boards/{board_id}/lists
PATCH/DELETE            /api/task-boards/lists/{list_id}
POST                    /api/task-boards/lists/reorder
POST                    /api/task-boards/{board_id}/cards
GET/PATCH/DELETE        /api/task-boards/cards/{card_id}
POST                    /api/task-boards/cards/{card_id}/move
POST                    /api/task-boards/{board_id}/labels
PATCH/DELETE            /api/task-boards/labels/{label_id}
PUT                     /api/task-boards/cards/{card_id}/labels
POST                    /api/task-boards/cards/{card_id}/comments
DELETE                  /api/task-boards/comments/{comment_id}
POST                    /api/task-boards/cards/{card_id}/checklists
PATCH/DELETE            /api/task-boards/checklists/{checklist_id}
POST                    /api/task-boards/checklists/{checklist_id}/items
PATCH/DELETE            /api/task-boards/checklist-items/{item_id}
```

DELETE de board/lista/cartão arquiva (`archived_at`); comentários e itens de
checklist são hard delete. Escrita auditada.

## Vendas e comissões

```
GET    /api/sales?from=&to=&platform_id=&bot_id=&status=
POST   /api/sales/import         multipart CSV + platform_id → {imported, skipped, errors[]}
       // CSV inválido: 422 com o envelope de erro e `fields.line_N` — nada é importado
POST   /api/sales/sync           {account_id} → 202  (API ou painel autenticado suportado)
GET    /api/sales/imports        → [SalesImportHistory] (lista simples, não paginada)
```

O CSV é mapeado por plataforma em `core/importers/<slug>.py`. Dedup por
`(platform_id, external_id)`: reimportar o mesmo relatório é idempotente e
seguro.

A sincronização automática usa `conversionReport` na Shopee e, no Mercado
Livre, lê o JSON server-side do painel de afiliados um dia por requisição nos
últimos 14 dias, sempre limitado a D-1. O worker executa todas as contas ativas
diariamente às 06:00 em `America/Sao_Paulo`.

`/sales/imports` retorna os 100 registros mais recentes de CSV e sincronizações
concluídas, inclusive aquelas sem vendas novas. `source` é `csv`, `sync_automatic`
ou `sync_manual`; `account_id` e `account_label` são opcionais para CSV. Cada
registro traz `imported`, `skipped`, `created_at` e `file_name` (vazio em sync).
Sucessos são persistidos em `audit_logs` (`sale_import`, `sync_success`); as ações
automáticas têm autor Sistema e metadado de dono para manter o histórico privado.
`sales_sync_stale` usa a data desse sucesso, não a data da última venda nem a
validação do cookie pelo gerador de links. Histórico anterior à correção não é
reconstruído; a próxima sincronização bem-sucedida atualiza o indicador.

## Observabilidade

```
GET    /api/alerts?status=open&severity=       → {items,total,page,page_size} de Alert
POST   /api/alerts/{id}/acknowledge | /resolve
GET    /api/events?level=&bot_id=&type=&from=  → {items,...} de Event   (área técnica)
GET    /api/health                             → {status, db, worker_last_seen, worker_status, worker_offline_since}
GET    /api/system/status                      → visão consolidada por bot/conta/telefone
GET    /api/audit-logs?entity_type=&entity_id=&user_id=&from=&to=
                                               → {items,total,page,page_size}
```

`from`/`to` de eventos e auditoria aceitam data ou datetime. Datas incluem o dia
"Até" inteiro em Brasília (`[from 00:00, to+1 00:00)`); datetimes mantêm os
instantes e o limite superior inclusivo do contrato anterior.

Cada item traz `user_email` e `user_name` do autor (ambos `null` em ação do sistema; usuário desativado continua identificado). `/api/audit-logs` exige papel `admin` e também aceita `page`, `page_size` e
`sort`. O health desta fase deliberadamente não consulta serviços externos; o
estado consolidado deles pertence a `/api/system/status`.

`worker_status`: `unknown` se nunca visto, `offline` após mais de 5 minutos sem sinal,
`online` nos demais casos. `worker_offline_since` é o último sinal + 5 minutos
quando offline; caso contrário, `null`. `status` continua refletindo apenas API/banco.

## Interno (worker ↔ API)

O worker fala direto com o Postgres — não passa pela API para ler config, o que
evita acoplamento e um ponto de falha a mais. Estas rotas existem só para o que
precisa de resposta síncrona:

```
POST   /api/internal/heartbeat   {worker_id, bots_running[]}   # header X-Worker-Token
POST   /api/internal/events      [Event]
```

Autenticadas por `WORKER_TOKEN` (env var, comparação em tempo constante), nunca
por JWT de usuário, e recusadas se vierem de fora da rede interna.

## Redirect de atribuição

```
GET    /r/{code}   → 302 para a URL afiliada, gravando clicks
```
Sem auth (é link público de grupo). Só faz lookup, grava clique e redireciona —
qualquer trabalho extra vira latência entre o clique e a loja.

## Cartão do link da loja

Shopee e Mercado Livre saem com o próprio link de afiliado e a prévia do
WhatsApp. `GET /api/p/{token}` só atende mensagens que já saíram com esse
endereço: o robô vê a foto e a pessoa cai no afiliado. Sem auth. 600/min por IP.

## Plataforma — planos, assinaturas e SaaS (S2)

Todas as rotas abaixo exigem `is_platform_admin` (admin comum recebe 403), prefixo
`/api/platform`. Dinheiro e taxas decimais são strings no JSON. As escritas são
auditadas; assinaturas nunca mudam permissões, acesso ou envio nesta fase.

| Método | Rota | Contrato |
|---|---|---|
| GET | `/plans` | Lista planos, inclusive inativos |
| POST | `/plans` | `code`, `name`, `price` (padrão `"0.00"`), `currency` (`BRL`), `interval` (`month`/`year`), `limits`, `is_active`; 201, código duplicado → 409 |
| PATCH | `/plans/{plan_id}` | `name`, `price`, `limits`, `is_active`; preço não altera assinaturas existentes |
| POST | `/tenants` | Contrato S1 + `plan_code` (beta), `status` (`trialing` padrão, `active` ou `comp`); conta, admin e assinatura atômicos; trial de 14 dias |
| GET | `/tenants` | Campos S1 + `plan`, `subscription`, `mrr`, `usage: {bots, phones, groups}`; assinatura inclui preço/status, intervalo e `trial_ends_at`; plano inclui limites |
| PATCH | `/tenants/{tenant_id}/subscription` | Campos opcionais `plan_code`, `status`, `price`, `interval`, `current_period_end` (datetime com fuso ou null), `cancel_reason`, `note`; retorna assinatura |
| GET | `/tenants/{tenant_id}/subscription/events` | Eventos do mais recente ao mais antigo (instante, id); MRR anterior/posterior, status anterior/posterior, tipo, autor e nota |
| GET | `/metrics?months=12` | `months` (1–120): série mensal; `summary`: MRR, pagantes, novos, churn e ARPA do mês atual |
| POST | `/mirror/purge` | Zera `mirror_inbox` + `mirror_captures` (reteste); retorna contagens |

Limites aceitam somente `max_bots`, `max_phones`, `max_groups` inteiros >= 0.
`limits` substitui o objeto inteiro; omitir chave libera esse limite. Nulos e
valores monetários negativos/não finitos são recusados. Envie preços como strings
decimais com até duas casas. Contas internas retornam plano/assinatura null e MRR
zero na listagem; editar assinatura ou consultar seu histórico retorna 409.
Conta/plano inexistente retorna 404. Plano inativo não admite novo contrato nem
troca para ele; contratos existentes continuam editáveis.

Cancelar exige motivo não vazio. Reativar limpa motivo/data de cancelamento.
Entrar em trial abre 14 dias; sair limpa `trial_ends_at`. Trocar plano adota preço
e periodicidade do destino, salvo valores explícitos. Conta externa anterior à S2
sem assinatura pode receber o primeiro contrato pelo PATCH, sem histórico retroativo.

Série mensal: `mes` (dia 1), `mrr`, `paying_start`, `paying_end`, `new_tenants`,
`new_paying`, `churned`, `churn_rate`, `expansion_mrr`, `contraction_mrr`, `arpa`.
Resumo: `mrr`, `paying`, `new_tenants`, `churned`, `churn_rate`, `arpa`.
Fuso de Brasília, excluindo internas; churn e expansão comparam abertura e
fechamento reconstruídos dos eventos (ADR-030). Cancelar e reativar no mesmo mês
não conta como churn. Taxa e ARPA são null sem denominador, exibidos como “—”.
