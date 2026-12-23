import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, Copy, Pause, Play, Power, ScrollText, Workflow } from 'lucide-react'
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
import { SelectList } from '../components/SelectList'
import { healthText } from '../lib/format'
import { renderMessagePreview } from '../lib/messagePreview'
import { resumoBot } from '../lib/resumoBot'
import { WhatsAppText } from '../components/WhatsAppText'

type Pacing = components['schemas']['Pacing']
type Filters = components['schemas']['Filters']
type NicheCatalogItem = components['schemas']['NicheCatalogItem']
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
    label: 'Palavras extras',
    hint: 'Somam-se aos nichos marcados. Termine com ! para valer só a palavra inteira (pet! não pega peteca).',
  },
  {
    key: 'bloquear_produtos',
    label: 'Bloquear produtos',
    hint: 'Nunca envia o que tiver estes termos, mesmo dentro de um nicho marcado. É aqui que se barra "geladeira".',
  },
  {
    key: 'bloquear_termos',
    label: 'Bloquear termos',
    hint: 'Vazio usa a lista infantil padrão.',
  },
  {
    key: 'excecoes_bloqueio',
    label: 'Exceções de bloqueio',
    hint: 'Passa mesmo com termo bloqueado.',
  },
]

const chave = (name: string) => name.trim().replace(/\s+/g, ' ').toLocaleLowerCase('pt-BR')

const LOJA_DA_PLATAFORMA: Readonly<Record<string, string>> = {
  mercadolivre: 'Mercado Livre',
  shopee: 'Shopee',
  amazon: 'Amazon',
  magalu: 'Magalu',
}

function LojasDoBot({ stores, value, disabled, onChange }: Readonly<{
  stores: string[]
  value: string[]
  disabled: boolean
  onChange: (next: string[]) => void
}>) {
  const all = [...stores, ...value.filter((loja) => !stores.some((store) => chave(store) === chave(loja)))]
  const on = (loja: string) => value.length === 0 || value.some((item) => chave(item) === chave(loja))
  const toggle = (loja: string) => {
    const current = all.filter(on)
    const next = on(loja) ? current.filter((item) => chave(item) !== chave(loja)) : [...current, loja]
    if (next.length === 0) return
    onChange(all.every((item) => next.some((n) => chave(n) === chave(item))) ? [] : next)
  }
  return (
    <div className="field tag-field">
      <span>Lojas</span>
      {all.length === 0 ? <small className="muted">Marque uma conta de afiliado em Envio.</small> : (
        <div className="store-toggles">
          {all.map((loja) => <button type="button" className="store-toggle" key={loja} aria-pressed={on(loja)} disabled={disabled} onClick={() => toggle(loja)}>{loja}</button>)}
        </div>
      )}
    </div>
  )
}

function NichosDoBot({ catalog, value, extras, disabled, onChange }: Readonly<{
  catalog: NicheCatalogItem[]
  value: string[]
  extras: number
  disabled: boolean
  onChange: (next: string[]) => void
}>) {
  const marcados = catalog.filter((nicho) => value.includes(nicho.id))
  const toggle = (id: string) => onChange(value.includes(id) ? value.filter((item) => item !== id) : [...value, id])
  return (
    <div className="field tag-field">
      <span>Nichos</span>
      <div className="store-toggles">
        {catalog.map((nicho) => <button type="button" className="store-toggle" key={nicho.id} aria-pressed={value.includes(nicho.id)} disabled={disabled} onClick={() => toggle(nicho.id)}>{nicho.nome}</button>)}
      </div>
      <small className={value.length === 0 && extras === 0 ? 'warning-text' : undefined}>
        {value.length === 0 && extras === 0
          ? 'Nenhum nicho marcado: o bot usa a lista padrão de casa e beleza, que inclui geladeira e fogão.'
          : 'Passa se o nome do produto tiver uma palavra dos nichos marcados ou das palavras extras.'}
      </small>
      {marcados.length > 0 && (
        <details className="niche-words">
          <summary>Ver as palavras dos nichos marcados</summary>
          {marcados.map((nicho) => <p key={nicho.id}><strong>{nicho.nome}:</strong> {nicho.palavras.join(', ')}</p>)}
          <small>! no fim = só a palavra inteira.</small>
        </details>
      )}
    </div>
  )
}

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
      nicho_por_fonte: source.mirror?.nicho_por_fonte ?? {},
    },
  }
}

function NichoPorFonte({ grupos, nichos, value, disabled, onChange }: Readonly<{
  grupos: string[]
  nichos: NicheCatalogItem[]
  value: Readonly<Record<string, string>>
  disabled: boolean
  onChange: (next: Record<string, string>) => void
}>) {
  const nichoDe = (nome: string) => Object.entries(value).find(([fonte]) => chave(fonte) === chave(nome))?.[1] ?? ''
  const escolher = (nome: string, nicho: string) => {
    const resto = Object.fromEntries(Object.entries(value).filter(([fonte]) => chave(fonte) !== chave(nome)))
    onChange(nicho ? { ...resto, [nome]: nicho } : resto)
  }
  if (grupos.length === 0) return null
  return (
    <div className="field">
      <span>Nicho de cada grupo (opcional)</span>
      {nichos.length === 0 ? <small className="muted">Marque nichos em “O que passa” para dizer que um grupo é de um nicho.</small> : (
        <div className="form-grid columns">
          {grupos.map((nome) => (
            <Field key={chave(nome)} label={nome}>
              <select disabled={disabled} value={nichoDe(nome)} onChange={(event) => escolher(nome, event.target.value)}>
                <option value="">Pelas palavras</option>
                {nichos.map((nicho) => <option key={nicho.id} value={nicho.id}>{nicho.nome}</option>)}
              </select>
            </Field>
          ))}
        </div>
      )}
      <small>Oferta de um grupo com nicho passa mesmo sem palavra do nicho no nome. Bloqueios, lojas, preço e nota continuam valendo.</small>
    </div>
  )
}

function EspelhoDoBot({
  isAdmin,
  names,
  onChange,
  nichos,
  nichoPorFonte,
  onNichoPorFonteChange,
}: Readonly<{
  isAdmin: boolean
  names: string[]
  onChange: (names: string[]) => void
  nichos: NicheCatalogItem[]
  nichoPorFonte: Readonly<Record<string, string>>
  onNichoPorFonteChange: (next: Record<string, string>) => void
}>) {
  const sources = useQuery({
    queryKey: ['mirror-sources'],
    queryFn: async () => {
      const result = await api.GET('/api/phones/mirror-sources')
      if (!result.data) throw apiFailure(result.error, result.response)
      return result.data
    },
  })
  const options = new Map<string, { name: string; phones: string[] }>()
  for (const item of sources.data ?? []) {
    const current = options.get(chave(item.name))
    if (current) current.phones.push(item.phone_label)
    else options.set(chave(item.name), { name: item.name, phones: [item.phone_label] })
  }
  const orphans = names.filter((name) => !options.has(chave(name)))
  const items = [
    ...[...options.values()].map((option) => ({ id: option.name, label: option.name, detail: [...new Set(option.phones)].join(', ') })),
    ...orphans.map((name) => ({ id: name, label: name, warning: 'Nenhum número escuta' })),
  ]
  const selected = names.map((name) => options.get(chave(name))?.name ?? name)
  return (
    <section className="panel">
      <h2>De onde vêm as ofertas</h2>
      {sources.isLoading ? <Spinner label="Carregando grupos de origem" /> : (
        <SelectList
          label="Grupos de origem"
          items={items}
          selected={selected}
          onChange={onChange}
          disabled={!isAdmin}
          noneLabel="Todos"
          empty={<>Nenhum grupo de origem. Configure em <Link to="/telefones">Telefones</Link>.</>}
        />
      )}
      {!sources.isLoading && (
        <NichoPorFonte
          grupos={selected.length ? selected : [...options.values()].map((option) => option.name)}
          nichos={nichos}
          value={nichoPorFonte}
          disabled={!isAdmin}
          onChange={onNichoPorFonteChange}
        />
      )}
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
  const nicheCatalog = useQuery({ queryKey: ['niche-catalog'], staleTime: Infinity, queryFn: async () => { const result = await api.GET('/api/niches/catalog'); if (!result.data) throw apiFailure(result.error, result.response); return result.data } })
  const phones = useQuery({ queryKey: ['phones'], queryFn: async () => { const result = await api.GET('/api/phones', { params: { query: { page: 1, page_size: 100 } } }); if (!result.data) throw apiFailure(result.error, result.response); return result.data.items } })
  const groups = useQuery({ queryKey: ['groups'], queryFn: async () => { const result = await api.GET('/api/groups', { params: { query: { page: 1, page_size: 200 } } }); if (!result.data) throw apiFailure(result.error, result.response); return result.data.items } })
  const accounts = useQuery({ queryKey: ['accounts'], queryFn: async () => { const result = await api.GET('/api/accounts', { params: { query: { page: 1, page_size: 200 } } }); if (!result.data) throw apiFailure(result.error, result.response); return result.data.items } })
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
  // Query data is copied into an editable draft only when a fresh server version arrives.
  // oxlint-disable react/set-state-in-effect
  useEffect(() => {
    if (!bot.data) return
    setName(bot.data.name); setSlug(bot.data.slug); setNicheId(bot.data.niche_id?.toString() ?? '')
    setPhoneId(bot.data.phone_id ?? ''); setMessageTemplate(bot.data.message_template ?? '')
    setSettings(editableSettings(bot.data.settings))
    setGroupIds(bot.data.group_ids); setAccountIds(bot.data.account_ids)
  }, [bot.data])
  // oxlint-enable react/set-state-in-effect
  const invalidate = async () => { await Promise.all([queryClient.invalidateQueries({ queryKey: ['bot', id] }), queryClient.invalidateQueries({ queryKey: ['bots'] }), queryClient.invalidateQueries({ queryKey: ['bot-health', id] })]) }
  const save = useMutation({ mutationFn: async () => {
    const f = settings.filters ?? defaultSettings.filters!
    const bodySettings: BotSettings = {
      ...settings,
      filters: {
        ...f,
        palavras_chave: dedupeTermos(f.palavras_chave ?? []),
        bloquear_produtos: dedupeTermos(f.bloquear_produtos ?? []),
        bloquear_termos: dedupeTermos(f.bloquear_termos ?? []),
        excecoes_bloqueio: dedupeTermos(f.excecoes_bloqueio ?? []),
        lojas: dedupeTermos(f.lojas ?? [], 1),
      },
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
      <div className="form-grid columns">
        <Field label="Nome" error={fields.name}><input disabled={!isAdmin} value={name} onChange={(event) => setName(event.target.value)} /></Field>
        <Field label="Número que envia" error={fields.phone_id}>
          <select disabled={!isAdmin} value={phoneId} onChange={(event) => setPhoneId(event.target.value)}>
            <option value="">Escolha um número</option>
            {sendPhones.map((phone: Phone) => <option value={phone.id} key={phone.id}>{phone.label}{phone.number ? ` · ${phone.number}` : ''}{phone.role === 'listen' ? ' (só espelha)' : ''}</option>)}
          </select>
        </Field>
        <Field label="Mensagem" className="wide" error={fields.message_template}>
          <textarea disabled={!isAdmin} value={messageTemplate} onChange={(event) => setMessageTemplate(event.target.value)} />
          <small>{'{nome}'} {'{de_por}'} {'{preco}'} {'{cupom}'} {'{loja}'} {'{url}'} {'{hora}'} · *negrito* ~riscado~ · vazio usa o modelo padrão</small>
          <div className="message-preview" aria-label="Prévia da mensagem"><WhatsAppText text={renderMessagePreview(messageTemplate)} /></div>
        </Field>
      </div>
      <div className="selection-columns">
        <SelectList
          label="Grupos de destino"
          disabled={!isAdmin}
          items={(groups.data ?? []).filter((group: Group) => !phoneId || group.phone_id === phoneId || groupIds.includes(group.id)).map((group: Group) => ({ id: group.id, label: group.name ?? group.whatsapp_id, warning: group.warning ?? undefined }))}
          selected={groupIds}
          onChange={setGroupIds}
          empty={phoneId ? <>Esse número não tem grupos. Cadastre em <Link to="/telefones">Telefones</Link>.</> : 'Escolha o número que envia.'}
        />
        <SelectList
          label="Contas de afiliado"
          disabled={!isAdmin}
          items={(accounts.data ?? []).map((account: Account) => ({ id: account.id, label: account.label, detail: account.platform.name }))}
          selected={accountIds}
          onChange={setAccountIds}
          empty={<>Nenhuma conta. Cadastre em <Link to="/contas">Contas</Link>.</>}
        />
      </div>
    </section>
    <EspelhoDoBot
      isAdmin={isAdmin}
      names={settings.mirror?.source_group_names ?? []}
      onChange={(source_group_names) => setSettings((current) => ({ ...current, mirror: { ...(current.mirror ?? defaultSettings.mirror!), enabled: true, source_group_names } }))}
      nichos={(nicheCatalog.data ?? []).filter((nicho) => (filters.nichos ?? []).includes(nicho.id))}
      nichoPorFonte={settings.mirror?.nicho_por_fonte ?? {}}
      onNichoPorFonteChange={(nicho_por_fonte) => setSettings((current) => ({ ...current, mirror: { ...(current.mirror ?? defaultSettings.mirror!), enabled: true, nicho_por_fonte } }))}
    />
    <section className="panel">
      <h2>O que passa</h2>
      {nicheCatalog.isLoading ? <Spinner label="Carregando nichos" /> : (
        <NichosDoBot
          catalog={nicheCatalog.data ?? []}
          value={filters.nichos ?? []}
          extras={(filters.palavras_chave ?? []).length}
          disabled={!isAdmin}
          onChange={(nichos) => updateFilter('nichos', nichos)}
        />
      )}
      {mirrorTagFields.map(tagInput)}
      <LojasDoBot
        stores={[...new Set((accounts.data ?? []).filter((account: Account) => accountIds.includes(account.id)).map((account: Account) => LOJA_DA_PLATAFORMA[account.platform.slug] ?? account.platform.name))]}
        value={filters.lojas ?? []}
        disabled={!isAdmin}
        onChange={(lojas) => updateFilter('lojas', lojas)}
      />
      <label className="check"><input disabled={!isAdmin} type="checkbox" checked={filters.espelho_filtra_preco} onChange={(event) => updateFilter('espelho_filtra_preco', event.target.checked)} />Filtrar preço e desconto também no espelho</label>
      <small className="muted">{filters.espelho_filtra_preco
        ? 'Sai do espelho: oferta sem preço na mensagem, abaixo do desconto mínimo (sem preço antigo conta 0%) ou fora da faixa. Frete e cashback não contam como preço. Cupom passa.'
        : 'Desligado: no espelho, preço e desconto não barram nada. Os valores abaixo valem só para a busca automática.'}</small>
      <div className="form-grid columns">
        <Field label="Desconto mínimo (%)"><input disabled={!isAdmin} type="number" min="0" value={filters.desconto_minimo} onChange={(event) => updateFilter('desconto_minimo', Number(event.target.value))} /></Field>
        <Field label="Preço mínimo (R$)"><input disabled={!isAdmin} type="number" min="0" value={filters.preco_minimo} onChange={(event) => updateFilter('preco_minimo', Number(event.target.value))} /><small>0 = sem mínimo.</small></Field>
        <Field label="Preço máximo (R$)"><input disabled={!isAdmin} type="number" min="0" value={filters.preco_maximo} onChange={(event) => updateFilter('preco_maximo', Number(event.target.value))} /><small>0 = sem máximo.</small></Field>
        <Field label="Nota mínima (0 a 100)" error={fields['settings.filters.nota_minima']}>
          <input disabled={!isAdmin} type="number" min="0" max="100" value={filters.nota_minima ?? 0} onChange={(event) => updateFilter('nota_minima', Number(event.target.value))} />
          <small>0 = não filtra. 60 = boas, 80 = bombas. Desconto vale até 50; preço antigo, cupom, foto, loja e título claro, 10 cada. Cupom não é avaliado.</small>
        </Field>
      </div>
    </section>
    <section className={`panel pacing-panel ${pacingError ? 'has-error' : ''}`}>
      <h2>Ritmo e horário</h2>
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
      <summary>Avançado — só para a busca automática (não afeta o espelho)</summary>
      <div className="form-grid columns">
        <Field label="Slug" error={fields.slug}><input disabled={!isAdmin} value={slug} onChange={(event) => setSlug(event.target.value)} /></Field>
        <Field label="Nicho do catálogo" error={fields.niche_id}><select disabled={!isAdmin} value={nicheId} onChange={(event) => setNicheId(event.target.value)}><option value="">Sem nicho</option>{(niches.data ?? []).map((niche: Niche) => <option value={niche.id} key={niche.id}>{niche.name}</option>)}</select></Field>
        <Field label="Prioridade da loja"><select disabled={!isAdmin || !!filters.uma_loja_por_ciclo} value={filters.prioridade_loja ?? 'alternar'} onChange={(event) => updateFilter('prioridade_loja', event.target.value as Filters['prioridade_loja'])}><option value="alternar">Alternar</option><option value="mercado_livre">Mercado Livre</option><option value="shopee">Shopee</option><option value="magalu">Magalu</option><option value="amazon">Amazon</option></select></Field>
        <Field label="Origem dos produtos"><select disabled={!isAdmin} value={filters.origem_produtos ?? 'novidades'} onChange={(event) => updateFilter('origem_produtos', event.target.value as Filters['origem_produtos'])}><option value="novidades">Novidades</option><option value="mais_vendidos">Mais vendidos</option><option value="ambos">Novidades e mais vendidos</option></select></Field>
        {filters.origem_produtos && filters.origem_produtos !== 'novidades' && <Field label="Vendas mínimas (Shopee)"><input disabled={!isAdmin} type="number" min="0" value={filters.min_vendas ?? 100} onChange={(event) => updateFilter('min_vendas', Number(event.target.value))} /></Field>}
        <Field label="Comissão mínima (R$)"><input disabled={!isAdmin} type="number" min="0" step="0.01" value={filters.comissao_minima_reais ?? 0} onChange={(event) => updateFilter('comissao_minima_reais', Number(event.target.value))} /></Field>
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
      <label className="check"><input disabled={!isAdmin} type="checkbox" checked={content.aceitar_campanhas} onChange={(event) => setContent({ aceitar_campanhas: event.target.checked })} />Aceitar campanhas</label>
    </details>
    {isAdmin && <div className="sticky-save"><button className="button primary" disabled={save.isPending}>Salvar alterações</button></div>}
  </form>
  return <div><div className="page-heading"><div><Link to="/bots"><ArrowLeft /> Bots</Link><h1>{bot.data.name}</h1><p className="muted">{resumoBot(filters, pacing, (nichoId) => nicheCatalog.data?.find((nicho) => nicho.id === nichoId)?.nome ?? nichoId)}</p><p><StatusBadge value={bot.data.status} /> {health.data && <span className={`health health-${health.data.status || 'unknown'}`}>{healthText(health.data.status, health.data.message)}</span>}</p></div><div className="page-actions"><Link className="button ghost" to={`/esteira?bot=${bot.data.id}`}><Workflow />Esteira</Link><Link className="button ghost" to={`/logs?bot=${bot.data.id}`}><ScrollText />Logs</Link>{canOperate && !bot.data.archived_at && <><button className="button ghost" onClick={() => act.mutate(bot.data.status === 'active' ? 'pause' : 'activate')}>{bot.data.status === 'active' ? <Pause /> : <Play />}{bot.data.status === 'active' ? 'Pausar' : 'Ativar'}</button><button className="button primary" onClick={() => act.mutate('run')}><Play />Rodar agora</button></>}{isAdmin && !bot.data.archived_at && <Menu label={`Mais ações de ${bot.data.name}`} items={[{ label: 'Duplicar', icon: <Copy />, onClick: () => act.mutate('duplicate') }, { label: 'Desativar', icon: <Power />, confirm: `Desativar ${bot.data.name}?`, actionLabel: 'Desativar', onClick: () => act.mutate('disable') }]} />}</div></div><TestBotConfig key={bot.data.id} bot={bot.data} isAdmin={isAdmin} />{form}</div>
}
