import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Pencil, Plus, QrCode, RefreshCw, Trash2 } from 'lucide-react'
import type { components } from '../api/schema'
import { api, apiFailure, ApiError } from '../api/client'
import { errorMessage, phoneRoleLabel, phoneRoles, type Group, type Phone, type PhoneRole } from '../api/management'
import { useAuth } from '../auth/useAuth'
import { Field, Modal, StatusBadge } from '../components/Management'
import { Menu } from '../components/Menu'
import { EmptyState } from '../components/EmptyState'
import { GroupInviteForm } from '../components/GroupInviteForm'
import { Spinner } from '../components/Spinner'
import { useToast } from '../components/useToast'

function whatsappError(error: unknown) {
  return error instanceof ApiError && error.status === 503
    ? 'Servidor do WhatsApp indisponível, tente de novo'
    : errorMessage(error)
}

function ConnectionPanel({ phone, initialQr, onClose, onConnected }: {
  phone: Phone
  initialQr: components['schemas']['QRCodeResponse']
  onClose: () => void
  onConnected: () => void
}) {
  const status = useQuery({
    queryKey: ['phone-status', phone.id, initialQr.expires_at],
    gcTime: 0,
    queryFn: async () => {
      const result = await api.GET('/api/phones/{phone_id}/status', { params: { path: { phone_id: phone.id } } })
      if (!result.data) throw apiFailure(result.error, result.response)
      return result.data
    },
    retry: false,
    refetchInterval: 3000,
  })
  const qr = useQuery({
    queryKey: ['phone-qr', phone.id, initialQr.expires_at],
    gcTime: 0,
    initialData: initialQr,
    staleTime: Infinity,
    queryFn: async () => {
      const result = await api.GET('/api/phones/{phone_id}/qrcode', { params: { path: { phone_id: phone.id } } })
      if (!result.data) throw apiFailure(result.error, result.response)
      return result.data
    },
    retry: false,
    refetchInterval: (query) => query.state.error ? 30000 : Math.max(1000, Math.min(30000, new Date(query.state.data?.expires_at ?? initialQr.expires_at).getTime() - Date.now())),
  })
  useEffect(() => {
    if (status.data?.status === 'connected' || (qr.error instanceof ApiError && qr.error.code === 'ALREADY_CONNECTED')) onConnected()
  }, [status.data?.status, qr.error, onConnected])
  const data = qr.data ?? initialQr
  const source = data.qrcode_base64.startsWith('data:') ? data.qrcode_base64 : `data:image/png;base64,${data.qrcode_base64}`
  return <Modal title={`QR code — ${phone.label}`} onClose={onClose}><div className="qr-modal">
    <img src={source} alt={`QR code de ${phone.label}`} />
    <p>Aguardando leitura do QR</p>
    <p>Expira em {new Date(data.expires_at).toLocaleString('pt-BR')}</p>
    {(status.error || qr.error) && <p role="alert">{whatsappError(status.error || qr.error)}</p>}
  </div></Modal>
}

const nomeChave = (name: string) => name.trim().replace(/\s+/g, ' ').toLocaleLowerCase('pt-BR')

function SourcePicker({ options, value, onChange }: Readonly<{ options: string[]; value: string[]; onChange: (next: string[]) => void }>) {
  const [draft, setDraft] = useState('')
  const selected = new Set(value.map(nomeChave))
  const all = [...options]
  for (const name of value) if (!all.some((option) => nomeChave(option) === nomeChave(name))) all.push(name)
  const toggle = (name: string) => onChange(selected.has(nomeChave(name)) ? value.filter((item) => nomeChave(item) !== nomeChave(name)) : [...value, name])
  const add = () => {
    const name = draft.trim().replace(/\s+/g, ' ')
    if (name && !selected.has(nomeChave(name))) onChange([...value, name])
    setDraft('')
  }
  return <fieldset className="source-list">
    <legend>Grupos que este número espelha</legend>
    {all.length === 0 && <small className="muted">Conecte o número e use “Sincronizar grupos” para escolher da lista, ou digite o nome do grupo abaixo.</small>}
    {all.map((name) => <label className="check" key={name}><input type="checkbox" checked={selected.has(nomeChave(name))} onChange={() => toggle(name)} />{name}</label>)}
    <div className="inline-add">
      <input aria-label="Nome do grupo de origem" placeholder="Nome do grupo" value={draft} onChange={(event) => setDraft(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter') { event.preventDefault(); add() } }} />
      <button type="button" className="button ghost" onClick={add} disabled={!draft.trim()}>Adicionar</button>
    </div>
  </fieldset>
}

function PhoneForm({ phone, groups, onClose }: Readonly<{ phone?: Phone; groups: Group[]; onClose: () => void }>) {
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const { showToast } = useToast()
  const [label, setLabel] = useState(phone?.label ?? '')
  const [number, setNumber] = useState(phone?.number ?? '')
  const [instance, setInstance] = useState(phone?.evolution_instance ?? '')
  const [role, setRole] = useState<PhoneRole>(phone?.role ?? 'send')
  const [sources, setSources] = useState<string[]>(phone?.mirror_sources ?? [])
  const [fields, setFields] = useState<Readonly<Record<string, string>>>({})
  const listens = role !== 'send'
  const options = groups.filter((group) => phone && group.phone_id === phone.id && group.name).map((group) => group.name as string)
  const save = useMutation({ mutationFn: async () => {
    const body = { label, number: number || null, role, mirror_sources: listens ? sources : [], ...(user?.is_platform_admin ? { evolution_instance: instance || null } : {}) }
    const result = phone ? await api.PATCH('/api/phones/{phone_id}', { params: { path: { phone_id: phone.id } }, body }) : await api.POST('/api/phones', { body })
    if (!result.data) throw apiFailure(result.error, result.response)
  }, onSuccess: async () => { await Promise.all([queryClient.invalidateQueries({ queryKey: ['phones'] }), queryClient.invalidateQueries({ queryKey: ['mirror-sources'] })]); showToast(phone ? 'Telefone atualizado.' : 'Telefone cadastrado.', 'success'); onClose() }, onError: (error) => { setFields(error instanceof ApiError ? error.fields : {}); showToast(errorMessage(error), 'error') } })
  return <Modal title={phone ? 'Editar telefone' : 'Novo telefone'} onClose={onClose}><form className="form-grid" onSubmit={(event) => { event.preventDefault(); save.mutate() }}>
    <Field label="Nome" error={fields.label}><input required value={label} onChange={(event) => setLabel(event.target.value)} /></Field>
    <Field label="Número (opcional)" error={fields.number}><input value={number} onChange={(event) => setNumber(event.target.value)} /></Field>
    <fieldset className="role-picker">
      <legend>O que este número faz</legend>
      {phoneRoles.map((option) => <label className={`role-option ${role === option.value ? 'selected' : ''}`} key={option.value}>
        <input type="radio" name="phone-role" value={option.value} checked={role === option.value} onChange={() => setRole(option.value)} />
        <strong>{option.label}</strong>
        <small>{option.description}</small>
      </label>)}
      {fields.role && <small className="field-error">{fields.role}</small>}
    </fieldset>
    {listens && <SourcePicker options={options} value={sources} onChange={setSources} />}
    {user?.is_platform_admin && <Field label="Instância Evolution" error={fields.evolution_instance}><input value={instance} onChange={(event) => setInstance(event.target.value)} /></Field>}
    <div className="form-actions"><button type="button" className="button ghost" onClick={onClose}>Cancelar</button><button className="button primary" disabled={save.isPending}>Salvar</button></div>
  </form></Modal>
}

function GroupForm({ phones, group, onClose }: { phones: Phone[]; group?: Group; onClose: () => void }) {
  const queryClient = useQueryClient()
  const { showToast } = useToast()
  const [phoneId, setPhoneId] = useState(group?.phone_id ?? phones[0]?.id ?? '')
  const [whatsappId, setWhatsappId] = useState(group?.whatsapp_id ?? '')
  const [name, setName] = useState(group?.name ?? '')
  const [participants, setParticipants] = useState(group?.participants?.toString() ?? '')
  const [isAnnounce, setIsAnnounce] = useState(group?.is_announce ?? false)
  const [botIsAdmin, setBotIsAdmin] = useState(group?.bot_is_admin ?? false)
  const [fields, setFields] = useState<Readonly<Record<string, string>>>({})
  const save = useMutation({ mutationFn: async () => {
    const base = { phone_id: phoneId, whatsapp_id: whatsappId, name: name || null, participants: participants ? Number(participants) : null, is_announce: isAnnounce, bot_is_admin: botIsAdmin }
    const result = group ? await api.PATCH('/api/groups/{group_id}', { params: { path: { group_id: group.id } }, body: base }) : await api.POST('/api/groups', { body: { ...base, status: 'active' } })
    if (!result.data) throw apiFailure(result.error, result.response)
  }, onSuccess: async () => { await queryClient.invalidateQueries({ queryKey: ['groups'] }); showToast(group ? 'Grupo atualizado.' : 'Grupo cadastrado.', 'success'); onClose() }, onError: (error) => { setFields(error instanceof ApiError ? error.fields : {}); showToast(errorMessage(error), 'error') } })
  return <Modal title={group ? 'Editar grupo' : 'Cadastrar grupo manualmente'} onClose={onClose}><form className="form-grid" onSubmit={(event: FormEvent) => { event.preventDefault(); save.mutate() }}><Field label="Telefone" error={fields.phone_id}><select required value={phoneId} onChange={(event) => setPhoneId(event.target.value)}>{phones.map((phone) => <option key={phone.id} value={phone.id}>{phone.label}</option>)}</select></Field><Field label="ID do WhatsApp" error={fields.whatsapp_id}><input required value={whatsappId} onChange={(event) => setWhatsappId(event.target.value)} /></Field><Field label="Nome" error={fields.name}><input value={name} onChange={(event) => setName(event.target.value)} /></Field><Field label="Participantes" error={fields.participants}><input type="number" value={participants} onChange={(event) => setParticipants(event.target.value)} /></Field><label className="check"><input type="checkbox" checked={isAnnounce} onChange={(event) => setIsAnnounce(event.target.checked)} />Somente admins podem enviar</label><label className="check"><input type="checkbox" checked={botIsAdmin} onChange={(event) => setBotIsAdmin(event.target.checked)} />O bot é admin</label><div className="form-actions"><button type="button" className="button ghost" onClick={onClose}>Cancelar</button><button className="button primary">Salvar</button></div></form></Modal>
}

export function PhonesGroups() {
  const { user } = useAuth()
  const canEdit = user?.role === 'admin'
  const queryClient = useQueryClient()
  const { showToast } = useToast()
  const phones = useQuery({ queryKey: ['phones'], queryFn: async () => { const result = await api.GET('/api/phones', { params: { query: { page: 1, page_size: 100 } } }); if (!result.data) throw apiFailure(result.error, result.response); return result.data.items } })
  const groups = useQuery({ queryKey: ['groups'], queryFn: async () => { const result = await api.GET('/api/groups', { params: { query: { page: 1, page_size: 200 } } }); if (!result.data) throw apiFailure(result.error, result.response); return result.data.items } })
  const bots = useQuery({ queryKey: ['bots'], queryFn: async () => { const result = await api.GET('/api/bots', { params: { query: { page: 1, page_size: 200 } } }); if (!result.data) throw apiFailure(result.error, result.response); return result.data.items } })
  const [editingPhone, setEditingPhone] = useState<Phone | 'new' | null>(null)
  const [editingGroup, setEditingGroup] = useState<Group | 'new' | null>(null)
  const [qr, setQr] = useState<{ phone: Phone; data: components['schemas']['QRCodeResponse'] } | null>(null)
  const phoneAction = useMutation({ mutationFn: async ({ phone, operation }: { phone: Phone; operation: 'sync' | 'qr' | 'connect' | 'token' | 'delete' }) => {
    if (operation === 'sync') {
      const result = await api.POST('/api/phones/{phone_id}/sync-groups', { params: { path: { phone_id: phone.id } } })
      if (!result.data) throw apiFailure(result.error, result.response)
      return { operation, phone, data: '' }
    }
    if (operation === 'token') {
      const result = await api.POST('/api/phones/{phone_id}/instance/token/sync', { params: { path: { phone_id: phone.id } } })
      if (!result.data) throw apiFailure(result.error, result.response)
      return { operation, phone, data: '' }
    }
    if (operation === 'qr' || operation === 'connect') {
      const result = operation === 'connect' ? await api.POST('/api/phones/{phone_id}/instance', { params: { path: { phone_id: phone.id } } }) : await api.GET('/api/phones/{phone_id}/qrcode', { params: { path: { phone_id: phone.id } } })
      if (!result.data) throw apiFailure(result.error, result.response)
      return { operation, phone, data: result.data }
    }
    const result = await api.DELETE('/api/phones/{phone_id}', { params: { path: { phone_id: phone.id } } })
    if (result.response.status !== 204) throw apiFailure(result.error, result.response)
    return { operation, phone, data: '' }
  }, onSuccess: async (result) => {
    if (result.operation === 'sync') showToast('Sincronização pedida; os grupos aparecem em alguns minutos.', 'success')
    if (result.operation === 'token') showToast('Token da instância sincronizado.', 'success')
    if ((result.operation === 'qr' || result.operation === 'connect') && typeof result.data === 'object') setQr({ phone: result.phone, data: result.data })
    await Promise.all([queryClient.invalidateQueries({ queryKey: ['phones'] }), queryClient.invalidateQueries({ queryKey: ['groups'] })])
  }, onError: (error) => {
    if (error instanceof ApiError && error.code === 'ALREADY_CONNECTED') { setQr(null); void queryClient.invalidateQueries({ queryKey: ['phones'] }); showToast('WhatsApp já conectado.', 'success') }
    else showToast(whatsappError(error), 'error')
  } })
  const connected = useCallback(() => { setQr(null); void queryClient.invalidateQueries({ queryKey: ['phones'] }); showToast('WhatsApp conectado.', 'success') }, [queryClient, showToast])
  if (phones.isLoading || groups.isLoading) return <Spinner label="Carregando telefones e grupos" />
  return <div><div className="page-heading"><div><h1>Telefones e grupos</h1><p>Cada número tem um papel: espelhar grupos de origem, enviar ofertas ou os dois.</p></div>{canEdit && <div className="page-actions"><button className="button ghost" onClick={() => setEditingGroup('new')}>Cadastrar grupo</button><button className="button primary" onClick={() => setEditingPhone('new')}><Plus />Novo telefone</button></div>}</div><section className="panel"><h2>Telefones</h2>{!phones.data?.length ? <EmptyState title="Nenhum telefone" description="Cadastre uma conexão do WhatsApp." /> : <div className="card-list">{phones.data.map((phone) => { const usedBy = (bots.data ?? []).filter((bot) => bot.phone_id === phone.id); const fontes = phone.mirror_sources; return <article className="management-card" key={phone.id}><div className="card-title"><div><h3>{phone.label}</h3><small>{phone.number}</small></div><div className="card-title-actions"><StatusBadge value={phone.status} /><span className={`status-badge role-${phone.role}`}>{phoneRoleLabel(phone.role)}</span>{!phone.has_instance_token && phone.evolution_instance && <span className="status-badge status-unknown">Sem token</span>}{canEdit && <Menu label={`Mais ações de ${phone.label}`} items={[{ label: 'Editar', icon: <Pencil />, onClick: () => setEditingPhone(phone) }, { label: 'Excluir', icon: <Trash2 />, danger: true, confirm: `Excluir o telefone ${phone.label}?`, actionLabel: 'Excluir', onClick: () => phoneAction.mutate({ phone, operation: 'delete' }) }]} />}</div></div>{phone.role !== 'send' && <p><strong>Espelha:</strong> {fontes.length ? `${fontes.slice(0, 3).join(', ')}${fontes.length > 3 ? ` e mais ${fontes.length - 3}` : ''}` : 'nenhum grupo escolhido'}</p>}{phone.role !== 'listen' && <p><strong>Envia para:</strong> {usedBy.length ? usedBy.map((bot) => bot.name).join(', ') : 'nenhum bot'}</p>}{phone.role === 'both' && <p className="group-warning">⚠ Este número lê e envia. Se for banido, você perde as duas coisas.</p>}<div className="card-actions">{canEdit && phone.evolution_instance && !phone.has_instance_token && <button className="button ghost" disabled={phoneAction.isPending} onClick={() => phoneAction.mutate({ phone, operation: 'token' })}>Sincronizar token</button>}{canEdit && phone.status !== 'connected' && <button className="button ghost" disabled={phoneAction.isPending} onClick={() => phoneAction.mutate({ phone, operation: 'connect' })}><QrCode />Conectar WhatsApp</button>}{!canEdit && phone.status !== 'connected' && <button className="button ghost" onClick={() => phoneAction.mutate({ phone, operation: 'qr' })}><QrCode />Ver QR code</button>}{user?.role !== 'viewer' && <button className="button ghost" onClick={() => phoneAction.mutate({ phone, operation: 'sync' })}><RefreshCw />Sincronizar grupos</button>}</div></article> })}</div>}</section><section className="panel"><h2>Grupos</h2>{canEdit && !!phones.data?.length && <GroupInviteForm phones={phones.data} />}{!groups.data?.length ? <EmptyState title="Nenhum grupo" description="Sincronize um telefone ou cadastre um grupo manualmente." /> : <div className="responsive-table"><table><thead><tr><th>Grupo</th><th>Telefone</th><th>Status</th><th>Participantes</th><th>Usado por</th><th>Aviso</th><th>Ações</th></tr></thead><tbody>{groups.data.map((group) => { const usedBy = (bots.data ?? []).filter((bot) => bot.group_ids.includes(group.id)); return <tr className={group.warning ? 'warning-row' : ''} key={group.id}><td data-label="Grupo"><strong>{group.name ?? 'Sem nome'}</strong><small>{group.whatsapp_id}</small></td><td data-label="Telefone">{phones.data?.find((phone) => phone.id === group.phone_id)?.label ?? '—'}</td><td data-label="Status"><StatusBadge value={group.status} /></td><td data-label="Participantes">{group.participants ?? '—'}</td><td data-label="Usado por">{usedBy.length ? usedBy.map((bot) => bot.name).join(', ') : 'Nenhum bot'}</td><td data-label="Aviso">{group.warning ? <div className="group-warning" role="alert">⚠ {group.warning}</div> : '—'}</td><td data-label="Ações">{canEdit && <button className="button ghost" onClick={() => setEditingGroup(group)}>Editar</button>}</td></tr> })}</tbody></table></div>}</section>{editingPhone && <PhoneForm phone={editingPhone === 'new' ? undefined : editingPhone} groups={groups.data ?? []} onClose={() => setEditingPhone(null)} />}{editingGroup && <GroupForm phones={phones.data ?? []} group={editingGroup === 'new' ? undefined : editingGroup} onClose={() => setEditingGroup(null)} />}{qr && <ConnectionPanel phone={qr.phone} initialQr={qr.data} onClose={() => setQr(null)} onConnected={connected} />}</div>
}
