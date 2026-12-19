import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, Copy, Pause, Play, Power } from 'lucide-react'
import type { components } from '../api/schema'
import { api, apiFailure, ApiError } from '../api/client'
import { defaultSettings, errorMessage, type Account, type BotSettings, type Group, type Niche, type Phone } from '../api/management'
import { useAuth } from '../auth/useAuth'
import { Field, StatusBadge, TagsInput } from '../components/Management'
import { dedupeTermos } from '../lib/filterTerms'
import { Menu } from '../components/Menu'
import { Spinner } from '../components/Spinner'
import { useToast } from '../components/useToast'
import { TestBotConfig } from '../components/TestBotConfig'
import { parseCuponsMeli, serializeCuponsMeli } from '../lib/cuponsMeli'
import {
  parseProdutosMeli,
  produtosMeliBookmarkletHref,
  serializeProdutosMeli,
} from '../lib/produtosMeli'
import { healthText } from '../lib/format'
import { renderMessagePreview } from '../lib/messagePreview'
import { WhatsAppText } from '../components/WhatsAppText'

type Pacing = components['schemas']['Pacing']
type Filters = components['schemas']['Filters']
const pacingFields: ReadonlyArray<readonly [keyof Pacing, string]> = [
  ['max_ofertas_por_ciclo', 'Máximo por ciclo'],
  ['intervalo_minutos_entre_ofertas', 'Intervalo entre ofertas (min)'],
  ['max_ofertas_por_rajada', 'Máximo por rajada'],
  ['janela_rajada_minutos', 'Janela da rajada (min)'],
  ['pausa_entre_rajadas_minutos', 'Pausa entre rajadas (min)'],
  ['max_ofertas_por_hora', 'Máximo por hora'],
  ['max_ofertas_por_dia', 'Máximo por dia'],
  ['max_ofertas_globais_por_hora', 'Máximo global por hora'],
  ['max_ofertas_globais_por_dia', 'Máximo global por dia'],
]
type TagField = Readonly<{
  key: keyof Filters
  label: string
  hint: string
  minLen?: number
}>

const mirrorTagFields: ReadonlyArray<TagField> = [
  {
    key: 'palavras_chave',
    label: 'Nicho (palavras-chave)',
    hint: 'Basta um termo aparecer na mensagem. Ignora acento; a partir de 4 letras aceita plural (panela → panelas). Vazio usa o foco casa padrão.',
  },
  {
    key: 'bloquear_produtos',
    label: 'Bloquear produtos',
    hint: 'Fora do foco. Vazio usa a lista automotiva padrão.',
  },
  {
    key: 'bloquear_termos',
    label: 'Bloquear termos',
    hint: 'Vazio usa a lista infantil padrão.',
  },
  {
    key: 'excecoes_bloqueio',
    label: 'Exceções de bloqueio',
    hint: 'Passa mesmo com termo bloqueado (ex.: colecionáveis).',
  },
  {
    key: 'lojas',
    label: 'Lojas',
    hint: 'Vazio = todas as lojas com conta de afiliado no bot.',
    minLen: 1,
  },
]

const scraperTagFields: ReadonlyArray<TagField> = [
  { key: 'termos_busca', label: 'Termos de busca', hint: 'Pesquisa automática na Shopee e no Mercado Livre.' },
  { key: 'categorias_meli', label: 'Categorias Mercado Livre', hint: 'Categorias varridas pela busca automática.', minLen: 1 },
]

function editableSettings(source: components['schemas']['BotSettings']): BotSettings {
  return {
    ...source,
    schema_version: 1,
    filters: { ...defaultSettings.filters, ...source.filters },
    pacing: { ...defaultSettings.pacing, ...source.pacing },
    content: { ...defaultSettings.content, ...source.content },
    schedule: { ...defaultSettings.schedule, ...source.schedule, quiet_hours: { ...defaultSettings.schedule?.quiet_hours, ...source.schedule?.quiet_hours } },
    mirror: {
      ...defaultSettings.mirror,
      ...source.mirror,
      source_group_names: source.mirror?.source_group_names ?? [],
    },
  }
}

function EspelhoDoBot({
  isAdmin,
  names,
  onChange,
}: {
  isAdmin: boolean
  names: string[]
  onChange: (names: string[]) => void
}) {
  const { user } = useAuth()
  const sources = useQuery({
    queryKey: ['platform-mirror-sources'],
    enabled: !!user?.is_platform_admin,
    queryFn: async () => {
      const result = await api.GET('/api/platform/mirror/source-groups')
      if (!result.data) throw apiFailure(result.error, result.response)
      return result.data
    },
  })
  const candidates = sources.data?.candidates ?? []
  const toggle = (name: string) => {
    onChange(names.includes(name) ? names.filter((item) => item !== name) : [...names, name])
  }
  return (
    <section className="panel">
      <h2>Espelho WhatsApp</h2>
      <p>Sempre ativo: a Nina 1 captura a origem; este bot monta de novo no template (título, preço, cupom se houver, link afiliado). A foto da mensagem original é reenviada na hora (em memória; sem gravar). Se falhar, tenta a CDN do produto. Ignora convite/PIX/avisos. Sem citar a origem. Não há liga/desliga.</p>
      <p>Lista vazia: este bot recebe os grupos da aba Plataforma → Espelho (no máximo 3). Lista preenchida: só estes canais, mesmo fora desses 3. Os outros bots não passam a ouvi-los. A Nina 1 precisa estar no canal e o nome tem que bater com o grupo sincronizado. O nicho deste bot ainda descarta o que não combina.</p>
      {candidates.length > 0 && (
        <div className="selection-columns">
          <fieldset>
            <legend>Canais que a Nina 1 já enxerga</legend>
            {candidates.map((name) => (
              <label className="check" key={name}>
                <input type="checkbox" disabled={!isAdmin} checked={names.includes(name)} onChange={() => toggle(name)} />
                {name}
              </label>
            ))}
          </fieldset>
        </div>
      )}
      <Field label="Canais deste bot (um por linha)" className="wide">
        <textarea
          disabled={!isAdmin}
          rows={4}
          spellCheck={false}
          value={names.join('\n')}
          onChange={(event) => onChange(event.target.value.split('\n').map((line) => line.trim()).filter(Boolean))}
        />
        <small>Vazio volta para os grupos da plataforma. Um nome aqui não entra na fila dos outros bots.</small>
      </Field>
    </section>
  )
}

async function loadBot(id: string) {
  const result = await api.GET('/api/bots/{bot_id}', { params: { path: { bot_id: id } } })
  if (!result.data) throw apiFailure(result.error, result.response)
  return result.data
}

export function BotDetail() {
  const { id = '' } = useParams()
  const { user } = useAuth()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { showToast } = useToast()
  const bot = useQuery({ queryKey: ['bot', id], queryFn: () => loadBot(id), enabled: Boolean(id) })
  const niches = useQuery({ queryKey: ['niches'], queryFn: async () => { const result = await api.GET('/api/niches'); if (!result.data) throw apiFailure(result.error, result.response); return result.data } })
  const phones = useQuery({ queryKey: ['phones'], queryFn: async () => { const result = await api.GET('/api/phones', { params: { query: { page: 1, page_size: 100 } } }); if (!result.data) throw apiFailure(result.error, result.response); return result.data.items } })
  const groups = useQuery({ queryKey: ['groups'], queryFn: async () => { const result = await api.GET('/api/groups', { params: { query: { page: 1, page_size: 200 } } }); if (!result.data) throw apiFailure(result.error, result.response); return result.data.items } })
  const accounts = useQuery({ queryKey: ['accounts'], queryFn: async () => { const result = await api.GET('/api/accounts', { params: { query: { page: 1, page_size: 200 } } }); if (!result.data) throw apiFailure(result.error, result.response); return result.data.items } })
  const [runsPage, setRunsPage] = useState(1)
  const runs = useQuery({ queryKey: ['bot-runs', id, runsPage], queryFn: async () => { const result = await api.GET('/api/bots/{bot_id}/runs', { params: { path: { bot_id: id }, query: { page: runsPage, page_size: 25 } } }); if (!result.data) throw apiFailure(result.error, result.response); return result.data }, refetchInterval: 30_000 })
  const health = useQuery({ queryKey: ['bot-health', id], queryFn: async () => { const result = await api.GET('/api/bots/{bot_id}/health', { params: { path: { bot_id: id } } }); if (!result.data) throw apiFailure(result.error, result.response); return result.data }, refetchInterval: 30_000 })
  const [name, setName] = useState('')
  const [slug, setSlug] = useState('')
  const [nicheId, setNicheId] = useState('')
  const [phoneId, setPhoneId] = useState('')
  const [messageTemplate, setMessageTemplate] = useState('')
  const [settings, setSettings] = useState<BotSettings>(defaultSettings)
  const [groupIds, setGroupIds] = useState<string[]>([])
  const [accountIds, setAccountIds] = useState<string[]>([])
  const [fields, setFields] = useState<Readonly<Record<string, string>>>({})
  const [pacingError, setPacingError] = useState('')
  const [cuponsMeliDraft, setCuponsMeliDraft] = useState('')
  const [produtosMeliDraft, setProdutosMeliDraft] = useState('')
  // Query data is copied into an editable draft only when a fresh server version arrives.
  // oxlint-disable react/set-state-in-effect
  useEffect(() => {
    if (!bot.data) return
    setName(bot.data.name); setSlug(bot.data.slug); setNicheId(bot.data.niche_id?.toString() ?? '')
    setPhoneId(bot.data.phone_id ?? ''); setMessageTemplate(bot.data.message_template ?? '')
    const next = editableSettings(bot.data.settings)
    setSettings(next)
    setCuponsMeliDraft(serializeCuponsMeli(next.content?.cupons_meli))
    setProdutosMeliDraft(serializeProdutosMeli(next.content?.produtos_meli))
    setGroupIds(bot.data.group_ids); setAccountIds(bot.data.account_ids)
  }, [bot.data])
  // oxlint-enable react/set-state-in-effect
  const invalidate = async () => { await Promise.all([queryClient.invalidateQueries({ queryKey: ['bot', id] }), queryClient.invalidateQueries({ queryKey: ['bots'] }), queryClient.invalidateQueries({ queryKey: ['bot-health', id] })]) }
  const save = useMutation({ mutationFn: async () => {
    const cupons_meli = parseCuponsMeli(cuponsMeliDraft)
    const produtos_meli = parseProdutosMeli(produtosMeliDraft, {
      existentes: settings.content?.produtos_meli,
    })
    const f = settings.filters ?? defaultSettings.filters!
    const bodySettings: BotSettings = {
      ...settings,
      filters: {
        ...f,
        palavras_chave: dedupeTermos(f.palavras_chave ?? []),
        termos_busca: dedupeTermos(f.termos_busca ?? []),
        bloquear_produtos: dedupeTermos(f.bloquear_produtos ?? []),
        bloquear_termos: dedupeTermos(f.bloquear_termos ?? []),
        excecoes_bloqueio: dedupeTermos(f.excecoes_bloqueio ?? []),
        lojas: dedupeTermos(f.lojas ?? [], 1),
        categorias_meli: dedupeTermos(f.categorias_meli ?? [], 1),
      },
      content: { ...(settings.content ?? defaultSettings.content!), cupons_meli, produtos_meli },
      mirror: { ...(settings.mirror ?? defaultSettings.mirror!), enabled: true },
    }
    setSettings(bodySettings)
    const result = await api.PATCH('/api/bots/{bot_id}', { params: { path: { bot_id: id } }, body: { name, slug, niche_id: nicheId ? Number(nicheId) : null, phone_id: phoneId || null, message_template: messageTemplate || null, settings: bodySettings } })
    if (!result.data) throw apiFailure(result.error, result.response)
    const groupResult = await api.PUT('/api/bots/{bot_id}/groups', { params: { path: { bot_id: id } }, body: { group_ids: groupIds } })
    if (!groupResult.data) throw apiFailure(groupResult.error, groupResult.response)
    const accountResult = await api.PUT('/api/bots/{bot_id}/accounts', { params: { path: { bot_id: id } }, body: { account_ids: accountIds } })
    if (!accountResult.data) throw apiFailure(accountResult.error, accountResult.response)
  }, onSuccess: async () => { setFields({}); setPacingError(''); await invalidate(); showToast('Bot salvo.', 'success') }, onError: (error) => {
    const apiError = error instanceof ApiError ? error : null
    setFields(apiError?.fields ?? {})
    if (apiError?.status === 422 && (apiError.message.toLowerCase().includes('ban') || Object.keys(apiError.fields).some((key) => key.includes('pacing')))) setPacingError(apiError.message)
    showToast(errorMessage(error), 'error')
  } })
  const act = useMutation({ mutationFn: async (operation: 'activate' | 'pause' | 'disable' | 'run' | 'duplicate') => {
    const result = operation === 'activate' ? await api.POST('/api/bots/{bot_id}/activate', { params: { path: { bot_id: id } } })
      : operation === 'pause' ? await api.POST('/api/bots/{bot_id}/pause', { params: { path: { bot_id: id } } })
        : operation === 'disable' ? await api.POST('/api/bots/{bot_id}/disable', { params: { path: { bot_id: id } } })
          : operation === 'run' ? await api.POST('/api/bots/{bot_id}/run-now', { params: { path: { bot_id: id } } })
            : await api.POST('/api/bots/{bot_id}/duplicate', { params: { path: { bot_id: id } } })
    if (!result.data) throw apiFailure(result.error, result.response)
    return operation === 'duplicate' ? result.data : null
  }, onSuccess: async (copy, operation) => { await invalidate(); showToast(operation === 'run' ? 'Execução solicitada.' : 'Bot atualizado.', 'success'); if (operation === 'duplicate' && copy && 'id' in copy) navigate(`/bots/${copy.id}`) }, onError: (error) => showToast(errorMessage(error), 'error') })
  const updateFilter = <K extends keyof Filters>(key: K, value: Filters[K]) => setSettings((current) => ({ ...current, filters: { ...current.filters, [key]: value } }))
  const canOperate = user?.role !== 'viewer'
  const isAdmin = user?.role === 'admin'
  if (bot.isLoading) return <Spinner label="Carregando bot" />
  if (!bot.data) return <div className="page-error"><h2>Bot não encontrado</h2><Link to="/bots">Voltar</Link></div>
  const filters = settings.filters ?? defaultSettings.filters!
  const pacing = settings.pacing ?? defaultSettings.pacing!
  const content = settings.content ?? defaultSettings.content!
  const schedule = settings.schedule ?? defaultSettings.schedule!
  const syncCuponsMeliDraft = (text: string = cuponsMeliDraft) => {
    const cupons_meli = parseCuponsMeli(text)
    setSettings((current) => ({
      ...current,
      content: { ...(current.content ?? defaultSettings.content!), cupons_meli },
    }))
  }
  const syncProdutosMeliDraft = (text: string = produtosMeliDraft) => {
    const produtos_meli = parseProdutosMeli(text, {
      existentes: settings.content?.produtos_meli,
    })
    setSettings((current) => ({
      ...current,
      content: { ...(current.content ?? defaultSettings.content!), produtos_meli },
    }))
  }
  const submit = (event: FormEvent) => {
    event.preventDefault()
    setPacingError('')
    save.mutate()
  }
  const tagInput = (field: TagField) => (
    <TagsInput
      key={field.key}
      label={field.label}
      hint={field.hint}
      minLen={field.minLen ?? 3}
      value={Array.isArray(filters[field.key]) ? (filters[field.key] as string[]) : []}
      onChange={(value) => updateFilter(field.key, dedupeTermos(value, field.minLen ?? 3) as Filters[typeof field.key])}
    />
  )
  const sendPhones = (phones.data ?? []).filter((phone: Phone) => phone.role !== 'listen' || phone.id === phoneId)
  const setContent = (patch: Partial<NonNullable<BotSettings['content']>>) => setSettings((current) => ({ ...current, content: { ...content, ...patch } }))
  const setSchedule = (patch: Partial<NonNullable<BotSettings['schedule']>>) => setSettings((current) => ({ ...current, schedule: { ...schedule, ...patch } }))
  const form = <form onSubmit={submit} className="bot-editor">
    <section className="panel">
      <h2>Envio</h2>
      <p>Quem envia, como a mensagem sai e para quais grupos.</p>
      <div className="form-grid columns">
        <Field label="Nome" error={fields.name}><input disabled={!isAdmin} value={name} onChange={(event) => setName(event.target.value)} /></Field>
        <Field label="Número que envia" error={fields.phone_id}>
          <select disabled={!isAdmin} value={phoneId} onChange={(event) => setPhoneId(event.target.value)}>
            <option value="">Escolha um número</option>
            {sendPhones.map((phone: Phone) => <option value={phone.id} key={phone.id}>{phone.label}{phone.number ? ` · ${phone.number}` : ''}{phone.role === 'listen' ? ' (só espelha)' : ''}</option>)}
          </select>
          <small>Só aparecem números marcados para enviar em <Link to="/telefones">Telefones</Link>.</small>
        </Field>
        <Field label="Mensagem" className="wide" error={fields.message_template}>
          <textarea disabled={!isAdmin} value={messageTemplate} onChange={(event) => setMessageTemplate(event.target.value)} />
          <small>Variáveis: {'{nome}'} {'{de_por}'} {'{preco}'} {'{cupom}'} {'{loja}'} {'{url}'} {'{hora}'}. Linha com variável vazia some. *negrito* e ~riscado~. Vazio = modelo padrão.</small>
          <div className="message-preview" aria-label="Prévia da mensagem"><WhatsAppText text={renderMessagePreview(messageTemplate)} /></div>
        </Field>
      </div>
      <div className="selection-columns">
        <fieldset><legend>Grupos de destino</legend>{(groups.data ?? []).filter((group: Group) => !phoneId || group.phone_id === phoneId || groupIds.includes(group.id)).map((group: Group) => <label className="check" key={group.id}><input disabled={!isAdmin} type="checkbox" checked={groupIds.includes(group.id)} onChange={(event) => setGroupIds(event.target.checked ? [...groupIds, group.id] : groupIds.filter((value) => value !== group.id))} />{group.name ?? group.whatsapp_id}{group.warning && <small className="field-error">{group.warning}</small>}</label>)}</fieldset>
        <fieldset><legend>Contas de afiliado</legend>{(accounts.data ?? []).map((account: Account) => <label className="check" key={account.id}><input disabled={!isAdmin} type="checkbox" checked={accountIds.includes(account.id)} onChange={(event) => setAccountIds(event.target.checked ? [...accountIds, account.id] : accountIds.filter((value) => value !== account.id))} />{account.label} · {account.platform.name}</label>)}</fieldset>
      </div>
    </section>
    <EspelhoDoBot isAdmin={isAdmin} names={settings.mirror?.source_group_names ?? []} onChange={(source_group_names) => setSettings((current) => ({ ...current, mirror: { ...(current.mirror ?? defaultSettings.mirror!), enabled: true, source_group_names } }))} />
    <section className="panel">
      <h2>O que passa</h2>
      <p>Só sai oferta com algum termo do nicho e sem termo bloqueado.</p>
      {mirrorTagFields.map(tagInput)}
    </section>
    <section className={`panel pacing-panel ${pacingError ? 'has-error' : ''}`}>
      <h2>Ritmo e horário</h2>
      <p className="muted">Limites contra banimento. A API recusa valores arriscados.</p>
      {pacingError && <div className="pacing-error" role="alert"><strong>Risco para o número</strong><span>{pacingError}</span></div>}
      <div className="form-grid columns">
        {pacingFields.map(([key, label]) => <Field key={key} label={label} error={fields[`settings.pacing.${key}`] ?? fields[`pacing.${key}`] ?? fields[key]}><input disabled={!isAdmin} type="number" value={pacing[key]} onChange={(event) => setSettings((current) => ({ ...current, pacing: { ...pacing, [key]: Number(event.target.value) } }))} /></Field>)}
        <Field label="Silêncio começa"><input disabled={!isAdmin} type="time" value={schedule.quiet_hours?.start ?? ''} onChange={(event) => setSchedule({ quiet_hours: { start: event.target.value, end: schedule.quiet_hours?.end ?? '08:00' } })} /></Field>
        <Field label="Silêncio termina"><input disabled={!isAdmin} type="time" value={schedule.quiet_hours?.end ?? ''} onChange={(event) => setSchedule({ quiet_hours: { start: schedule.quiet_hours?.start ?? '00:00', end: event.target.value } })} /><small>Horário de Brasília. Início = fim desliga o silêncio.</small></Field>
      </div>
    </section>
    <section className="panel">
      <h2>Extras</h2>
      <div className="form-grid columns">
        <label className="check"><input disabled={!isAdmin} type="checkbox" checked={content.aceitar_cupons} onChange={(event) => setContent({ aceitar_cupons: event.target.checked })} />Enviar cupons</label>
        <Field label="Intervalo entre cupons (min)"><input disabled={!isAdmin || !content.aceitar_cupons} type="number" min="15" value={content.intervalo_cupom_minutos ?? 90} onChange={(event) => setContent({ intervalo_cupom_minutos: Number(event.target.value) })} /></Field>
        <label className="check"><input disabled={!isAdmin} type="checkbox" checked={content.recado_instagram ?? false} onChange={(event) => setContent({ recado_instagram: event.target.checked })} />Recado do Instagram a cada 4 h</label>
      </div>
    </section>
    <details className="panel advanced-panel">
      <summary>Avançado — descoberta automática (desligada no modo espelho)</summary>
      <p className="muted">Nada aqui muda o espelho. Vale só com a busca automática de produtos ligada no servidor.</p>
      <div className="form-grid columns">
        <Field label="Slug" error={fields.slug}><input disabled={!isAdmin} value={slug} onChange={(event) => setSlug(event.target.value)} /></Field>
        <Field label="Nicho do catálogo" error={fields.niche_id}><select disabled={!isAdmin} value={nicheId} onChange={(event) => setNicheId(event.target.value)}><option value="">Sem nicho</option>{(niches.data ?? []).map((niche: Niche) => <option value={niche.id} key={niche.id}>{niche.name}</option>)}</select></Field>
        <Field label="Prioridade da loja"><select disabled={!isAdmin || !!filters.uma_loja_por_ciclo} value={filters.prioridade_loja ?? 'alternar'} onChange={(event) => updateFilter('prioridade_loja', event.target.value as Filters['prioridade_loja'])}><option value="alternar">Alternar</option><option value="mercado_livre">Mercado Livre</option><option value="shopee">Shopee</option><option value="magalu">Magalu</option><option value="amazon">Amazon</option></select></Field>
        <Field label="Origem dos produtos"><select disabled={!isAdmin} value={filters.origem_produtos ?? 'novidades'} onChange={(event) => updateFilter('origem_produtos', event.target.value as Filters['origem_produtos'])}><option value="novidades">Novidades</option><option value="mais_vendidos">Mais vendidos</option><option value="ambos">Novidades e mais vendidos</option></select></Field>
        {filters.origem_produtos && filters.origem_produtos !== 'novidades' && <Field label="Vendas mínimas (Shopee)"><input disabled={!isAdmin} type="number" min="0" value={filters.min_vendas ?? 100} onChange={(event) => updateFilter('min_vendas', Number(event.target.value))} /></Field>}
        <Field label="Comissão mínima (R$)"><input disabled={!isAdmin} type="number" min="0" step="0.01" value={filters.comissao_minima_reais ?? 0} onChange={(event) => updateFilter('comissao_minima_reais', Number(event.target.value))} /></Field>
        <Field label="Preço mínimo"><input disabled={!isAdmin} type="number" value={filters.preco_minimo} onChange={(event) => updateFilter('preco_minimo', Number(event.target.value))} /></Field>
        <Field label="Preço máximo"><input disabled={!isAdmin} type="number" value={filters.preco_maximo} onChange={(event) => updateFilter('preco_maximo', Number(event.target.value))} /></Field>
        <Field label="Desconto mínimo (%)"><input disabled={!isAdmin} type="number" value={filters.desconto_minimo} onChange={(event) => updateFilter('desconto_minimo', Number(event.target.value))} /></Field>
        <Field label="Máximo de vendas"><input disabled={!isAdmin} type="number" value={filters.max_vendas} onChange={(event) => updateFilter('max_vendas', Number(event.target.value))} />{filters.origem_produtos && filters.origem_produtos !== 'novidades' && <small>Não se aplica aos mais vendidos.</small>}</Field>
        <Field label="Idade máxima da oferta (h)"><input disabled={!isAdmin} type="number" value={filters.max_idade_oferta_horas} onChange={(event) => updateFilter('max_idade_oferta_horas', Number(event.target.value))} /></Field>
        <Field label="Ciclos de baseline"><input disabled={!isAdmin} type="number" value={content.baseline_ciclos} onChange={(event) => setContent({ baseline_ciclos: Number(event.target.value) })} /></Field>
        <Field label="Intervalo de verificação (s)"><input disabled={!isAdmin} type="number" value={schedule.check_interval} onChange={(event) => setSchedule({ check_interval: Number(event.target.value) })} /><small>Informativo; o worker usa CHECK_INTERVAL.</small></Field>
      </div>
      <Field label="Público do grupo (IA)" error={fields['settings.filters.publico_alvo']}>
        <textarea disabled={!isAdmin} maxLength={500} value={filters.publico_alvo ?? ''} onChange={(event) => updateFilter('publico_alvo', event.target.value)} />
        <small>Vazio desliga o classificador.</small>
      </Field>
      {(filters.publico_alvo ?? '').trim() && <div className="form-grid columns">
        <Field label="Classificador" error={fields['settings.filters.classificador_publico']}><select disabled={!isAdmin} value={filters.classificador_publico ?? 'jev'} onChange={(event) => updateFilter('classificador_publico', event.target.value as Filters['classificador_publico'])}><option value="jev">Jev (TypeSafe)</option><option value="haiku">Claude Haiku</option></select></Field>
        <Field label="Relevância mínima" error={fields['settings.filters.relevancia_minima']}><input disabled={!isAdmin} type="number" min="0" max="1" step="0.05" value={filters.relevancia_minima ?? 0.6} onChange={(event) => updateFilter('relevancia_minima', Number(event.target.value))} /></Field>
      </div>}
      <label className="check"><input disabled={!isAdmin} type="checkbox" checked={filters.uma_loja_por_ciclo} onChange={(event) => updateFilter('uma_loja_por_ciclo', event.target.checked)} />Uma loja por ciclo</label>
      <label className="check"><input disabled={!isAdmin} type="checkbox" checked={filters.ml_ignora_desconto_e_vendas} onChange={(event) => updateFilter('ml_ignora_desconto_e_vendas', event.target.checked)} />Mercado Livre ignora desconto mínimo e máximo de vendas</label>
      <label className="check"><input disabled={!isAdmin} type="checkbox" checked={filters.ml_categoria_dispensa_nicho} onChange={(event) => updateFilter('ml_categoria_dispensa_nicho', event.target.checked)} />Categorias do Mercado Livre dispensam as palavras-chave</label>
      <label className="check"><input disabled={!isAdmin} type="checkbox" checked={content.aceitar_campanhas} onChange={(event) => setContent({ aceitar_campanhas: event.target.checked })} />Aceitar campanhas</label>
      {scraperTagFields.map(tagInput)}
      <Field label="Links de cupom do Mercado Livre" className="wide">
        <textarea disabled={!isAdmin || !content.aceitar_cupons} rows={6} spellCheck={false} value={cuponsMeliDraft} onChange={(event) => setCuponsMeliDraft(event.target.value)} onBlur={() => syncCuponsMeliDraft()} placeholder="https://meli.la/2XoB7wc | 25% OFF acima de R$79 | HOJENOML" />
        <small>Um por linha: <code>URL | título | código</code> (código opcional).</small>
      </Field>
      <Field label="Fila de produtos do Mercado Livre" className="wide">
        <textarea disabled={!isAdmin} rows={6} spellCheck={false} value={produtosMeliDraft} onChange={(event) => setProdutosMeliDraft(event.target.value)} onBlur={() => syncProdutosMeliDraft()} placeholder="https://www.mercadolivre.com.br/produto/p/MLB123 | Panela | 89.90 | 129.90 | https://...webp" />
        <small>Um por linha: <code>URL | título | preço | preço_anterior | imagem</code>. Itens com mais de 48 h saem sozinhos. <a href={produtosMeliBookmarkletHref()} onClick={(event) => event.preventDefault()}>Nina — copiar mais vendidos</a> (arraste para os favoritos).</small>
      </Field>
      <label className="check"><input disabled={!isAdmin} type="checkbox" checked={content.aceitar_campanhas} onChange={(event) => setSettings((current) => ({ ...current, content: { ...content, aceitar_campanhas: event.target.checked } }))} />Aceitar campanhas</label><label className="check"><input disabled={!isAdmin} type="checkbox" checked={content.recado_instagram ?? false} onChange={(event) => setSettings((current) => ({ ...current, content: { ...content, recado_instagram: event.target.checked } }))} />Recado do Instagram a cada 4 h</label></div></section><EspelhoDoBot isAdmin={isAdmin} names={settings.mirror?.source_group_names ?? []} onChange={(source_group_names) => setSettings((current) => ({ ...current, mirror: { ...(current.mirror ?? defaultSettings.mirror!), enabled: true, source_group_names } }))} /><section className="panel"><h2>Agenda</h2><p>Horário de silêncio (Brasília) — nenhuma oferta nem recado entre o início e o fim. Início = fim desliga o silêncio.</p><div className="form-grid columns"><Field label="Intervalo de verificação (s)"><input disabled={!isAdmin} type="number" value={schedule.check_interval} onChange={(event) => setSettings((current) => ({ ...current, schedule: { ...schedule, check_interval: Number(event.target.value) } }))} /><small>Informativo na saúde do bot. O worker usa o intervalo global do serviço (CHECK_INTERVAL), não este campo.</small></Field><Field label="Silêncio começa"><input disabled={!isAdmin} type="time" value={schedule.quiet_hours?.start ?? ''} onChange={(event) => setSettings((current) => ({ ...current, schedule: { ...schedule, quiet_hours: { start: event.target.value, end: schedule.quiet_hours?.end ?? '08:00' } } }))} /></Field><Field label="Silêncio termina"><input disabled={!isAdmin} type="time" value={schedule.quiet_hours?.end ?? ''} onChange={(event) => setSettings((current) => ({ ...current, schedule: { ...schedule, quiet_hours: { start: schedule.quiet_hours?.start ?? '00:00', end: event.target.value } } }))} /></Field></div></section><section className="panel"><h2>Grupos e contas</h2><p>Destinos de publicação e contas usadas pelo bot.</p><div className="selection-columns"><fieldset><legend>Grupos</legend>{(groups.data ?? []).map((group: Group) => <label className="check" key={group.id}><input disabled={!isAdmin} type="checkbox" checked={groupIds.includes(group.id)} onChange={(event) => setGroupIds(event.target.checked ? [...groupIds, group.id] : groupIds.filter((value) => value !== group.id))} />{group.name ?? group.whatsapp_id}{group.warning && <small className="field-error">{group.warning}</small>}</label>)}</fieldset><fieldset><legend>Contas</legend>{(accounts.data ?? []).map((account: Account) => <label className="check" key={account.id}><input disabled={!isAdmin} type="checkbox" checked={accountIds.includes(account.id)} onChange={(event) => setAccountIds(event.target.checked ? [...accountIds, account.id] : accountIds.filter((value) => value !== account.id))} />{account.label} · {account.platform.name}</label>)}</fieldset></div></section>{isAdmin && <div className="sticky-save"><button className="button primary" disabled={save.isPending}>Salvar alterações</button></div>}</form><section className="panel runs-panel"><h2>Histórico de execuções</h2>{!runs.data?.items.length ? <p className="muted">Nenhuma execução registrada.</p> : <div className="responsive-table"><table><thead><tr><th>Início</th><th>Tipo</th><th>Status</th><th>Encontradas</th><th>Enviadas</th><th>Erro</th></tr></thead><tbody>{runs.data?.items.map((run) => <tr key={run.id}><td data-label="Início">{new Date(run.started_at).toLocaleString('pt-BR')}</td><td data-label="Tipo">{run.kind}</td><td data-label="Status"><StatusBadge value={run.status} /></td><td data-label="Encontradas">{run.offers_found ?? '—'}</td><td data-label="Enviadas">{run.offers_sent ?? '—'}</td><td data-label="Erro">{run.error ?? '—'}</td></tr>)}</tbody></table></div>}<div className="pagination"><button className="button ghost" disabled={runsPage === 1} onClick={() => setRunsPage((value) => value - 1)}>Anterior</button><span>P?gina {runsPage}</span><button className="button ghost" disabled={!runs.data || runsPage * runs.data.page_size >= runs.data.total} onClick={() => setRunsPage((value) => value + 1)}>Próxima</button></div></section></div>
}
