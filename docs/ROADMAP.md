# Roadmap de implementação

## Nicho por grupo de origem, nota mínima e frase-resumo — 2026-12-23

Terceira e última fase da comparação com o Pega Oferta (ADR-052). Na ficha do
bot, cada grupo de origem pode ser ligado a um nicho marcado
(`mirror.nicho_por_fonte`): a oferta dele passa no nicho sem palavra no nome.
`filters.nota_minima` (padrão 0, desligada) barra oferta com nota abaixo do
mínimo, com a conta do Pega. Frase-resumo no topo da ficha. O `mirror_sent`
deixou de misturar motivo e produto entre itens do mesmo lote. Suíte backend:
642 passam, os mesmos 51 testes antigos quebrados do `master`, nenhum novo.

## Preço no espelho, como no Pega Oferta — 2026-12-23

Segunda fase da comparação (ADR-051). A leitura de preço da mensagem tira
frete e cashback antes de achar o preço: 61 casos portados do Pega passam
(29 falhavam antes). Nova chave `filters.espelho_filtra_preco`, desligada por
padrão, faz desconto mínimo e faixa de preço valerem no espelho; ligada, sai
também a oferta sem preço na mensagem. Cupom não é checado. Os campos foram do
"Avançado" para "O que passa". Suíte backend: 632 passam, os mesmos 51 testes
antigos quebrados do `master`, nenhum novo.
## Nichos prontos, como no Pega Oferta — 2026-12-23

Primeira fase da comparação com o Pega Oferta (ADR-050). Catálogo fixo de 16
nichos (`core/nichos.py`, `GET /api/niches/catalog`), marcados por botão na
ficha do bot (`filters.nichos`). "Palavras-chave" virou "Palavras extras",
somadas aos nichos. Palavra com `!` no fim só casa a palavra inteira. Bot sem
nicho e sem palavra continua na lista padrão de casa — nenhum bot muda sozinho;
a tela avisa. O motivo do bloqueio diz a palavra; o `mirror_sent` diz o nicho.
Botão "Esteira" na ficha leva a `/esteira?bot=<id>`, com o motivo de cada
oferta pulada em português. Suíte backend rodada em Docker (Python 3.12 +
Postgres 16): os testes novos passam; o `master` já tinha 52 testes quebrados
(cobertura de rotas e tabelas do V3, `core` importando `worker`, webhook do
espelho, entre outros), iguais antes e depois desta mudança.
**Próximas fases:** leitura de preço com frete/cashback e desconto mínimo e
faixa de preço valendo no espelho; nicho por grupo de origem; nota mínima.

## Ficha do bot repaginada — 2026-12-22

Engrenagem na lista de bots. Grupos de destino, contas de afiliado e grupos de
origem do espelho viram uma lista selecionável só (busca, contador, marcar
todos). Palavras viram chips (Enter, vírgula ou sair do campo adiciona;
Backspace apaga). Lojas viram botões das lojas das contas do bot (todas
ligadas = lista vazia = todas). Saíram da tela termos de busca, categorias ML,
links de cupom ML e fila de produtos ML — os dados continuam salvos e o
worker não mudou. Histórico de execuções foi para Logs (`/logs?bot=<id>`),
com botão na ficha. Menos texto explicativo.

## Nicho do espelho olha o nome do produto — 2026-12-22

Tirar "geladeira" das palavras-chave não barrava geladeira: o nicho comparava a
mensagem inteira, então "cozinha" numa faixa ou descrição liberava o item, e
lista vazia cai no padrão de casa, que inclui geladeira. Agora o nicho compara
só o nome do produto (`texto_nicho_espelho`; mensagem inteira se só houver
faixa ou se for cupom). Bloqueios continuam vendo a mensagem inteira. O evento
`mirror_sent` diz qual palavra liberou a oferta. Ficha do bot explica que
barrar um produto é em "Bloquear produtos". **Pendente:** rodar a suíte Python.

## Telefones com papel: espelha, envia ou os dois — 2026-12-18

Depois do banimento do número de envio. Cada telefone tem papel escolhido no
dashboard e, se escuta, sua lista de grupos de origem (vários números de
escuta → um de envio). O bot escolhe o número que envia (só `send`/`both`) e
marca as fontes entre as dos telefones de escuta. Sai a Nina 1 chumbada, o teto
de 3 e a aba Plataforma → Espelho. Ficha do bot enxuta: Envio, Espelho, O que
passa, Ritmo, Extras; o que é só da descoberta automática foi para "Avançado".
Freio anti-ban igual, por conta. Migration 0023 preserva a escuta de hoje.
ADR-049. **Pendente:** rodar a suíte Python (ambiente local sem Postgres/Python
funcional nesta máquina) e backup do `nina-db` antes do deploy.

## Filtros do espelho (termos) — 2026-12-16

Labels na ficha do bot: nicho do espelho vs termos de busca (scraper).
Dedupe sem acento no save; termos &lt; 3 letras ignorados; 3 letras com borda
direita. Texto do nicho sem corte em 200 chars. Skip loga “nenhum termo casou”.

## Espelho: canal por bot — 2026-12-14

Lista vazia na ficha do bot continua nos até 3 grupos da Plataforma → Espelho.
Lista preenchida escuta só esses canais, mesmo fora dos 3, e não entra na fila
dos outros bots. Salvar a ficha tira o pending que deixou de combinar. A Nina 1
precisa estar no canal. ADR-047.

## Espelho: Resgate aqui + Compre aqui (estilo Gio) — 2026-12-08

Na Shopee a Gio manda cupom só com link (`Resgate aqui`), sem código. O
parser tratava "RESGATE" como `{cupom}`. Agora: código digitável quando
houver (ML); senão `{url}` vira o bloco rotulado
`Resgate o cupom aqui` + `Compre aqui` (sem `🛍️` colado no resgate).
Prioriza compra sobre resgate; hub sozinho ainda pode ser
`produto_com_link_landing`.

## Isolamento: link de afiliado não vaza entre contas — 2026-12-08

Cache de `meli.la` (e Magalu/Amazon) era só por URL no processo do worker: o
bot que convertia primeiro envenenava os outros. Chave e bloqueio 401 agora
incluem o bot; o espelho limpa o estado a cada dreno e recusa link cujo
`bot_id` não é o runtime atual. Credencial de afiliado só resolve conta do
mesmo `owner_id`.

## Espelho: R$ com espaço invisível e markdown da Gio — 2026-12-05

"De: ~R​$ 220,44~" / "*Por: R​$ 149,90*" (U+200B entre R e $) saía sem preço.
O normalizador remove o invisível; o parse aceita `~`/`*` em volta do R$.

## Espelho: preço isolado e fonte decorada — 2026-12-05

`✅ R$ 2.199,00` sozinho era lido como faixa de desconto e a oferta saía sem
preço. Essa linha agora é o preço, salvo quando o resto já tem De/Por (aí
`R$ 1.000` sem a palavra desconto continua sendo a chamada). Fonte decorada
(`𝐑$ 𝟐.𝟏𝟗𝟗`) é desdobrada antes do parse.

## Espelho: parcela não vira preço à vista — 2026-12-04

"De R$ 800 por 12x de R$ 50" saía como "De R$ 800 por R$ 50". O 12x fica na
mensagem (`12x de R$ 50`). Sem à vista ao lado, o preço guardado para dedup é
o total (12 × 50). "Por R$ 499 em até 12x…" continua com o 499 e cita a parcela.
"12x 50ml" não é parcela.

## Espelho: não envia produto com link de cupom — branch `fix/espelho-produto-link-cupom` — 2026-11-30

Quando o anúncio fala de um item (ex.: geladeira) e o short link abre landing
de cupom (`Cupom de Desconto 2026`), o espelho deixava título/foto do produto
com o clique no cupom. Agora marca `skipped`/`produto_com_link_cupom`. Cupom
cujo título também é de cupom continua saindo. Conferir na carta do bot se
há "RESGATE" ou Instagram fixos — isso é template, não extração.

## Nina V3 — dashboard operacional (branch `nina-v3`) — 2026-11-27

Branch isolada (Railway não publica). Shell editorial, Home de decisões,
Ofertas, Esteira (`mirror_inbox`), Fontes & Espelho, Radar de cupons, VIP e
Monitor de preço (`/api/v3/*` + migrations `0019`/`0020`). Fontes BR
(Promobit/RSS) enfileiram no `mirror_inbox` e o bot dispara sozinho. Validar
local antes de merge em `master`. Ver `docs/V3.md`. Fase 2: arte cupom 9:16.

## Fontes BR → esteira automática — 2026-11-27

Catálogo por tenant (`feed_sources`): Promobit + RSS. Coletor resolve link de
marketplace, monta body estilo origem e insere pending no `mirror_inbox` de
cada bot ativo. Worker drena com freio/nicho (mesmo tubo do espelho). ADR-037
permanece para scraper ML/Shopee; fontes RSS/Promobit são o complemento
explícito pedido na V3.

## Espelho: fila do mais novo primeiro + radar com loja — 2026-11-27

Cupom dos últimos 20 min sai primeiro (o mais novo antes), mesmo com a fila
cheia de produto; produto também sai do mais novo para o mais antigo. Cupom
com mais de 20 min vira `cupom_velho`; o resto, com mais de 2 h,
`produto_velho` (ADR-045). Radar: cupom dos grupos entra com loja (link ou
texto), link e resumo; RSS só registra cupom com link de loja.

## Espelho: cupom na mensagem + envio imediato — 2026-11-26

Três modelos reais (Loe/Gio/`Por apenas:`) extrai preço+código. Template legado
injeta cupom; menção sem código avisa checkout. Dreno a cada 5s; cupom
fura intervalo/rajada e teto/hora do grupo (ordem e prazo da fila: ADR-045).
Tetos globais da conta seguem (ADR-044).

## Espelho: allowlist de origem no dashboard — 2026-11-26

Aba Plataforma → Espelho: escolher até 3 grupos que a Nina 1 espelha
(`GET/PUT /api/platform/mirror/source-groups`). Salvar grava no banco
(`platform_settings`) e tira da fila o pending dos grupos removidos. Sem
override, continua env `MIRROR_SOURCE_GROUPS` ou o padrão do código (ADR-043).

## Espelho: oferta com cupom sai na frente — 2026-11-26

Pending com cupom digitável (ex.: SUPEROFERTA) entra primeiro no lote e fura
intervalo/rajada de produto no freio — cupom esgota se ficar parado. Tetos
hora/dia anti-ban seguem. Sem cupom, o lote justo por bot continua.

## Fila do espelho justa por bot — 2026-11-26

O dreno pegava os 8 `pending` mais antigos no mundo. O freio do Achadinhos
segurava centenas na frente e a Tia Neide (outra conta) nunca entrava no lote
— 135 pending, 0 envios. Agora o lote pega o mais antigo de cada bot e só
depois completa com o resto.

## Título do espelho: sem corte e sem troca por outro item — 2026-11-25

O `nome[:120]` cortava o enfeite no meio ("todos os di"). Limite sobe para 200;
enfeite incompleto (termina em letra) é descartado. Se o caption já nomeia um
produto e o `og:title` fala de outro (ex.: saco de lixo vs KIT PRINCIPIA), fica
o caption — a página só substitui anúncio fraco (vitrine/faixa). Cupom da
origem continua saindo, sem "De x por" ornamental.

## Dedup de produto no espelho + cartão Gio — 2026-11-25

Vários grupos de origem ficam. O mesmo item (MLB / shop.item / ASIN) não sai de
novo no grupo em 24 h, salvo queda de preço ≥ `REENVIO_QUEDA_MINIMA`. No lote,
fica a cópia mais barata. SKU da oferta = `product_key`, não `mirror:{id}`.

`content.cartao_so_foto` (default off) manda a prévia só com a foto; se a
Evolution recusar, anexa a imagem. Patch da Evolution versionado em
`deploy/evolution/`. Carimbo de marca (estilo Loe) fica para depois.
Cartão conferido no grupo de teste (título invisível + miniatura via sharp na
Evolution; JPEG base64 do worker; GIF de aviso do ML descartado). Ligado só no
Nina teste.

## Enfeite usa o modelo que ainda responde — 2026-11-24

`gpt-4.1-nano` foi desligado e a API respondia 404. O enfeite passou para
`gpt-5.6-luna`, sem etapa de raciocínio, no mesmo limite curto de texto.

## Título da vitrine da Shopee não entra — 2026-11-24

`Direto do estoque da Shopee | Shopee 2026` é o título genérico do link curto.
Ele não substitui o nome do item e não sai no grupo. Se a mensagem só tiver
essa frase, a oferta não é enviada.

## Fila do dia encerra às 23:59 — 2026-11-24

O que ainda está pendente às 23:59 de Brasília sai da fila (`passou_o_dia`) e
não é enviado na manhã seguinte. Oferta que chega depois desse horário, já no
silêncio, continua na fila até o envio voltar.

## Título enfeitado — 2026-11-24

Com `OPENAI_API_KEY` no worker, o nome já conferido com a página ganha uma frase
curta e um ou dois emojis. Marca e modelo permanecem, e a linha não repete o
título do grupo de origem. Sem chave ou com linha que troca o nome, sai o
título da página — e, se ele for igual ao do grupo, a oferta não sai.

## Prévia só com a foto — 2026-11-24

A oferta sai com a foto do produto anexada e o link da loja no texto. O título
é o nome do item, não a faixa da mensagem ("COZINHA MAIS PRÁTICA"). Se o
anúncio for fraco (vitrine/faixa) e a página nomear o item, entra o nome da
página; se os dois nomeiam produtos diferentes, fica o caption. No carrossel, a
primeira mídia que não é vídeo. Sem foto, a oferta não sai. A página do
produto é lida com o agente do WhatsApp, porque a Shopee esconde a imagem de
um navegador comum.

## Foto da Shopee pula o vídeo da galeria — 2026-11-24

O vídeo, quando existe, é o primeiro slide. A foto enviada é a primeira mídia
seguinte que não seja vídeo. Se o carrossel inteiro for vídeo, a oferta não sai.

## Prévia do link também vira foto — 2026-11-24

Grupo de origem que manda o link (e o WhatsApp mostra a foto na prévia, sem
anexo) gravava `has_media=false`. O espelho agora guarda `jpegThumbnail` ou
`thumbnailUrl` do `extendedTextMessage` e envia essa foto quando o `og:image`
da página não vem.

## Só espelho (sem scraper) — 2026-11-24

`ENABLE_SCRAPER_DISCOVERY` off por padrão (ADR-037): worker não roda
`monitor.ciclo` / descoberta Shopee·ML·Amazon·Magalu. Fonte de produto =
espelho WhatsApp (ADR-036). Scrapers ficam no código para religar via env.

## Espelhamento WhatsApp (plataforma) — 2026-11-24

Nina 1 (rótulo fixo) é capturadora **da plataforma**; todo bot **ativo** entra
no fan-out sem toggle (subset opcional `source_group_names`). Webhook
`POST /api/webhooks/evolution` → `mirror_captures` (neutra) → `mirror_inbox`
por bot (migrations `0013`–`0017`). Worker: parse loja → credencial do bot →
`passa_filtros_espelho` (nicho/bloqueios, sem preço) → `garantir_afiliado` →
freio → **template do bot** + foto (CDN/`og:image` primeiro; fallback WA)
+ link afiliado da **conta do bot** (sem citar origem) → envio. ML: resolve
`meli.la` → `/social/?ref=` → PDP `/p/MLB…` → `createLink` (não reusa
afiliado de terceiro). Env: `PUBLIC_API_BASE_URL`, `EVOLUTION_WEBHOOK_SECRET`,
opcional `MIRROR_SOURCE_GROUPS`. Ver ADR-036.

## Coletor local ML (Chromium) — 2026-11-23

Reprobe: httpx ainda cai em `/gz/account-verification` em mais-vendidos/ofertas.
createLink e a fila `produtos_meli` seguem ok. Script
`scripts/coletar_meli_mais_vendidos.py` + `requirements-collector.txt`: Playwright
headed na máquina do dono, PATCH no bot via login admin. Rodar 1×/dia (fila 48 h).
Endpoint interno dedicado ainda não existe (PATCH reenvia settings completo).
Dono rejeitou coletor como solução do ML.

## Fila manual de produtos ML — 2026-11-23

HTML `/mais-vendidos` e `/ofertas` caem em account-verification (mesmo no PC de
casa, com cookie válido). `/highlights` com OAuth + metrics continua 403
PolicyAgent na conta de afiliado. `content.produtos_meli` alimenta o scraper;
bookmarklet no Opera copia o ranking; createLink afilia. Após bloqueio HTML o
scraper pausa ~45 min para não martelar o cookie. Ver ADR-035.

## Prioridade da loja inclui Amazon e Magalu — 2026-11-23

`filters.prioridade_loja` aceita `amazon` e `magalu`. No bot, a loja escolhida
vai inteira na frente e as outras ficam de reserva no mesmo ciclo. `alternar`
continua começando por Shopee ou Mercado Livre e misturando quem tem conta.
O texto de “uma loja por ciclo” deixa de dizer que a fila é só Shopee e ML.

## Amazon por etiqueta, sem Creators API — 2026-11-23

Conta `amazon`: ID da loja e ID de rastreamento (os dois terminam em `-20`).
Salvar grava `tracking_id` cifrado para a conta contar como utilizável. O worker
busca `/s` e só envia `amazon.com.br/dp/ASIN?tag=`. URL crua, `amzn.to` ou
etiqueta de outra pessoa não sai. Verificação de robô avisa uma vez e o ciclo
segue sem oferta. Migration `0011_amazon_platform`.

## Teste do cookie ML não depende do anúncio — 2026-11-23

O botão Testar manda um produto fixo ao createLink. Se o anúncio saiu do ar,
o ML responde 200 com `The condition is unknown` ou error 111. Isso passa a
contar como sessão aceita; 401/403 continua invalidando o cookie.

## Magalu pelo Magazine Você — 2026-11-18

Conta `magalu` no dashboard: um campo com a página ou o nome da loja
(`magazinevoce.com.br/suajoja`). Salvar grava `config.store_slug` e a credencial
`store_tag` e testa a página. Não há cookie. O worker reescreve produto
(`…/p/…`) para `https://www.magazinevoce.com.br/{loja}/…` e recusa URL crua ou
de outra loja. A busca pública do catálogo responde 403 nesta rede: o ciclo
avisa uma vez e segue sem oferta da Magalu. `uma_loja_por_ciclo` reveza
Shopee, Mercado Livre, Magalu e Amazon. Migration `0012_magalu_platform`.

## Prioridade de loja: curto-circuito para a reserva — 2026-11-10

Com `prioridade_loja` empilhada, falha de createLink na preferida não varre mais
todas as ofertas dela antes da reserva. ADR-032 atualizado: primeira falha de
afiliado libera a reserva no mesmo ciclo; 401/403 bloqueia a plataforma no ciclo;
visto `afiliado` evita retentar; cache MELI por URL entre grupos. Dashboard avisa
quando `uma_loja_por_ciclo` anula a prioridade e clarifica `check_interval`.

## Kanban pessoal na Controle — 2026-11-02

Página `/tarefas` no grupo Controle: boards pessoais por usuário (ADR-034),
migration `0010_task_boards`, API `/api/task-boards*` e UI com `@dnd-kit`
(colunas, cartões, labels, prazo, prioridade, checklists, comentários). Seed
automático do quadro padrão no primeiro GET. Sem compartilhamento entre usuários,
anexos ou realtime. Testes em `tests/test_tasks_api.py`; cobertura de rotas
atualizada em `test_tenant_isolation.py`.

## Backup lógico e restauração — 2026-10-14

Implementado em `feat/saas`, sem commit, push ou deploy:

1. `scripts/backup_db.py`: psycopg 3, snapshot `REPEATABLE READ READ ONLY`, COPY
   CSV em streaming para ZIP de todas as tabelas base de `public`, manifesto
   com revisão Alembic, data UTC, servidor, colunas/tipos e contagens. Resumo
   sem credenciais; arquivo existente preservado e ZIP incompleto removido.
2. `scripts/restore_db.py`: confirmação pelo nome do banco, recusa de dados
   operacionais, reconstrução na revisão exata via Alembic com `DATABASE_URL`
   em processo separado e criação das duas tabelas legadas por metadata.
   Carga transacional com FKs/gatilhos suspensos, papel de sessão restaurado,
   contagens conferidas e sequências ajustadas. Seeds platforms/plans são
   substituídos; alembic_version fica sob gestão do Alembic.
3. `tests/test_backup_db.py`: oito testes em Postgres real, com comparação
   linha a linha de todas as tabelas, tipos nativos, token cifrado, livro-razão,
   sequências vazias/preenchidas, gatilho após carga, revisão 0006, concorrência,
   rollback e recusas de confirmação/dados/arquivo existente.
4. DEPLOYMENT atualizado com TCP Proxy temporário e `DATABASE_PUBLIC_URL`,
   geração, guarda fora do repositório, restauração e limites do formato;
   `backups/` ignorado pelo Git e contexto dos agentes atualizado.

Validação no Postgres local 16.15 (`ninaofertas_test`): **415 testes backend
passaram** (208,61 s), incluindo os **8 testes novos**; `ruff check .` sem erros.
A suíte usou `--basetemp=.tmp/backup-full -o cache_dir=.tmp/backup-cache` pelas
restrições da sandbox; os 268 warnings são da configuração existente do Alembic
(`path_separator`). A compatibilidade com Postgres 18 usa COPY pelo protocolo
do psycopg, sem pg_dump; servidor 18 não foi acessado nesta tarefa. Cópia real
do `nina-db`, ensaio dessa cópia antes do deploy, armazenamento externo e
agendamento continuam pendentes operacionais. Dashboard e worker não alterados;
nenhum envio real, acesso a produção ou alteração de infraestrutura.

## Filtro de público — 2026-10-13

Implementado em `feat/filtro-publico`: termos casam no início de palavra; público e
limiar opcionais por bot, Jev `jev-1.13.0` antes do freio, cache TTL/LRU e falha aberta.
Rejeições gravam `visto` identificado por bot/configuração, sem alterar a baseline.
Dashboard, OpenAPI/tipos e documentação atualizados. Nenhum teste antigo ajustado,
ADR, commit, push ou deploy; API externa e WhatsApp simulados nos testes.

Validação no Postgres local `ninaofertas_test`: backend `267 passed, 147 warnings in
61.20s (0:01:01)`; Ruff `All checks passed!`; dashboard lint com exit code 0,
`Test Files 17 passed (17)`, `Tests 60 passed (60)` e build `✓ built in 540ms`.
Warnings de depreciação das dependências. Pytest usa basetemp/cache no workspace
por restrição de acesso ao TEMP padrão da sandbox.

Etapa 2: `classificador_publico` por bot (`jev`/`haiku`, padrão Jev), select no
dashboard, contrato e tipos gerados. Haiku `claude-haiku-5-5` via SDK oficial
`anthropic==1.13.0`, chave opcional, falha aberta, cache/aviso separados por provedor.
Rejeições incluem o classificador para permitir reavaliação após a troca. Script
`scripts/comparar_classificadores.py` compara probabilidades, latências, precisão e
revocação de `nao`, preserva CSV e pula provedores sem chave. Base de 99 produtos
copiada para `scripts/dados/`, com esperado vazio. Sem commit, push ou deploy.
Decisão registrada no ADR-025; a escolha do classificador cabe ao dono após os testes.

Validação da etapa 2 no Postgres local `ninaofertas_test`: backend `296 passed,
149 warnings in 74.96s (0:01:14)`; Ruff `All checks passed!`; dashboard lint com
exit code 0, `Test Files 17 passed (17)`, `Tests 60 passed (60)` e build
`✓ built in 633ms`. `npm run gen:api` executado via `npm.cmd` (PowerShell bloqueia
o wrapper `.ps1`). Pytest com basetemp/cache no workspace, como na etapa 1;
warnings de depreciação do Alembic. Comparador executado sem ambas as chaves:
dois provedores pulados, 99 linhas e campos de resultado vazios. Cópia do CSV
idêntica ao original, com 99 rótulos vazios. Contratos Jev/Haiku testados com mocks;
nenhuma chamada real às APIs nem envio ao WhatsApp nesta validação.

## Produtos em alta — 2026-10-02

Implementado em `feat/produtos-em-alta`: origem de produtos por bot (`novidades`,
`mais_vendidos`, `ambos`), Shopee por vendas e ranking público do ML por categoria,
mínimo de vendas e exigência de desconto para mais vendidos, score por loja e controles
no dashboard. Padrão anterior preservado; freio, deduplicação e reenvio sem mudanças.
OpenAPI/tipos regenerados, parser coberto por amostra real e consultas testadas sem rede.
Sem ADR (a cargo do Claude), commit, push ou deploy; comparação real no bot de teste pendente.

Validação final no Postgres local `ninaofertas_test`: `214 passed, 130 warnings in 56.65s`;
Ruff `All checks passed!`; dashboard lint com exit code 0, `Test Files 17 passed (17)`,
`Tests 59 passed (59)` e build `✓ built in 384ms`. Warnings de depreciação das dependências;
pytest com basetemp/cache no workspace por restrição de acesso ao TEMP padrão.

14 fases. Cada uma é uma tarefa fechada para o Codex, com critério objetivo de
conclusão. Nenhuma fase pode deixar o bot fora do ar.

**Estado:** ⬜ não iniciada · 🟡 em execução · 🔵 em revisão · ✅ concluída

| # | Fase | Estado | Depende de | Agente |
|---|---|---|---|---|
| 0 | Documentação e baseline | ✅ | — | Claude |
| 1 | Estrutura do monorepo + `core/` | ✅ | 0 | Codex A |
| 2 | Migrations e modelo de dados | ✅ | 1 | Codex A |
| 3 | API: auth, usuários, auditoria | ✅ | 2 | Codex A |
| 4 | API: plataformas, contas, credenciais | ✅ | 3 | Codex A |
| 5 | API: bots, telefones, grupos | ✅ | 4 | Codex A |
| 6 | Worker lê config do banco | ✅ | 5 | Codex B (**sozinho**) |
| 6b | Bot ativo sem grupo não silencia a operação | ✅ | 6 | Codex B |
| 7 | Atribuição: sub_id + redirect | ✅ | 6 | Codex B |
| 7b | Atribuição de vendas do ML por etiqueta | ⬜ | 7 | spike com cookie válido |
| 8 | API: despesas, campanhas, vendas | ✅ | 4 | Codex C ∥ 6 |
| 8b | Sincronização real de vendas (Shopee API, ML painel) | ✅ | 8 | Codex C |
| 9 | API: métricas e agregações | ✅ | 8 | Codex C |
| 10 | Alertas e observabilidade | ✅ | 6, 9 | Codex C |
| 11 | Frontend: base, auth, layout | ✅ | 3 | Codex D ∥ 6–10 |
| 3b | Logout que encerra a sessão no servidor | ✅ | 3 | Codex A |
| 12 | Frontend: gestão (contas, bots, grupos) | ✅ | 5, 11 | Codex D |
| 13 | Frontend: dashboard, métricas, despesas | 🔵 | 9, 11 | Codex D |
| 14 | Deploy, hardening, testes E2E | 🟡 | todas | Claude + Codex |
| 16 | Portar mudanças operacionais do Miura para o dashboard | ✅ | 6, 12 | Codex |
| 17 | Bot com vários grupos: mesma oferta em todos (ADR-021) | ✅ | 6 | Codex |
| 18 | Mudanças do Miura na V1 viram opções por bot (ADR-022) | ✅ | 16 | Codex |
| 19 | Aviso global de worker parado, grupo por convite e mensagens acentuadas | ✅ | 18 | Codex |

**2026-09-30:** a V2 (bot + dashboard) é o `master` e o bot em produção na Railway
(`nina-api`, `nina-worker`, `nina-dashboard`, banco `nina-db`). A V1 ficou no branch
`v1-legado`, com o serviço `ninaofertas` desligado. Fase 13: páginas no ar, falta
conferir o critério com dados reais. Fase 14: deploy feito; faltam backup agendado e
verificado, E2E e revisão de segurança final.

**Paralelismo seguro.** A regra é um agente por diretório. `core/` + `api/` é o
Codex A; o worker é o Codex B **sozinho** (é o código vivo — ninguém mais toca);
`api/routers/metrics|expenses|sales` é o C; `dashboard/` é o D. As fases 8–13
paralelizam com 6–7 porque tocam arquivos disjuntos. A fase 6 nunca roda em
paralelo com outra coisa que toque o worker.

---

## Fase 1 — Estrutura do monorepo

Reorganizar sem mudar comportamento. O bot precisa continuar rodando idêntico.

```
ninaofertas/
├── core/           models, repositórios, cripto, clientes de plataforma, métricas
│   ├── db.py  models.py  crypto.py  safety.py  metrics.py
│   ├── platforms/  base.py  shopee.py  mercadolivre.py  aliexpress.py
│   └── importers/  base.py  shopee_csv.py  mercadolivre_csv.py
├── api/            FastAPI
├── worker/         o bot atual (main, monitor, scraper, filters, dedup, ...)
├── dashboard/      React + Vite + TS
├── migrations/     Alembic
├── tests/
└── docs/
```

Critério: `python -m worker.main` roda como antes · imports resolvem ·
`pytest` passa · `railway up` do worker continua saudável.

## Fase 2 — Migrations

Alembic com `alembic stamp` do schema atual (`ofertas`, `envios` **não são
recriadas**), depois as tabelas de [DATABASE.md](DATABASE.md) e as colunas
aditivas nullable. Seed: plataformas, categorias de despesa, usuário admin,
e conversão dos dois canais de `config.py` em linhas de `bots`.

Critério: `alembic upgrade head` em banco limpo e em cópia do banco de produção
· `downgrade` volta · dados de `ofertas`/`envios` intactos · seed idempotente.

## Fase 3 — API: auth e auditoria

JWT, argon2id, refresh em cookie HttpOnly, RBAC (admin/operator/viewer),
middleware de auditoria com redação de campo sensível, rate limit, envelope de
erro, `/api/health`.

Critério: login funciona · rota protegida devolve 401 sem token · audit_log
grava before/after com segredo redigido · testes de auth passam.

## Fase 4 — API: plataformas, contas, credenciais

CRUD de contas, cripto AES-GCM com `CREDENTIALS_KEY`, credenciais write-only,
`/test` real por plataforma, derivação de status.

Critério: **nenhuma rota devolve valor de credencial** (teste automatizado que
varre as respostas em busca do valor gravado) · `PUT` + `/test` renovam o cookie
do ML de ponta a ponta · múltiplas contas por plataforma funcionam.

## Fase 5 — API: bots, telefones, grupos

CRUD, duplicar bot, ativar/pausar, `bot_groups`/`bot_platform_accounts`,
descoberta de grupos via evolution-api, validação do `settings` com os tetos de
`core/safety.py`.

Critério: criar bot pela API sem tocar em código · duplicar copia grupos e contas
· sync traz os grupos reais do telefone · pacing acima do teto devolve 422.

## Fase 6 — Worker lê config do banco ⚠️

**A fase mais delicada — é o código que está no ar.**

`config.py` passa a montar os canais a partir de `bots` (cache TTL 30s), com
fallback para `config.json` se o banco não tiver bot ativo. O número do bot sai
do literal em `whatsapp.py` e vem de `phones`. Credenciais vêm da conta, não de
`settings`. O worker drena `commands`, grava `automation_runs`/`events`, manda
heartbeat, e persiste o estado de baseline (resolve P8).

Não muda: filtros, dedup, freios anti-ban, formatação, envio.

Critério: com banco vazio o bot se comporta **exatamente** como hoje · com bot no
banco, alterar limite no dashboard reflete em ≤1 ciclo sem restart · pausar pelo
dashboard para os envios em ≤1 ciclo · restart não refaz baseline · 24h em
produção sem regressão de envio.

**Revisto pelo ADR-020 (2026-09-24):** o fallback saiu. O worker só publica bots
ativos do dashboard, envia pela instância do telefone do bot e usa só a conta
vinculada (sem conta de uma plataforma, as ofertas dela ficam de fora). Com banco
vazio, o worker fica ocioso. A API só ativa bot com telefone com instância, grupo
e conta com credencial.

## Fase 7 — Atribuição

**Spike primeiro** (1–2h, antes de construir): confirmar que Shopee e ML aceitam
`sub_id` no link e o devolvem no relatório de comissão. O resultado decide se a
atribuição por grupo é real ou estimada — e é registrado em DECISIONS.md antes de
qualquer código.

Depois: `sub_id = {bot_slug}:{group_short}:{oferta_id}` na geração do link,
gravado em `envios.sub_id`, e o redirect `/r/{code}` com `clicks`.

Critério: link enviado carrega sub_id · clique grava linha · relatório da
plataforma devolve o sub_id (ou a limitação está documentada).

## Fase 8 — Despesas, campanhas, vendas

CRUD de despesa com todos os campos pedidos, categorias, campanhas, import CSV
idempotente de vendas/comissões por plataforma, `sales/sync` onde houver API.

Critério: despesa manual completa · reimportar o mesmo CSV não duplica ·
CSV malformado devolve erro por linha, sem importar nada pela metade.

## Fase 9 — Métricas

`core/metrics.py` com todas as fórmulas de DATABASE.md, rotas de overview,
timeseries, breakdowns, funil, comparação de período, `null` em denominador zero.

Critério: testes com dataset fixo conferem cada fórmula · divisão por zero devolve
`null` · overview responde < 500 ms no volume atual · filtros combinam.

## Fase 10 — Alertas e observabilidade

Detectores: bot offline, auth expirada, conta desconectada, grupo inacessível,
falha de publicação, erro recorrente, queda de conversão, custo anormal,
automação parada, dados desatualizados. Dedup por `dedup_key`, ack/resolve,
retenção de eventos.

Critério: expirar um cookie de propósito gera **um** alerta (não um por ciclo) ·
alerta resolve sozinho quando a causa some · dashboard não é inundado por log.

## Fase 11 — Frontend: base

Vite + React + TS + TanStack Query + React Router + shadcn/ui + Tailwind,
cliente de API tipado, login, layout, tratamento de erro, dark mode, responsivo.

Critério: login e refresh funcionam · 401 redireciona · build limpo · sem `any`
solto · nenhum segredo no bundle.

## Fase 12 — Frontend: gestão

Telas de contas (com estado de credencial e renovação), bots (CRUD, duplicar,
pausar, settings), telefones (QR, status), grupos (descoberta e associação).

Critério: toda operação do backend tem UI · renovar cookie pelo dashboard
funciona ponta a ponta · aviso claro ao violar teto de pacing.

## Fase 13 — Frontend: dashboard

Overview com KPIs e variação, gráficos (Recharts), breakdowns por
plataforma/conta/bot/grupo/campanha/nicho, filtros globais persistidos na URL,
despesas, área de alertas, área técnica de logs separada.

Critério: os filtros pedidos funcionam e combinam · `null` aparece como "sem
dados" · as perguntas do briefing (onde perco dinheiro, o que performa) são
respondidas em ≤2 cliques · usável no celular.

## Fase 14 — Deploy e hardening

Serviços `nina-api` e `nina-dashboard` na Railway, `CREDENTIALS_KEY`/`JWT_SECRET`
/`WORKER_TOKEN` gerados, CORS restrito, security headers, `pg_dump` agendado,
E2E, revisão de segurança final, migração das env vars operacionais para o banco.

Critério: dashboard no ar com HTTPS · bot rodando normal · nenhum segredo no
frontend · backup verificado · `/api/docs` bate com este contrato.

---

## Verificações realizadas

### V1 — Migrations validadas contra Postgres real ✅ (2026-09-22)

As revisions 0001–0003 foram executadas de verdade contra a instância Postgres
da Railway, em bancos descartáveis. **Nada foi aplicado ao banco de produção.**

**Como acessar o Postgres interno** (o método que funciona — `railway run` não
serve, pois injeta as vars mas roda local e o host interno não resolve):

```bash
railway connect Postgres --tunnel-only --port 55432   # não imprime nada; segura o túnel
# em outro terminal:
export PGPASS=$(railway variables --service Postgres --kv | grep '^POSTGRES_PASSWORD=' | cut -d= -f2-)
export DATABASE_URL="postgresql://postgres:${PGPASS}@127.0.0.1:55432/<banco>"
```
Exige chave SSH registrada (`railway ssh keys add --key <caminho windows do .pub>`).

**Cenário 1 — banco vazio.** `upgrade head` criou 22 tabelas + `alembic_version`.
Tipos conferidos no banco: `NUMERIC(14,2)` para dinheiro, `NUMERIC(7,4)` para
percentual, `TIMESTAMPTZ` para timestamp.

**Cenário 2 — simulação de produção.** Recriado o schema legado com o DDL
original (`ofertas`/`envios` sem as colunas novas) e populado com dados, então
`upgrade head` por cima. Resultado medido:

| Verificação | Resultado |
|---|---|
| Colunas perdidas em `ofertas` | **nenhuma** |
| Colunas perdidas em `envios` | **nenhuma** |
| Colunas adicionadas | exatamente as 4 esperadas, todas nullable |
| Contagem de linhas antes/depois | idêntica |
| Conteúdo das linhas | idêntico |
| `downgrade base` | remove só as tabelas novas; `ofertas`/`envios` e dados intactos |

**Suíte completa:** 24/24 passando com `TEST_DATABASE_URL` apontando para o
Postgres real (os 2 testes de migration deixaram de pular).

Bancos de teste removidos ao final; produção conferida intacta (640 ofertas,
608 envios — os mesmos números de antes).

> Mesmo com isso verificado, o passo 1 antes de aplicar em produção continua
> sendo `pg_dump`. Teste bem-sucedido reduz risco; não substitui backup.

---

### V2 — Testes da API exigem Postgres, não SQLite (2026-09-22)

`tests/test_api.py` roda contra Postgres real (`TEST_DATABASE_URL`) e monta o
schema aplicando `alembic upgrade head`, não `create_all` tabela a tabela.
Sem a variável, pula com instrução de como rodar.

O caminho SQLite foi **removido de propósito**. Os models usam tipos e funções
que só existem no Postgres (`CITEXT` no email, `INET` no ip da auditoria,
`now()` e `gen_random_uuid()` como server_default, `JSONB`). Emular isso deixaria
o teste verde contra algo que não é o que roda em produção — e foi exatamente
rodando em Postgres de verdade que apareceu o **B3** abaixo, que o SQLite
escondia atrás de um erro genérico.

---

### V3 — Desempenho das métricas: orçamento de consultas, não cronômetro (2026-09-23)

O critério "overview < 500 ms" mede tempo de relógio, que inclui a rede até o
banco. Pelo túnel local (~147 ms por ida e volta) o overview leva ~4 s; dentro
da Railway, com API e banco lado a lado (~1 ms), o esperado é bem abaixo de
500 ms. O teste agora verifica o que o código controla: **no máximo 14 consultas
SQL** por overview. O número é constante — 11 sem as tabelas legadas, 13 com
`ofertas`/`envios` como em produção — e não cresce com o volume de dados; os
loops em `core/metrics.py` percorrem listas fixas de tipos de evento, não linhas.

O cronômetro continua no teste, ligado por `METRICS_LATENCY_CHECK=1`. **Rodar
com essa variável na Railway durante a fase 14** para fechar o critério.

### V4 — Trava contra rodar a suíte no banco de produção (2026-09-23)

Os fixtures apagam o schema `public` inteiro para montar um banco limpo.
Apontados para produção por engano, destruiriam `ofertas` e `envios`.
`tests/_db_guard.py` faz os dois fixtures se recusarem a rodar num banco
chamado `railway` (ou sem nome). Validado chamando a função diretamente —
nunca rodando a suíte contra produção.

### V5 — Resolver o mesmo alerta duas vezes ✅ verificado (2026-09-24)

O cenário que motivou o ADR-016 (alerta que resolve, reabre e resolve de novo)
está coberto só pelos testes do agente. A verificação independente foi
interrompida a pedido do usuário e refeita em 2026-09-24: expirado ×5 → 1 aberto;
renovado → 1 resolvido; expira de novo → 1 aberto + 1 resolvido; renovado de novo
→ 2 resolvidos. O índice parcial da 0004 aceita a segunda resolução.

### V6 — Topologia de deploy validada localmente (2026-09-24)

Os arquivos de `deploy/` foram exercitados antes de existir qualquer serviço:
o Caddy oficial (2.11.4) validou o `Caddyfile` e serviu o build do dashboard com
proxy de `/api` para a API subida com o `startCommand` **lido do próprio
`deploy/railway.api.toml`**. Resultado: SPA na raiz e em rota profunda (fallback
para o index), cabeçalhos de segurança, login e refresh pelo proxy, API em
IPv6 (`[::]`), e um `X-Forwarded-For` forjado pelo cliente **ignorado** (a
auditoria gravou o IP real).

Dois defeitos achados e corrigidos no caminho: `--forwarded-allow-ips '*'` era
expandido pelo shell para a lista de arquivos (a API não subia) — virou
`--forwarded-allow-ips=*`; e `pyproject.toml` declarava Python `>=3.10`, mas o
código usa `typing.Self` (3.11+). Agora `>=3.12`, com `.python-version` fixando
3.12 na Railway; imports e testes rodados de fato em 3.12.10.

O README foi seguido do zero num ambiente limpo (venv novo, `npm ci` numa cópia
só dos arquivos versionados): instalação, migrations, seed, API, worker,
testes e build funcionaram como descrito.

---

## Bugs encontrados durante a obra

Achados que **já existiam** antes deste projeto. Não foram corrigidos na hora
para não misturar mudança de comportamento com refatoração estrutural.

### B10–B13 — Achados rodando a branch localmente ✅ corrigidos (2026-09-24)

Os testes do frontend simulam a API e os da API não cobriam algumas rotas; só
usar o dashboard de verdade revelou:

- **B10** — listas de seleção pediam `page_size=200` e a API aceitava 100: 422 em
  todas. Limite subiu para 200; `tests/test_dashboard_contract.py` cruza o que o
  dashboard pede com o `openapi.json`.
- **B11** — `/api/audit-logs` dava 500 com IP real (INET volta como
  `IPv4Address`). A tela de Auditoria quebraria sempre em produção.
- **B12** — editar bot dava 500 ao salvar settings (dump duplo). Nenhum teste
  chamava o PATCH; `tests/test_patch_routes.py` cobre as rotas de escrita que
  estavam sem teste.
- **B13** — a Shopee não podia ser cadastrada pelo dashboard (o modal só
  oferecia cookie/token; o worker lê `app_secret`). A tela agora pede o que cada
  plataforma exige.

### B1 — Cupom da Shopee entra na vaga que já existe ✅ 2026-10-19

O `NameError` de `nome=linha` em `_parse_shopee` engolia a fonte inteira
(`Scraper.executar`) e o log ficava em 0 cupons. O dono pediu para ligar o envio.
O parse usa `_linha_beneficio`; um voucher quebrado não derruba os outros. A
fonte principal continua `voucherOfferV2` com `offerLink` afiliado. O fallback
`shopeeOfferV2` só entra com código digitável ou desconto explícito. Com
`cupom_venda_indireta`, o cupom disputa a vaga até `max_cupons_por_dia`; sem a
flag, não rouba o produto a cada ciclo. Estourado o teto, o produto segue.
O cupom conta 1 no freio. ADR-031.

`content.cupom_venda_indireta` (padrão false) usa essa vaga para cupom afiliado
da Shopee e, se cadastrado em `cupons_meli`, do Mercado Livre. Sem liberação de
Cupons na Central do ML, a lista fica vazia. ADR-033.

`filters.prioridade_loja` (padrão `alternar`) deixa o bot escolher a loja da
frente. `mercado_livre` ou `shopee` põe a preferida na frente com a outra de
reserva. ADR-032.

**Status:** feito. Não aumenta o ritmo do número.

### B1b — Cupons de fato disparam + formato concorrente ✅ 2026-11-10

Causa de “nunca saiu cupom”: flag desligada (cupom atrás do produto com 1
vaga/ciclo), `cupons_meli` vazio no ML, dedup one-shot com preço 0. Mudanças:
aviso no dashboard + log do worker; mensagem no estilo urgência (Shopee/MELI);
dedup de cupom 1×/dia Brasília; warning se Shopee zerar com credencial;
`config.json` do seed liga `cupom_venda_indireta`. **Pós-deploy:** no bot Nina
confirmar a flag ligada e checar log `[Cupons]` + mensagem no grupo.

### B1c — Scrape ML /cupons → _Container_ + afiliado ✅ 2026-11-11

Worker captura `mercadolivre.com.br/cupons` (httpx + cookie), monta
`_Container_{id}?coupon_campaign_id={id}`, createLink → `meli.la`. Sem
Playwright/Aplicar. Cache 30 min; captcha e error 111 fail-soft. Imagem
`assets/cupom_meli.png`. ADR-033.

### B1d — Cupom com intervalo no dashboard ✅ 2026-11-11

`Enviar cupons` + `intervalo_cupom_minutos` (padrão 90) + links ML opcionais no
BotDetail. Cupom novo na hora; pode repetir após o intervalo. ADR-033.

### B1e — Cupom e produto no mesmo ciclo ✅ 2026-11-11

Trilhas separadas: cupom devido + produto(s) na mesma rodada; intervalo/rajada
de produto ignoram cupom. Tetos hora/dia anti-ban seguem. ADR-033.
**Pós-deploy:** ligar envio no bot; cookie ML; log `[Cupons]` + produto no mesmo ciclo.

### B1 — histórico: cupons adiados em 2026-09-22

`worker/sources/cupons.py` usava `nome=linha` sem definir `linha`. O dono adiou
o conserto em 2026-09-22 porque ligar a fonte mudaria o que chega no grupo.
Retomado em 2026-10-19, com o teto diário que já existia no dashboard.

### B3 — `audit_logs.ip` é INET e derrubava o login ✅ corrigido

`record_audit` gravava `request.client.host` cru numa coluna `INET`. Qualquer
valor que não seja um IP válido faz o Postgres recusar o INSERT — e como a
auditoria do login acontece dentro da request, **o login inteiro respondia 500**.

Apareceu com o TestClient, que se identifica como `"testclient"`, mas não é
artefato de teste: um proxy mal configurado, um `X-Forwarded-For` forjado ou um
socket Unix produziriam o mesmo 500 em produção — numa rota crítica e sem pista
no corpo da resposta, já que o handler 500 (corretamente) não vaza detalhe.

**Corrigido nesta fase:** `_ip_valido()` valida com `ipaddress.ip_address()` e
grava `NULL` quando não reconhece. Auditoria não pode derrubar a operação que
ela registra.

### B9 — Seed + worker silenciariam a operação no deploy ✅ corrigido (fase 6b)

Achado lendo seed e worker juntos. `core/seed.py` cria o bot `achadinhos`
**ativo** (porque `CANAIS["achadinhos"]["ativo"]` é True), mas **sem telefone e
sem grupos**. O `config_provider` passa a devolver esse bot, o worker sai do
modo legado, e `canais_ativos()` itera os grupos do bot — nenhum. Resultado:
**nenhum canal, nenhum envio, nenhum erro.** Os testes passavam porque cada
peça funciona isolada.

Correção em três camadas (fase 6b): seed cria bots pausados; a API recusa
ativar bot sem telefone e grupo; o worker só considera bot com grupo como
rodável e, sem nenhum rodável, permanece no legado — com alerta explicando.

**Não aplicar migrations + seed em produção antes da 6b.**

### B6 — `/api/events` dava 500 sem filtro de data ✅ corrigido (fase 10)

As condições de filtro eram montadas todas antes de conferir quais tinham
valor. `Event.level == None` vira `IS NULL`, mas `Event.created_at >= None`
levanta `ArgumentError` já na construção — então a listagem sem `from`/`to`,
o uso mais comum da área técnica, respondia 500.

### B7 — `/api/system/status` dava 500 sempre ✅ corrigido (fase 10)

`dict(session.execute(...))`: o `Result` do SQLAlchemy tem `.keys()`, e o
`dict()` do Python o trata como mapping e tenta indexá-lo. A resposta para
"está tudo funcionando?" falhava em toda chamada. Corrigido com `.tuples().all()`.

### B8 — Logout não encerrava a sessão no servidor ✅ corrigido (fase 3b)

Verificado ponta a ponta: um cookie de refresh copiado antes do logout
continuava renovando a sessão (200), e o access token antigo seguia válido.
Correção especificada como fase 3b: `users.session_version` na claim dos
tokens, incrementada no logout, na desativação e na troca de senha.

### B4 — Telemetria podia derrubar o ciclo de ofertas ✅ corrigido (fase 8b)

`monitor.ciclo()` desempacotava o retorno de `telemetry.iniciar_ciclo` fora de
qualquer proteção. A função real sempre devolve um par, mas um retorno fora do
formato quebraria o envio — contrariando a regra da fase 6 de que telemetria é
best-effort. Agora retorno inesperado vira "sem run" e o ciclo segue.

### B5 — Migrations silenciavam os logs da aplicação ✅ corrigido (fase 8b)

`migrations/env.py` chamava `fileConfig()` com o padrão
`disable_existing_loggers=True`. Qualquer migration executada no mesmo processo
**desativava todos os loggers já criados** — inclusive os WARNINGs de status
desconhecido e de credencial expirada. Na suíte, aparecia como falha dependente
da ordem dos testes. Mecanismo provado isoladamente (`logger.disabled`
True → False) antes da correção.

### B2 — `E741` nome de variável ambíguo (`l`)

`worker/filters.py:337,392` e `worker/monitor.py:29`. Cosmético, sem impacto.
Corrigir quando esses arquivos forem tocados por outro motivo.

---

## Ordem de valor

Se for preciso parar antes do fim, o ponto de corte com mais valor entregue é
**a fase 6**: a partir dela a operação já é administrável sem SSH, que é o
critério principal do projeto. Fases 7–13 agregam medição; 1–5 sozinhas não
mudam o dia a dia.


## Bots de teste — 2026-10-02

Implementado na branch `feat/bot-de-teste`: migration 0006, criação com origem opcional,
importação transacional com backup e arquivamento, restauração com backup, auditoria,
filtros de listagem e dashboard com diferenças/confirmação e aviso de grupos reais.
Worker separa intervalo, rajada e tetos globais de produção/teste, mantendo freio por
grupo e deduplicação. Testes cumprem seus ciclos de baseline mesmo em grupos com
envios prévios da produção. Configuração recarregada pelo TTL de 30 segundos sem reinício.
Métricas de envios/cliques/vendas excluem testes por padrão, incluindo-os quando
`bot_id` é explícito. Despesas, campanhas e entradas em grupos mantêm os cálculos atuais.
ADR-023 será escrito pelo dono; nenhum commit, push ou deploy nesta tarefa.

Validação final (Postgres local `ninaofertas_test`): backend `189 passed, 127 warnings in
62.93s (0:01:02)`; Ruff `All checks passed!`; dashboard lint com exit code 0,
`Test Files 17 passed (17)` e `Tests 58 passed (58)`, build `✓ built in 389ms`.
OpenAPI e tipos TypeScript regenerados; testes cobrem migration upgrade/downgrade,
baseline em grupos existentes, freio e diferenças de configuração no componente.
O pytest usou basetemp/cache dentro do workspace por falta de acesso ao TEMP padrão
da sandbox. Warnings restantes são de depreciação de dependências. Sem publicação
real em WhatsApp nem deploy.

## Correções do dashboard — 2026-10-13

Branch `feat/dashboard-fixes`, sem commit/push/deploy. Corrigidos os 13 itens da
auditoria: datas inclusivas e horas em Brasília, saúde pela execução concluída
com detecção de ciclo travado, sucesso de sync separado da última venda,
histórico CSV/automático/manual, links de alertas para vendas, séries completas,
quebras sem totais duplicados com “Sem atribuição”, comissão pendente e pedidos
confirmados, polaridade e arredondamento dos KPIs, números reais com selo Teste,
conciliação de comissão uma vez por conta/data, filtros independentes com reset
de página, paginação de execuções e comparação do mesmo trecho decorrido.

Regressões de API/core cobrem itens 1, 3, 4, 5, 7, 8, 11, 12 e comparação parcial;
componentes cobrem 2, 6, 10, estados e paginação do 13. OpenAPI e tipos gerados
atualizados. Arquivos do worker/filtros/relevância/bot_settings e a seção Filtros
do BotDetail preservados. Fora de escopo: trusted_proxies/IP real, Bot.last_run_at
e /system/status. ADR-026 registra a persistência de sync e a conciliação.

Validação final no banco `ninaofertas_test2`: `227 passed, 140 warnings in 71.93s
(0:01:11)`; Ruff `All checks passed!`; dashboard lint com exit code 0,
`Test Files 18 passed (18)` e `Tests 66 passed (66)`, build `✓ built in 403ms`.
O comando obrigatório sem ajuste de TEMP foi executado; a sandbox bloqueou duas
fixtures no TEMP do Windows. A suíte inteira passou com
`--basetemp=logs/pytest-dashboard-fixes`, fora de `data/` e `assets/` para manter
o teste da allowlist de mídia. Warnings restantes são da configuração do Alembic.
Sem envio real, produção ou deploy. O histórico de sincronização começa nos
novos sucessos; despesas, que só têm data, continuam comparadas por dia.

## Nina Bot SaaS — fase S1 (2026-10-14)

Branch `feat/saas`; S1 commitada em `8ed9b00`, sem push ou deploy nesta tarefa.

- Implementado: migration 0007_tenants, backfill com UUIDs preservados, FKs de
  dono para conta, auditoria/eventos escopados, índice único de instância e
  upgrade → downgrade → upgrade testado com dados existentes.
- Implementado: autorização de platform admin, usuários restritos à conta,
  `/auth/me` com tenant, gestão de contas em `/platform`, suspensão transacional
  com pausa dos bots e bloqueio de login, refresh e acesso autenticado.
- Implementado: freio da conta escopado por tenant, com envios legados dos seus
  grupos; recado do Instagram opt-in e registro de bot/grupo. Limites seguros,
  envio multigrupo e deduplicação preservados. Settings antigos em formato plano
  preservam os mesmos filtros e ritmo após upgrade e downgrade. O worker também
  ignora contas suspensas mesmo se houver bot com status ativo no banco.
- Implementado: conexão de WhatsApp com nome de instância gerado, Evolution v2
  simulada em testes, controle de instância livre só para platform admin. Instância
  criada sem QR pronto fica gravada para permitir nova tentativa de conexão.
- Implementado: marca Nina Bot, nome da conta no menu, página Plataforma,
  confirmação de suspensão na UI, contrato OpenAPI e tipos gerados.
- Implementado: matriz de rotas derivada do app, exclusões justificadas,
  isolamento de leitura/escrita com comparação das tabelas, cobertura de
  privilégios, criação de conta e autoria de usuários da mesma conta.

Pendente operacional: revisão pelo Claude e, antes do deploy pelo dono, conferir
que os bots de produção da Nina pertencem à mesma conta e que os grupos dos
envios legados estão cadastrados. Nenhuma consulta ou alteração de produção foi
feita nesta tarefa. Cobrança, planos, backup e demais fases S2/S3 permanecem fora
do escopo. ADR-027 e ADR-028 documentam as decisões.

Validação final em `ninaofertas_test`: **324 testes backend passaram**; Ruff sem
erros. Dashboard: lint sem erros, **19 arquivos / 70 testes passaram**, build
concluído. OpenAPI conferido contra o app e tipos regenerados. A suíte usou
`--basetemp=.tmp/s1-complete -o cache_dir=.tmp/s1-cache` devido às restrições da
sandbox no TEMP e cache padrão; warnings restantes são da configuração do Alembic.
Testes de Evolution usam HTTP simulado, e os testes não enviam WhatsApp real.

### S1c — Correções da auditoria de isolamento (2026-10-14)

- Implementado (1): helper único para escopo dos envios por conta; todas as consultas
  por grupo/deduplicação e o painel da plataforma o usam. `tenant_id` obrigatório,
  freio sem runtime bloqueado, testes e produção compartilham controles por grupo
  dentro da conta. JIDs iguais entre contas não misturam linhas com bot/grupo.
- Implementado (2–3): 0007 promove só `ADMIN_EMAIL` ou o admin ativo mais antigo;
  seed garante a permissão do e-mail configurado. Admin comum não pode alterar
  acesso nem remover platform admin da mesma conta.
- Implementado (4): chaves externas de despesas e vendas únicas por conta na 0007,
  com downgrade. CSV e sync usam essa chave; linha inválida do sync é isolada em
  savepoint, pulada e registrada como warning da conta sem abortar o lote.
- Implementado (5–6): suspensão respeitada por sync automático, drenagem de comandos
  (failed / "conta suspensa") e todos os detectores de alerta. Auditoria das ações
  da plataforma e da pausa de bots pertence à conta afetada.
- Implementado (7–8): backfill de auditoria por `after.owner_id` e de eventos pelas
  entidades, sem cast inseguro de UUID; `content` malformado normalizado na 0007.
  Heartbeat aceita até 1000 bots, com regressão de 101.
- Documentado: risco aceito de existência do e-mail no login global (SAAS), constraints
  por conta (DATABASE) e ampliação do escopo no ADR-028, sem ADR novo.

Sem commit, push, migration nova ou alterações nos arquivos reservados à S1b.
`core/safety.py` e os valores do freio permanecem preservados.

Validação final em `ninaofertas_test`: **357 testes backend passaram** (198,49 s),
Ruff sem erros; dashboard lint sem erros, **19 arquivos / 70 testes passaram** e
build concluído. OpenAPI regenerado (heartbeat com `maxItems=1000`) e tipos gerados
conferidos, sem mudança de conteúdo nos tipos. A suíte usou
`--basetemp=.tmp/s1c-verified -o cache_dir=.tmp/s1c-cache`; os 215 warnings são da
configuração existente do Alembic (`path_separator`). Testes cobrem os oito itens,
upgrade/downgrade da 0007 e o comportamento anterior do freio para uma conta só.
Fixtures antigas de dedup agora usam Postgres e todas fornecem conta/runtime;
as regras e as expectativas de envio/reenvio continuam preservadas.
Não houve consulta de produção, envio real de WhatsApp ou chamada real à Evolution.

## Nina Bot SaaS — fase S1b (2026-10-14)

Implementada na cópia `ninaofertas-s1b`, branch `feat/saas-s1b`, sem commit,
push ou deploy. A cópia já continha S1 (`8ed9b00`) e o merge de regras de
cobrança (`4ffd384`), ambos preservados. Nenhum arquivo reservado à S1c,
incluindo a migration 0007, foi alterado.

1. Feito: migration 0008 (pai 0007), token AES-GCM por telefone, fingerprint e
   timestamp; resposta pública só informa presença e fingerprint. Número
   nullable até conectar; downgrade preserva telefones ainda sem número com
   marcador `pending-<UUID>`, documentado em DATABASE.md.
2. Feito: criação sem token enviado, hash string/objeto, consulta v2/v1,
   inexistente → None, QR sem base64 consultado em connect, conectado distinguido
   de erro e estado connecting suportado. A API adia a consulta adicional de QR
   para guardar o token primeiro.
3. Feito: reserva e flush com lock antes da criação externa, rollback na falha,
   recuperação de conflito no provedor, sincronização auditada por fingerprint,
   estado com preenchimento de número por ownerJid e validação de nome. Trocar
   instância limpa seu token anterior.
4. Feito: runtime decifra token sem expô-lo no repr; envio de texto/mídia usa
   token, preserva chave geral sem token e só tenta uma vez após 401. Evento
   warning com tenant; outros erros não repetem envio. Gerenciamento mantém a
   chave geral; freio, dedup e ciclo não foram alterados.
5. Feito: painel de QR, consultas de estado a cada 3 s, renovação em 30 s ou na
   expiração, fechamento automático, mensagem de indisponibilidade, selo e
   sincronização para admin, formulário com número opcional e tipos gerados.
6. Feito: testes com HTTP simulado de formatos, cifra, ausência de segredo em
   resposta/log/evento/auditoria, fallback, não repetição, recuperação, estado,
   reserva anterior à chamada externa, migration e temporizadores da UI.
   Matriz de isolamento exige 404 nas rotas novas de telefone entre contas.
7. Feito: API, DATABASE, BOT_INTEGRATION, DEPLOYMENT, SAAS e AGENTS atualizados;
   ADR-029 registra token por instância e fallback autorizado pelo dono.

Validação final no banco exclusivo `ninaofertas_test_s1b`: **385 testes backend
passaram** (5 min 21 s); `ruff check .` sem erros. A suíte inteira usou o Python
do venv da cópia principal, `TEST_DATABASE_URL` apontando exclusivamente para
esse banco e `--basetemp=.tmp/s1b-final -o cache_dir=.tmp/s1b-cache` devido às
restrições da sandbox. Warnings restantes são da configuração do Alembic.
Dashboard: lint passou, **19 arquivos / 74 testes passaram**, build concluído.
OpenAPI conferido contra o app e tipos regenerados. Não houve chamada à Evolution
real, envio de WhatsApp ou acesso a produção; sincronizar o telefone existente
da Nina fica como ação operacional após integrar e publicar pelo dono.

## Nina Bot SaaS — fase S2 (2026-10-14)

Implementada em `feat/saas`, sem commit, push ou deploy.

1. Feito: migration `0009_billing`, pai `0008_phone_instance_token`, planos,
   assinaturas e eventos com constraints e índice, seed beta, downgrade completo.
   Contas existentes não ganham contratos retroativos. Trigger protege o livro-razão.
2. Feito: módulo puro `core/billing.py` preservado. `billing_store` converte linhas
   em dataclasses e centraliza escrita sob lock, evento e MRR antes/depois.
3. Feito: catálogo de planos, criação de assinatura com cliente, listagem com
   plano/uso, PATCH auditado, histórico e métricas mensais/resumo. Todas as rotas
   cobertas pela matriz de permissão da plataforma. BRL e strings decimais.
4. Feito: indicadores, gráfico combinado de 12 meses, tabela de contas com uso,
   painel de assinatura/histórico, catálogo e formulários de planos. Tipos gerados.
   Testes de componente cobrem indicadores, churn null, interna, cancelamento e planos.
5. Feito: ADR-030, SAAS, DATABASE, API e contexto dos agentes atualizados. Gateway,
   webhooks e bloqueios por pagamento/limites ficam para S3.

Regressão adicional: o validador monetário compartilhado agora recusa NaN/infinito
com 422, evitando erro 500. Nenhuma regra do módulo puro de billing foi alterada.
Worker, freio, segurança e fluxo de envio não foram modificados.

Verificação final em `ninaofertas_test`: **407 testes backend passaram** (139,04 s),
`ruff check .` sem erros. Dashboard: lint sem erros, **19 arquivos / 77 testes
passaram**, build concluído. OpenAPI comparado ao app e tipos regenerados.
Migration coberta por upgrade/downgrade/upgrade, inclusive com evento persistido;
trigger recusa UPDATE e DELETE. Regressões cobrem recarga de contrato em sessão
reutilizada, rollback, histórico independente do contrato atual, permissões,
atualização do histórico na UI e ausência de bloqueio/pausa por cobrança ou limite.

A suíte usou `--basetemp=.tmp/s2-final -o cache_dir=.tmp/s2-cache`. Os 264 warnings
do backend são da configuração existente do Alembic (`path_separator`); Vite
avisa sobre chunk acima de 500 kB. Sem validação visual em navegador, acesso a
produção, chamada à Evolution real, envio WhatsApp, commit, push ou deploy.
