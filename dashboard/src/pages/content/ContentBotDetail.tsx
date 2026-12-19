import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { useState } from 'react'
import { getAccessToken } from '../../api/client'
import { errorMessage } from '../../api/management'
import { useAuth } from '../../auth/useAuth'
import { Field, StatusBadge } from '../../components/Management'
import { Spinner } from '../../components/Spinner'
import { useToast } from '../../components/useToast'
import { v3api } from '../../v3/api'

type Settings = {
  provider: 'agnes' | 'zhipu' | 'stub'
  model: string
  aspect_ratio: '9:16' | '1:1' | '16:9'
  watermark_text: string
  base_prompt: string
  seconds: number
}

type ContentBot = {
  id: string
  name: string
  slug: string
  status: string
  source_bot_id: string
  settings: Settings
  has_api_key: boolean
  api_key_fingerprint: string | null
}

type Job = {
  id: string
  title: string
  product_type: string
  status: string
  error_message: string | null
  has_video: boolean
  provider: string
  created_at: string
}

type JobsPage = { items: Job[]; total: number }

type Draft = { name: string; settings: Settings }

const MODEL_BY_PROVIDER: Record<Settings['provider'], string> = {
  agnes: 'agnes-video-2.5-flash',
  zhipu: 'cogvideox-flash',
  stub: 'stub-local',
}

const statusLabel: Record<string, string> = {
  queued: 'Na fila',
  generating: 'Gerando',
  pending: 'Pendente',
  approved: 'Aprovado',
  rejected: 'Reprovado',
  error: 'Erro',
}

export function ContentBotDetail() {
  const { id = '' } = useParams()
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'
  const { showToast } = useToast()
  const qc = useQueryClient()
  const bot = useQuery({
    queryKey: ['content-bot', id],
    queryFn: () => v3api.get<ContentBot>(`/api/content/bots/${id}`),
    enabled: Boolean(id),
  })
  const jobs = useQuery({
    queryKey: ['content-jobs', id],
    queryFn: () =>
      v3api.get<JobsPage>(`/api/content/jobs?content_bot_id=${id}&page_size=80`),
    enabled: Boolean(id),
    refetchInterval: 8_000,
  })
  const [draft, setDraft] = useState<Draft | null>(null)
  const [draftBotId, setDraftBotId] = useState<string | null>(null)
  const [apiKey, setApiKey] = useState('')
  const remote = bot.data
  if (remote && draftBotId !== remote.id) {
    setDraftBotId(remote.id)
    setDraft({ name: remote.name, settings: remote.settings })
  }
  const name = draft?.name ?? ''
  const settings = draft?.settings ?? null

  const save = useMutation({
    mutationFn: async () => {
      if (!draft) return
      await v3api.patch(`/api/content/bots/${id}`, {
        name: draft.name,
        settings: draft.settings,
      })
      if (apiKey.trim()) {
        await v3api.put(`/api/content/bots/${id}/credentials`, { value: apiKey.trim() })
        setApiKey('')
      }
    },
    onSuccess: async () => {
      setDraftBotId(null)
      await qc.invalidateQueries({ queryKey: ['content-bot', id] })
      showToast('Bot salvo.', 'success')
    },
    onError: (e) => showToast(errorMessage(e), 'error'),
  })

  const toggle = useMutation({
    mutationFn: (status: 'active' | 'paused') =>
      v3api.patch(`/api/content/bots/${id}`, { status }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['content-bot', id] })
      showToast('Status atualizado.', 'success')
    },
    onError: (e) => showToast(errorMessage(e), 'error'),
  })

  const approve = useMutation({
    mutationFn: (jobId: string) => v3api.post(`/api/content/jobs/${jobId}/approve`),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['content-jobs', id] })
      showToast('Vídeo aprovado.', 'success')
    },
    onError: (e) => showToast(errorMessage(e), 'error'),
  })
  const reject = useMutation({
    mutationFn: (jobId: string) => v3api.post(`/api/content/jobs/${jobId}/reject`),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['content-jobs', id] })
      showToast('Vídeo reprovado.', 'success')
    },
    onError: (e) => showToast(errorMessage(e), 'error'),
  })

  if (bot.isLoading || !settings) return <Spinner label="Carregando bot" />
  if (bot.isError || !bot.data) return <div className="page-error">{errorMessage(bot.error)}</div>

  const items = jobs.data?.items ?? []
  const cols = {
    queued: items.filter((j) => j.status === 'queued' || j.status === 'generating'),
    pending: items.filter((j) => j.status === 'pending'),
    approved: items.filter((j) => j.status === 'approved'),
    rejected: items.filter((j) => j.status === 'rejected' || j.status === 'error'),
  }

  return (
    <div>
      <div className="page-heading">
        <div>
          <Link to="/conteudo">
            <ArrowLeft /> Produção de Conteúdo
          </Link>
          <h1>{bot.data.name}</h1>
          <p>
            <StatusBadge value={bot.data.status} /> {bot.data.settings.provider} ·{' '}
            {bot.data.settings.model}
          </p>
        </div>
        <div className="page-actions">
          {isAdmin && (
            <button
              className="button ghost"
              type="button"
              onClick={() =>
                toggle.mutate(bot.data.status === 'active' ? 'paused' : 'active')
              }
            >
              {bot.data.status === 'active' ? 'Pausar' : 'Ativar'}
            </button>
          )}
          {isAdmin && (
            <button className="button primary" type="button" onClick={() => save.mutate()}>
              Salvar
            </button>
          )}
        </div>
      </div>

      <section className="panel">
        <h2>Configuração</h2>
        <div className="form-grid columns">
          <Field label="Nome">
            <input
              disabled={!isAdmin}
              value={name}
              onChange={(e) => setDraft((d) => (d ? { ...d, name: e.target.value } : d))}
            />
          </Field>
          <Field label="Provedor">
            <select
              disabled={!isAdmin}
              value={settings.provider}
              onChange={(e) => {
                const provider = e.target.value as Settings['provider']
                const model = MODEL_BY_PROVIDER[provider]
                setDraft((d) =>
                  d ? { ...d, settings: { ...d.settings, provider, model } } : d,
                )
              }}
            >
              <option value="stub">Stub (testes)</option>
              <option value="agnes">Agnes Flash</option>
              <option value="zhipu">Zhipu CogVideoX-Flash</option>
            </select>
          </Field>
          <Field label="Proporção">
            <select
              disabled={!isAdmin}
              value={settings.aspect_ratio}
              onChange={(e) =>
                setDraft((d) =>
                  d
                    ? {
                        ...d,
                        settings: {
                          ...d.settings,
                          aspect_ratio: e.target.value as Settings['aspect_ratio'],
                        },
                      }
                    : d,
                )
              }
            >
              <option value="9:16">9:16</option>
              <option value="1:1">1:1</option>
              <option value="16:9">16:9</option>
            </select>
          </Field>
          <Field label="Duração (s)">
            <input
              disabled={!isAdmin}
              type="number"
              min={4}
              max={12}
              value={settings.seconds}
              onChange={(e) =>
                setDraft((d) =>
                  d
                    ? {
                        ...d,
                        settings: { ...d.settings, seconds: Number(e.target.value) },
                      }
                    : d,
                )
              }
            />
          </Field>
          <Field label="Marca d'água" className="wide">
            <input
              disabled={!isAdmin}
              value={settings.watermark_text}
              onChange={(e) =>
                setDraft((d) =>
                  d
                    ? {
                        ...d,
                        settings: { ...d.settings, watermark_text: e.target.value },
                      }
                    : d,
                )
              }
            />
          </Field>
          <Field label="Prompt base" className="wide">
            <textarea
              disabled={!isAdmin}
              rows={4}
              value={settings.base_prompt}
              onChange={(e) =>
                setDraft((d) =>
                  d
                    ? {
                        ...d,
                        settings: { ...d.settings, base_prompt: e.target.value },
                      }
                    : d,
                )
              }
            />
          </Field>
          <Field label="Chave de API" className="wide">
            <input
              disabled={!isAdmin}
              type="password"
              autoComplete="new-password"
              placeholder={
                bot.data.has_api_key
                  ? `Salva (fp ${bot.data.api_key_fingerprint?.slice(0, 8) ?? ''}…)`
                  : 'Cole a chave (nunca exibida de novo)'
              }
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
            />
            <small>Write-only. Stub não precisa de chave.</small>
          </Field>
        </div>
      </section>

      <section className="panel">
        <h2>Fila de vídeos</h2>
        <div className="v3-kanban">
          {(
            [
              ['queued', 'Fila / gerando', cols.queued],
              ['pending', 'Pendentes', cols.pending],
              ['approved', 'Aprovados', cols.approved],
              ['rejected', 'Reprovados / erro', cols.rejected],
            ] as const
          ).map(([key, label, list]) => (
            <section className="v3-column" key={key}>
              <h2>
                {label} · {list.length}
              </h2>
              {list.map((job) => (
                <article className="v3-column-item" key={job.id}>
                  <strong>{job.title || 'Sem título'}</strong>
                  <small className="muted">
                    {statusLabel[job.status] || job.status} · {job.product_type}
                  </small>
                  {job.error_message && <small className="muted">{job.error_message}</small>}
                  {job.status === 'pending' && isAdmin && (
                    <div className="table-actions">
                      <button
                        className="button primary"
                        type="button"
                        onClick={() => approve.mutate(job.id)}
                      >
                        Aprovar
                      </button>
                      <button
                        className="button ghost"
                        type="button"
                        onClick={() => reject.mutate(job.id)}
                      >
                        Reprovar
                      </button>
                    </div>
                  )}
                  {job.status === 'approved' && (
                    <a
                      className="button ghost"
                      href={`/api/content/jobs/${job.id}/download`}
                      onClick={async (event) => {
                        event.preventDefault()
                        const token = getAccessToken()
                        const res = await fetch(`/api/content/jobs/${job.id}/download`, {
                          headers: token ? { Authorization: `Bearer ${token}` } : {},
                          credentials: 'include',
                        })
                        if (!res.ok) {
                          showToast('Falha no download.', 'error')
                          return
                        }
                        const blob = await res.blob()
                        const url = URL.createObjectURL(blob)
                        const a = document.createElement('a')
                        a.href = url
                        a.download = `${job.title || job.id}.mp4`
                        a.click()
                        URL.revokeObjectURL(url)
                      }}
                    >
                      Download
                    </a>
                  )}
                </article>
              ))}
            </section>
          ))}
        </div>
      </section>
    </div>
  )
}
