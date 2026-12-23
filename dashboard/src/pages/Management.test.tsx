import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import type { ReactNode } from 'react'
import { afterEach, expect, it, vi } from 'vitest'
import type { User } from '../api/client'
import type { Bot, Group, MirrorSourceOption, Phone } from '../api/management'
import { AuthContext, type AuthContextValue } from '../auth/AuthContext'
import { ToastProvider } from '../components/Toast'
import { BotDetail } from './BotDetail'
import { Bots } from './Bots'
import { Logs } from './Logs'
import { PhonesGroups } from './PhonesGroups'

const admin: User = { tenant: { id: 'tenant-1', name: 'Opera\u00e7\u00e3o Nina', is_internal: true }, is_platform_admin: true, id: 'user-1', email: 'admin@nina.test', name: 'Admin', role: 'admin', is_active: true, last_login_at: null, created_at: '2026-09-23T10:00:00Z' }
const bot: Bot = { is_test: false, archived_at: null, test_source_bot_id: null,
  id: 'bot-1', name: 'Bot Casa', slug: 'bot-casa', niche_id: null, phone_id: 'phone-1', status: 'paused', group_ids: ['group-1'], account_ids: [], message_template: null,
  settings: { schema_version: 1, filters: { preco_minimo: 20, preco_maximo: 5000, desconto_minimo: 15, espelho_filtra_preco: false, nota_minima: 0, max_vendas: 20, origem_produtos: 'novidades', min_vendas: 100, comissao_minima_reais: 0, prioridade_loja: 'alternar', publico_alvo: '', classificador_publico: 'jev', relevancia_minima: 0.6, max_idade_oferta_horas: 0, uma_loja_por_ciclo: false, ml_ignora_desconto_e_vendas: false, ml_categoria_dispensa_nicho: false }, pacing: { max_ofertas_por_ciclo: 1, intervalo_minutos_entre_ofertas: 5, max_ofertas_por_rajada: 3, janela_rajada_minutos: 15, pausa_entre_rajadas_minutos: 35, max_ofertas_por_hora: 6, max_ofertas_por_dia: 80, max_ofertas_globais_por_hora: 8, max_ofertas_globais_por_dia: 90, dedup_horas_produto: 24 },   content: { recado_instagram: false, aceitar_cupons: true, aceitar_campanhas: false, cupom_venda_indireta: true, max_cupons_por_dia: 2, intervalo_cupom_minutos: 90, cupons_meli: [], produtos_meli: [], baseline_ciclos: 5, cartao_so_foto: false }, schedule: { check_interval: 60, quiet_hours: { start: '23:00', end: '07:00' } } },
  last_run_at: null, last_success_at: null, created_at: '2026-09-23T10:00:00Z', updated_at: '2026-09-23T10:00:00Z',
}
const phone: Phone = { has_instance_token: false, instance_token_fingerprint: null, role: 'send', mirror_sources: [], id: 'phone-1', label: 'Principal', number: '5511999999999', evolution_instance: 'nina', status: 'connected', last_seen_at: null, created_at: '2026-09-23T10:00:00Z' }
const group: Group = { id: 'group-1', phone_id: 'phone-1', whatsapp_id: '123@g.us', name: 'Promoções', participants: 100, is_announce: true, bot_is_admin: false, status: 'active', discovered_at: null, last_synced_at: null, warning: 'Grupo somente-admins e o bot não é admin: mensagens não serão entregues' }

const nicheCatalog = [
  { id: 'casa', nome: 'Casa & Cozinha', palavras: ['panela', 'geladeira', 'mesa!'] },
  { id: 'pet', nome: 'Pet', palavras: ['pet!', 'ração'] },
]

function json(value: unknown, status = 200) { return new Response(JSON.stringify(value), { status, headers: { 'Content-Type': 'application/json' } }) }

function Providers({ children }: { children: ReactNode }) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  const auth: AuthContextValue = { user: admin, status: 'authenticated', login: vi.fn(), logout: vi.fn() }
  return <QueryClientProvider client={queryClient}><ToastProvider><AuthContext.Provider value={auth}>{children}</AuthContext.Provider></ToastProvider></QueryClientProvider>
}

let mirrorSources: MirrorSourceOption[] = []

afterEach(() => { mirrorSources = []; vi.useRealTimers(); vi.restoreAllMocks(); vi.unstubAllGlobals() })

it.each([10000, 60000])('renova QR automaticamente e fecha ao conectar (validade %i ms)', async (validity) => {
  vi.useFakeTimers()
  let connected = false, statusCalls = 0, qrCalls = 0
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (path === '/api/phones') return json({ items: [{ ...phone, status: connected ? 'connected' : 'connecting' }] })
    if (path.endsWith('/instance')) return json({ qrcode_base64: 'PRIMEIRO', expires_at: new Date(Date.now() + validity).toISOString() })
    if (path.endsWith('/status')) { statusCalls++; return json({ ...phone, status: connected ? 'connected' : 'connecting' }) }
    if (path.endsWith('/qrcode')) { qrCalls++; return json({ qrcode_base64: 'NOVO', expires_at: new Date(Date.now() + 60000).toISOString() }) }
    return json({ items: [] })
  }))
  render(<Providers><MemoryRouter><PhonesGroups /></MemoryRouter></Providers>)
  await act(async () => { await vi.advanceTimersByTimeAsync(10) })
  fireEvent.click(screen.getByRole('button', { name: 'Conectar WhatsApp' }))
  await act(async () => { await vi.advanceTimersByTimeAsync(10) })
  expect(screen.getByRole('img', { name: 'QR code de Principal' })).toHaveAttribute('src', 'data:image/png;base64,PRIMEIRO')
  // Deixe as respostas HTTP e notificações da query terminar em cada avanço.
  for (let elapsed = 0; elapsed < Math.min(validity, 30000) + 1000; elapsed += 1000) {
    await act(async () => { await vi.advanceTimersByTimeAsync(1000) })
  }
  expect(qrCalls).toBe(1)
  expect(statusCalls).toBeGreaterThanOrEqual(3)
  expect(screen.getByRole('img', { name: 'QR code de Principal' })).toHaveAttribute('src', 'data:image/png;base64,NOVO')
  connected = true
  await act(async () => { await vi.advanceTimersByTimeAsync(4000) })
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  const stopped = statusCalls
  await act(async () => { await vi.advanceTimersByTimeAsync(30000) })
  expect(statusCalls).toBe(stopped)
})

it('sincroniza token ausente e atualiza seu selo', async () => {
  let synced = false
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (path.endsWith('/token/sync')) { synced = true; return json({ ...phone, has_instance_token: true }) }
    if (path === '/api/phones') return json({ items: [{ ...phone, has_instance_token: synced }] })
    return json({ items: [] })
  }))
  render(<Providers><MemoryRouter><PhonesGroups /></MemoryRouter></Providers>)
  await userEvent.setup().click(await screen.findByRole('button', { name: 'Sincronizar token' }))
  await waitFor(() => expect(screen.queryByRole('button', { name: 'Sincronizar token' })).not.toBeInTheDocument())
  expect(screen.queryByText('Sem token')).not.toBeInTheDocument()
})

it('explica indisponibilidade do servidor ao conectar', async () => {
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (path.endsWith('/instance')) return json({ error: { code: 'SERVICE_UNAVAILABLE', message: 'evolution-api indisponível' } }, 503)
    if (path === '/api/phones') return json({ items: [{ ...phone, status: 'disconnected' }] })
    return json({ items: [] })
  }))
  render(<Providers><MemoryRouter><PhonesGroups /></MemoryRouter></Providers>)
  await userEvent.setup().click(await screen.findByRole('button', { name: 'Conectar WhatsApp' }))
  expect(await screen.findByText('Servidor do WhatsApp indisponível, tente de novo')).toBeInTheDocument()
})

it('mostra e pagina o histórico de execuções nos logs filtrados pelo bot', async () => {
  const urls: URL[] = []
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const url = new URL(request.url); urls.push(url)
    if (url.pathname === '/api/bots') return json({ items: [bot], total: 1, page: 1, page_size: 200 })
    if (url.pathname.endsWith('/runs')) {
      const page = Number(url.searchParams.get('page'))
      return json({ items: [{ id: page, started_at: '2026-10-13T12:00:00Z', kind: `Execução ${page}`, status: 'success', offers_found: 1, offers_sent: 1 }], total: 26, page, page_size: 25 })
    }
    return json({ items: [], total: 0, page: 1, page_size: 25 })
  }))
  render(<Providers><MemoryRouter initialEntries={['/logs?bot=bot-1']}><Logs /></MemoryRouter></Providers>)
  expect(await screen.findByText('Execução 1')).toBeInTheDocument()
  expect(urls.some((url) => url.pathname === '/api/events' && url.searchParams.get('bot_id') === 'bot-1')).toBe(true)
  const runs = within(screen.getByRole('heading', { name: 'Histórico de execuções' }).closest('section')!)
  await userEvent.setup().click(runs.getByRole('button', { name: 'Próxima' }))
  expect(await screen.findByText('Execução 2')).toBeInTheDocument()
  expect(runs.getByRole('button', { name: 'Próxima' })).toBeDisabled()
  expect(urls.filter(url => url.pathname.endsWith('/runs')).at(-1)?.searchParams.get('page')).toBe('2')
})

it('logs sem bot escolhido não mostram histórico de execuções', async () => {
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (path === '/api/bots') return json({ items: [bot], total: 1, page: 1, page_size: 200 })
    return json({ items: [], total: 0, page: 1, page_size: 25 })
  }))
  render(<Providers><MemoryRouter initialEntries={['/logs']}><Logs /></MemoryRouter></Providers>)
  expect(await screen.findByRole('heading', { name: 'Logs técnicos' })).toBeInTheDocument()
  expect(screen.queryByRole('heading', { name: 'Histórico de execuções' })).not.toBeInTheDocument()
})

it('ficha do bot leva aos logs do bot e a lista tem a engrenagem de configurar', async () => {
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (path === '/api/bots/bot-1') return json(bot)
    if (path === '/api/bots') return json({ items: [bot], total: 1, page: 1, page_size: 100 })
    if (path === '/api/niches' || path === '/api/phones/mirror-sources') return json([])
    if (path === '/api/niches/catalog') return json(nicheCatalog)
    if (path.endsWith('/health')) return json({ status: 'ok', message: 'Funcionando' })
    return json({ items: [] })
  }))
  const { unmount } = render(<Providers><MemoryRouter initialEntries={['/bots/bot-1']}><Routes><Route path="/bots/:id" element={<BotDetail />} /></Routes></MemoryRouter></Providers>)
  expect(await screen.findByRole('link', { name: 'Logs' })).toHaveAttribute('href', '/logs?bot=bot-1')
  expect(screen.getByRole('link', { name: 'Esteira' })).toHaveAttribute('href', '/esteira?bot=bot-1')
  expect(screen.queryByRole('heading', { name: 'Histórico de execuções' })).not.toBeInTheDocument()
  unmount()
  render(<Providers><MemoryRouter><Bots /></MemoryRouter></Providers>)
  expect(await screen.findByRole('link', { name: 'Configurar Bot Casa' })).toHaveAttribute('href', '/bots/bot-1')
})

it('mostra o aviso de grupo somente-admins', async () => {
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (path === '/api/phones') return json({ items: [phone], total: 1, page: 1, page_size: 100 })
    if (path === '/api/groups') return json({ items: [group], total: 1, page: 1, page_size: 200 })
    return json({ items: [bot], total: 1, page: 1, page_size: 200 })
  }))
  render(<Providers><MemoryRouter><PhonesGroups /></MemoryRouter></Providers>)
  expect(await screen.findByText(/mensagens não serão entregues/)).toBeInTheDocument()
})

it('cadastra por convite e atualiza a lista', async () => {
  const user = userEvent.setup()
  let added = false
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (path === '/api/groups/from-invite') {
      expect(await request.json()).toEqual({ phone_id: phone.id, invite_link: 'https://chat.whatsapp.com/AbCdEfGhIjKlMnOpQrStUv' })
      added = true
      return json({ ...group, warning: null }, 201)
    }
    if (path === '/api/phones') return json({ items: [phone] })
    if (path === '/api/groups') return json({ items: added ? [{ ...group, warning: null }] : [] })
    return json({ items: [] })
  }))
  render(<Providers><MemoryRouter><PhonesGroups /></MemoryRouter></Providers>)
  await user.type(await screen.findByLabelText('Link de convite do grupo'), 'https://chat.whatsapp.com/AbCdEfGhIjKlMnOpQrStUv')
  await user.click(screen.getByRole('button', { name: 'Adicionar' }))
  expect(await screen.findByText('Grupo cadastrado.')).toBeInTheDocument()
  expect(await screen.findByText('Promoções')).toBeInTheDocument()
})

it('mostra a mensagem da API ao recusar convite', async () => {
  const user = userEvent.setup()
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (path === '/api/groups/from-invite') return json({ error: { code: 'VALIDATION_ERROR', message: 'Convite inválido ou expirado' } }, 422)
    if (path === '/api/phones') return json({ items: [phone] })
    return json({ items: [] })
  }))
  render(<Providers><MemoryRouter><PhonesGroups /></MemoryRouter></Providers>)
  await user.type(await screen.findByLabelText('Link de convite do grupo'), 'inválido')
  await user.click(screen.getByRole('button', { name: 'Adicionar' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Convite inválido ou expirado')
})

function Destination() { return <span>{useLocation().pathname}</span> }

it('nichos são botões do catálogo; sem nenhum marcado avisa da lista padrão', async () => {
  const user = userEvent.setup()
  let saved: unknown
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (request.method === 'PATCH') { saved = await request.json(); return json(bot) }
    if (path === '/api/bots/bot-1') return json(bot)
    if (path === '/api/niches') return json([])
    if (path === '/api/niches/catalog') return json(nicheCatalog)
    if (path === '/api/phones/mirror-sources') return json(mirrorSources)
    if (path === '/api/phones') return json({ items: [phone] })
    if (path === '/api/groups') return json({ items: [group] })
    if (path === '/api/accounts' || path.endsWith('/runs') || path.endsWith('/config-backups')) return json({ items: [] })
    return json({ status: 'ok', message: 'Funcionando', credential_issues: [], group_issues: [] })
  }))
  render(<Providers><MemoryRouter initialEntries={['/bots/bot-1']}><Routes><Route path="/bots/:id" element={<BotDetail />} /></Routes></MemoryRouter></Providers>)
  const casa = await screen.findByRole('button', { name: 'Casa & Cozinha' })
  expect(casa).toHaveAttribute('aria-pressed', 'false')
  expect(screen.getByText(/Nenhum nicho marcado: o bot usa a lista padrão/)).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Pet' }))
  expect(screen.getByRole('button', { name: 'Pet' })).toHaveAttribute('aria-pressed', 'true')
  expect(screen.queryByText(/Nenhum nicho marcado/)).not.toBeInTheDocument()
  await user.click(screen.getByText('Ver as palavras dos nichos marcados'))
  expect(screen.getByText(/pet!, ração/)).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Salvar alterações' }))
  expect(await screen.findByText('Bot salvo.')).toBeInTheDocument()
  expect(saved).toMatchObject({ settings: { filters: { nichos: ['pet'] } } })
})

it('preço e desconto no espelho começam desligados e ligam com aviso do que sai', async () => {
  const user = userEvent.setup()
  let saved: unknown
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (request.method === 'PATCH') { saved = await request.json(); return json(bot) }
    if (path === '/api/bots/bot-1') return json(bot)
    if (path === '/api/niches') return json([])
    if (path === '/api/niches/catalog') return json(nicheCatalog)
    if (path === '/api/phones/mirror-sources') return json(mirrorSources)
    if (path === '/api/phones') return json({ items: [phone] })
    if (path === '/api/groups') return json({ items: [group] })
    if (path === '/api/accounts' || path.endsWith('/runs') || path.endsWith('/config-backups')) return json({ items: [] })
    return json({ status: 'ok', message: 'Funcionando', credential_issues: [], group_issues: [] })
  }))
  render(<Providers><MemoryRouter initialEntries={['/bots/bot-1']}><Routes><Route path="/bots/:id" element={<BotDetail />} /></Routes></MemoryRouter></Providers>)
  const chave = await screen.findByRole('checkbox', { name: 'Filtrar preço e desconto também no espelho' })
  expect(chave).not.toBeChecked()
  expect(screen.getByText(/valem só para a busca automática/)).toBeInTheDocument()
  await user.click(chave)
  expect(screen.getByText(/Frete e cashback não contam como preço/)).toBeInTheDocument()
  await user.clear(screen.getByLabelText('Desconto mínimo (%)'))
  await user.type(screen.getByLabelText('Desconto mínimo (%)'), '30')
  await user.click(screen.getByRole('button', { name: 'Salvar alterações' }))
  expect(await screen.findByText('Bot salvo.')).toBeInTheDocument()
  expect(saved).toMatchObject({ settings: { filters: { espelho_filtra_preco: true, desconto_minimo: 30 } } })
})

it('liga grupo de origem a um nicho marcado, define nota mínima e resume na frase do topo', async () => {
  const user = userEvent.setup()
  let saved: unknown
  mirrorSources = [{ name: 'Promo Casinha', phone_id: 'phone-2', phone_label: 'Escuta 1' }]
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (request.method === 'PATCH') { saved = await request.json(); return json(bot) }
    if (path === '/api/bots/bot-1') return json(bot)
    if (path === '/api/niches') return json([])
    if (path === '/api/niches/catalog') return json(nicheCatalog)
    if (path === '/api/phones/mirror-sources') return json(mirrorSources)
    if (path === '/api/phones') return json({ items: [phone] })
    if (path === '/api/groups') return json({ items: [group] })
    if (path === '/api/accounts' || path.endsWith('/runs') || path.endsWith('/config-backups')) return json({ items: [] })
    return json({ status: 'ok', message: 'Funcionando', credential_issues: [], group_issues: [] })
  }))
  render(<Providers><MemoryRouter initialEntries={['/bots/bot-1']}><Routes><Route path="/bots/:id" element={<BotDetail />} /></Routes></MemoryRouter></Providers>)
  expect(await screen.findByText(/Marque nichos em “O que passa”/)).toBeInTheDocument()
  expect(screen.getByText('Lista padrão de casa e beleza · até 6 por hora e 80 por dia')).toBeInTheDocument()
  await user.click(await screen.findByRole('button', { name: 'Casa & Cozinha' }))
  await user.selectOptions(screen.getByRole('combobox', { name: 'Promo Casinha' }), 'casa')
  await user.clear(screen.getByLabelText(/^Nota mínima/))
  await user.type(screen.getByLabelText(/^Nota mínima/), '60')
  expect(screen.getByText('Casa & Cozinha · nota mínima 60 · até 6 por hora e 80 por dia')).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Salvar alterações' }))
  expect(await screen.findByText('Bot salvo.')).toBeInTheDocument()
  expect(saved).toMatchObject({ settings: { filters: { nichos: ['casa'], nota_minima: 60 }, mirror: { nicho_por_fonte: { 'Promo Casinha': 'casa' } } } })
})

it('configura origem e vendas mínimas sem alterar o padrão dos bots existentes', async () => {
  const user = userEvent.setup()
  let saved: unknown
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (request.method === 'PATCH') { saved = await request.json(); return json(bot) }
    if (path === '/api/bots/bot-1') return json(bot)
    if (path === '/api/niches') return json([])
    if (path === '/api/niches/catalog') return json(nicheCatalog)
    if (path === '/api/phones/mirror-sources') return json(mirrorSources)
    if (path === '/api/phones') return json({ items: [phone] })
    if (path === '/api/groups') return json({ items: [group] })
    if (path === '/api/accounts' || path.endsWith('/runs') || path.endsWith('/config-backups')) return json({ items: [] })
    return json({ status: 'ok', message: 'Funcionando', credential_issues: [], group_issues: [] })
  }))
  render(<Providers><MemoryRouter initialEntries={['/bots/bot-1']}><Routes><Route path="/bots/:id" element={<BotDetail />} /></Routes></MemoryRouter></Providers>)
  const origin = await screen.findByRole('combobox', { name: /^Origem dos produtos/ })
  expect(origin).toHaveValue('novidades')
  expect(screen.queryByLabelText('Vendas mínimas (Shopee)')).not.toBeInTheDocument()
  await user.selectOptions(origin, 'mais_vendidos')
  const minimum = screen.getByLabelText('Vendas mínimas (Shopee)')
  expect(minimum).toHaveValue(100)
  expect(screen.getByText('Não se aplica aos mais vendidos.')).toBeInTheDocument()
  await user.clear(minimum)
  await user.type(minimum, '250')
  await user.selectOptions(origin, 'ambos')
  await user.click(screen.getByRole('button', { name: 'Salvar alterações' }))
  expect(await screen.findByText('Bot salvo.')).toBeInTheDocument()
  expect(saved).toMatchObject({ settings: { filters: { origem_produtos: 'ambos', min_vendas: 250 } } })
})

it('prioriza o Mercado Livre e grava a loja na frente sem mudar o revezamento padrão', async () => {
  const user = userEvent.setup()
  let saved: unknown
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (request.method === 'PATCH') { saved = await request.json(); return json(bot) }
    if (path === '/api/bots/bot-1') return json(bot)
    if (path === '/api/niches') return json([])
    if (path === '/api/niches/catalog') return json(nicheCatalog)
    if (path === '/api/phones/mirror-sources') return json(mirrorSources)
    if (path === '/api/phones') return json({ items: [phone] })
    if (path === '/api/groups') return json({ items: [group] })
    if (path === '/api/accounts' || path.endsWith('/runs') || path.endsWith('/config-backups')) return json({ items: [] })
    return json({ status: 'ok', message: 'Funcionando', credential_issues: [], group_issues: [] })
  }))
  render(<Providers><MemoryRouter initialEntries={['/bots/bot-1']}><Routes><Route path="/bots/:id" element={<BotDetail />} /></Routes></MemoryRouter></Providers>)
  const priority = await screen.findByRole('combobox', { name: /^Prioridade da loja/ })
  expect(priority).toHaveValue('alternar')
  await user.selectOptions(priority, 'mercado_livre')
  await user.click(screen.getByRole('button', { name: 'Salvar alterações' }))
  expect(await screen.findByText('Bot salvo.')).toBeInTheDocument()
  expect(saved).toMatchObject({ settings: { filters: { prioridade_loja: 'mercado_livre' } } })
})

it('coloca a Amazon na frente quando a prioridade da loja é Amazon', async () => {
  const user = userEvent.setup()
  let saved: unknown
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (request.method === 'PATCH') { saved = await request.json(); return json(bot) }
    if (path === '/api/bots/bot-1') return json(bot)
    if (path === '/api/niches') return json([])
    if (path === '/api/niches/catalog') return json(nicheCatalog)
    if (path === '/api/phones/mirror-sources') return json(mirrorSources)
    if (path === '/api/phones') return json({ items: [phone] })
    if (path === '/api/groups') return json({ items: [group] })
    if (path === '/api/accounts' || path.endsWith('/runs') || path.endsWith('/config-backups')) return json({ items: [] })
    return json({ status: 'ok', message: 'Funcionando', credential_issues: [], group_issues: [] })
  }))
  render(<Providers><MemoryRouter initialEntries={['/bots/bot-1']}><Routes><Route path="/bots/:id" element={<BotDetail />} /></Routes></MemoryRouter></Providers>)
  const priority = await screen.findByRole('combobox', { name: /^Prioridade da loja/ })
  expect(screen.getByRole('option', { name: 'Amazon' })).toBeInTheDocument()
  await user.selectOptions(priority, 'amazon')
  await user.click(screen.getByRole('button', { name: 'Salvar alterações' }))
  expect(await screen.findByText('Bot salvo.')).toBeInTheDocument()
  expect(saved).toMatchObject({ settings: { filters: { prioridade_loja: 'amazon' } } })
})

const shopee = { id: 'acc-shopee', label: 'Shopee Nina', platform: { id: 1, slug: 'shopee', name: 'Shopee' } }
const meli = { id: 'acc-meli', label: 'ML Nina', platform: { id: 2, slug: 'mercadolivre', name: 'Mercado Livre' } }

function stubBotDetail(botValue: Bot, onSave: (body: unknown) => void, accounts: unknown[] = []) {
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (request.method === 'PATCH') { onSave(await request.json()); return json(botValue) }
    if (request.method === 'PUT') return json({ ...botValue })
    if (path === '/api/bots/bot-1') return json(botValue)
    if (path === '/api/niches') return json([])
    if (path === '/api/niches/catalog') return json(nicheCatalog)
    if (path === '/api/phones/mirror-sources') return json(mirrorSources)
    if (path === '/api/phones') return json({ items: [phone] })
    if (path === '/api/groups') return json({ items: [group] })
    if (path === '/api/accounts') return json({ items: accounts })
    if (path.endsWith('/config-backups')) return json({ items: [] })
    return json({ status: 'ok', message: 'Funcionando', credential_issues: [], group_issues: [] })
  }))
}

it('salvar preserva cupons, fila e termos do ML que saíram da tela', async () => {
  const user = userEvent.setup()
  let saved: unknown
  const cupom = { url: 'https://meli.la/abc', titulo: '30% OFF', codigo: 'HOJE' }
  const produto = { url: 'https://www.mercadolivre.com.br/p/MLB1', titulo: 'Panela', preco: 89.9 }
  const botMeli = { ...bot, settings: { ...bot.settings, filters: { ...bot.settings.filters, termos_busca: ['panela antiaderente'], categorias_meli: ['MLB1574'] }, content: { ...bot.settings.content, cupons_meli: [cupom], produtos_meli: [produto] } } } as Bot
  stubBotDetail(botMeli, (body) => { saved = body })
  render(<Providers><MemoryRouter initialEntries={['/bots/bot-1']}><Routes><Route path="/bots/:id" element={<BotDetail />} /></Routes></MemoryRouter></Providers>)
  await screen.findByRole('heading', { name: 'Bot Casa' })
  expect(screen.queryByText(/Links de cupom/i)).not.toBeInTheDocument()
  expect(screen.queryByText(/Fila de produtos/i)).not.toBeInTheDocument()
  expect(screen.queryByText(/Termos de busca/i)).not.toBeInTheDocument()
  expect(screen.queryByText(/Categorias Mercado Livre/i)).not.toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Salvar alterações' }))
  expect(await screen.findByText('Bot salvo.')).toBeInTheDocument()
  expect(saved).toMatchObject({ settings: { filters: { termos_busca: ['panela antiaderente'], categorias_meli: ['MLB1574'] }, content: { cupons_meli: [cupom], produtos_meli: [produto] } } })
})

it('palavras viram chips com Enter e saem com Backspace', async () => {
  const user = userEvent.setup()
  let saved: unknown
  stubBotDetail(bot, (body) => { saved = body })
  render(<Providers><MemoryRouter initialEntries={['/bots/bot-1']}><Routes><Route path="/bots/:id" element={<BotDetail />} /></Routes></MemoryRouter></Providers>)
  const input = await screen.findByRole('textbox', { name: 'Bloquear produtos' })
  await user.type(input, 'geladeira{Enter}fogão,pneu{Enter}')
  expect(screen.getByRole('button', { name: 'Remover geladeira' })).toBeInTheDocument()
  await user.type(input, '{Backspace}')
  expect(screen.queryByRole('button', { name: 'Remover pneu' })).not.toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Salvar alterações' }))
  expect(await screen.findByText('Bot salvo.')).toBeInTheDocument()
  expect(saved).toMatchObject({ settings: { filters: { bloquear_produtos: ['geladeira', 'fogão'] } } })
})

it('lojas são botões das contas do bot; todas ligadas grava lista vazia', async () => {
  const user = userEvent.setup()
  const saves: unknown[] = []
  stubBotDetail({ ...bot, account_ids: ['acc-shopee', 'acc-meli'] }, (body) => { saves.push(body) }, [shopee, meli])
  render(<Providers><MemoryRouter initialEntries={['/bots/bot-1']}><Routes><Route path="/bots/:id" element={<BotDetail />} /></Routes></MemoryRouter></Providers>)
  const shopeeToggle = await screen.findByRole('button', { name: 'Shopee', pressed: true })
  expect(screen.getByRole('button', { name: 'Mercado Livre', pressed: true })).toBeInTheDocument()
  await user.click(shopeeToggle)
  expect(screen.getByRole('button', { name: 'Shopee', pressed: false })).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Mercado Livre' }))
  expect(screen.getByRole('button', { name: 'Mercado Livre', pressed: true })).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Salvar alterações' }))
  expect(await screen.findByText('Bot salvo.')).toBeInTheDocument()
  expect(saves.at(-1)).toMatchObject({ settings: { filters: { lojas: ['Mercado Livre'] } } })
  await user.click(screen.getByRole('button', { name: 'Shopee' }))
  await user.click(screen.getByRole('button', { name: 'Salvar alterações' }))
  await waitFor(() => expect(saves).toHaveLength(2))
  expect(saves.at(-1)).toMatchObject({ settings: { filters: { lojas: [] } } })
})

it('contas de afiliado são lista selecionável com busca e contador', async () => {
  const user = userEvent.setup()
  const many = Array.from({ length: 7 }, (_, index) => ({ ...shopee, id: `acc-${index}`, label: `Conta ${index}` }))
  stubBotDetail({ ...bot, account_ids: ['acc-1'] }, () => {}, many)
  render(<Providers><MemoryRouter initialEntries={['/bots/bot-1']}><Routes><Route path="/bots/:id" element={<BotDetail />} /></Routes></MemoryRouter></Providers>)
  const list = within(await screen.findByRole('group', { name: 'Contas de afiliado' }))
  expect(await list.findByText('1 de 7')).toBeInTheDocument()
  await user.type(list.getByRole('textbox', { name: 'Buscar em Contas de afiliado' }), 'conta 3')
  expect(list.getAllByRole('checkbox')).toHaveLength(1)
  await user.click(list.getByRole('checkbox'))
  expect(list.getByText('2 de 7')).toBeInTheDocument()
})

it('permite ligar envio de cupons e alterar o intervalo', async () => {
  const user = userEvent.setup()
  let saved: unknown
  const botOff = {
    ...bot,
    settings: {
      ...bot.settings,
      content: { ...bot.settings.content, aceitar_cupons: false, intervalo_cupom_minutos: 90 },
    },
  }
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (request.method === 'PATCH') { saved = await request.json(); return json(botOff) }
    if (path === '/api/bots/bot-1') return json(botOff)
    if (path === '/api/niches') return json([])
    if (path === '/api/niches/catalog') return json(nicheCatalog)
    if (path === '/api/phones/mirror-sources') return json(mirrorSources)
    if (path === '/api/phones') return json({ items: [phone] })
    if (path === '/api/groups') return json({ items: [group] })
    if (path === '/api/accounts' || path.endsWith('/runs') || path.endsWith('/config-backups')) return json({ items: [] })
    return json({ status: 'ok', message: 'Funcionando', credential_issues: [], group_issues: [] })
  }))
  render(<Providers><MemoryRouter initialEntries={['/bots/bot-1']}><Routes><Route path="/bots/:id" element={<BotDetail />} /></Routes></MemoryRouter></Providers>)
  const enviar = await screen.findByRole('checkbox', { name: /Enviar cupons/ })
  expect(enviar).not.toBeChecked()
  const intervalo = screen.getByLabelText(/Intervalo entre cupons/i)
  expect(intervalo).toBeDisabled()
  await user.click(enviar)
  expect(intervalo).not.toBeDisabled()
  await user.clear(intervalo)
  await user.type(intervalo, '60')
  await user.click(screen.getByRole('button', { name: 'Salvar alterações' }))
  expect(await screen.findByText('Bot salvo.')).toBeInTheDocument()
  expect(saved).toMatchObject({
    settings: { content: { aceitar_cupons: true, intervalo_cupom_minutos: 60 } },
  })
})

it('configura público e relevância, exibindo o limiar somente com público preenchido', async () => {
  const user = userEvent.setup()
  let saved: unknown
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (request.method === 'PATCH') { saved = await request.json(); return json(bot) }
    if (path === '/api/bots/bot-1') return json(bot)
    if (path === '/api/niches') return json([])
    if (path === '/api/niches/catalog') return json(nicheCatalog)
    if (path === '/api/phones/mirror-sources') return json(mirrorSources)
    if (path === '/api/phones') return json({ items: [phone] })
    if (path === '/api/groups') return json({ items: [group] })
    if (path === '/api/accounts' || path.endsWith('/runs') || path.endsWith('/config-backups')) return json({ items: [] })
    return json({ status: 'ok', message: 'Funcionando', credential_issues: [], group_issues: [] })
  }))
  render(<Providers><MemoryRouter initialEntries={['/bots/bot-1']}><Routes><Route path="/bots/:id" element={<BotDetail />} /></Routes></MemoryRouter></Providers>)
  const audience = await screen.findByRole('textbox', { name: /^Público do grupo/ })
  expect(audience).toHaveValue('')
  expect(audience).toHaveAttribute('maxlength', '500')
  expect(screen.queryByLabelText('Classificador')).not.toBeInTheDocument()
  expect(screen.queryByLabelText('Relevância mínima')).not.toBeInTheDocument()
  await user.type(audience, 'mulheres adultas')
  const classifier = screen.getByRole('combobox', { name: 'Classificador' })
  expect(classifier).toHaveValue('jev')
  await user.selectOptions(classifier, 'haiku')
  const minimum = screen.getByLabelText('Relevância mínima')
  expect(minimum).toHaveValue(0.6)
  expect(minimum).toHaveAttribute('min', '0')
  expect(minimum).toHaveAttribute('max', '1')
  expect(minimum).toHaveAttribute('step', '0.05')
  await user.clear(minimum)
  await user.type(minimum, '0.75')
  await user.click(screen.getByRole('button', { name: 'Salvar alterações' }))
  expect(await screen.findByText('Bot salvo.')).toBeInTheDocument()
  expect(saved).toMatchObject({ settings: { filters: { publico_alvo: 'mulheres adultas', classificador_publico: 'haiku', relevancia_minima: 0.75 } } })
  await user.clear(audience)
  expect(screen.queryByLabelText('Classificador')).not.toBeInTheDocument()
  expect(screen.queryByLabelText('Relevância mínima')).not.toBeInTheDocument()
})

it('navega para a cópia ao duplicar bot', async () => {
  const copy = { ...bot, id: 'bot-copy', name: 'Bot Casa (cópia)', status: 'paused' as const }
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (request.method === 'POST' && path.endsWith('/duplicate')) return json(copy, 201)
    if (path.endsWith('/health')) return json({ status: 'ok', message: 'Funcionando', last_run_status: null, last_run_at: null, credential_issues: [], group_issues: [] })
    if (path === '/api/niches') return json([])
    if (path === '/api/niches/catalog') return json(nicheCatalog)
    if (path === '/api/phones/mirror-sources') return json(mirrorSources)
    if (path === '/api/phones') return json({ items: [phone], total: 1, page: 1, page_size: 100 })
    return json({ items: [bot], total: 1, page: 1, page_size: 100 })
  }))
  render(<Providers><MemoryRouter initialEntries={['/bots']}><Routes><Route path="/bots" element={<Bots />} /><Route path="/bots/:id" element={<Destination />} /></Routes></MemoryRouter></Providers>)
  const user = userEvent.setup()
  await user.click(await screen.findByRole('button', { name: 'Mais ações de Bot Casa' }))
  await user.click(await screen.findByRole('menuitem', { name: 'Duplicar' }))
  expect(await screen.findByText('/bots/bot-copy')).toBeInTheDocument()
})

it('mantém o erro 422 de risco de ban junto ao campo de ritmo', async () => {
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (request.method === 'PATCH') return json({ error: { message: 'Este ritmo aumenta o risco de banimento do número', fields: { 'settings.pacing.max_ofertas_por_hora': 'acima do limite seguro' } } }, 422)
    if (path === '/api/bots/bot-1') return json(bot)
    if (path === '/api/niches') return json([])
    if (path === '/api/niches/catalog') return json(nicheCatalog)
    if (path === '/api/phones/mirror-sources') return json(mirrorSources)
    if (path === '/api/phones') return json({ items: [phone], total: 1, page: 1, page_size: 100 })
    if (path === '/api/groups') return json({ items: [group], total: 1, page: 1, page_size: 200 })
    if (path === '/api/accounts') return json({ items: [], total: 0, page: 1, page_size: 200 })
    if (path.endsWith('/config-backups')) return json({ items: [], total: 0, page: 1, page_size: 200 })
    if (path.endsWith('/runs')) return json({ items: [], total: 0, page: 1, page_size: 25 })
    return json({ status: 'ok', message: 'Funcionando', last_run_status: null, last_run_at: null, credential_issues: [], group_issues: [] })
  }))
  render(<Providers><MemoryRouter initialEntries={['/bots/bot-1']}><Routes><Route path="/bots/:id" element={<BotDetail />} /></Routes></MemoryRouter></Providers>)
  await userEvent.setup().click(await screen.findByRole('button', { name: 'Salvar alterações' }))
  const warning = await screen.findByRole('alert')
  expect(warning).toHaveTextContent('Risco para o número')
  expect(warning).toHaveTextContent('risco de banimento')
  expect(screen.getByText('acima do limite seguro')).toBeInTheDocument()
})

it('marca um canal de origem só deste bot', async () => {
  mirrorSources = [
    { name: 'MELHORES OFERTAS', phone_id: 'phone-2', phone_label: 'Escuta 1' },
    { name: 'Tech do Dia', phone_id: 'phone-2', phone_label: 'Escuta 1' },
    { name: 'tech do dia', phone_id: 'phone-3', phone_label: 'Escuta 2' },
  ]
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    if (path === '/api/bots/bot-1') return json(bot)
    if (path === '/api/niches') return json([])
    if (path === '/api/niches/catalog') return json(nicheCatalog)
    if (path === '/api/phones/mirror-sources') return json(mirrorSources)
    if (path.endsWith('/runs')) return json({ items: [], total: 0, page: 1, page_size: 25 })
    if (path.endsWith('/health')) return json({ status: 'ok', message: 'Funcionando' })
    return json({ items: [] })
  }))
  render(<Providers><MemoryRouter initialEntries={['/bots/bot-1']}><Routes><Route path="/bots/:id" element={<BotDetail />} /></Routes></MemoryRouter></Providers>)
  const tech = await screen.findByRole('checkbox', { name: /Tech do Dia/ })
  expect(tech).not.toBeChecked()
  expect(screen.getByText('Escuta 1, Escuta 2')).toBeInTheDocument()
  await userEvent.setup().click(tech)
  expect(tech).toBeChecked()
})
