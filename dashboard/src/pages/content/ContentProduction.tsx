import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Plus } from 'lucide-react'
import { useState } from 'react'
import { errorMessage } from '../../api/management'
import { useAuth } from '../../auth/useAuth'
import { Field, Modal, StatusBadge } from '../../components/Management'
import { PageHeader } from '../../components/v3/PageHeader'
import { Spinner } from '../../components/Spinner'
import { useToast } from '../../components/useToast'
import { v3api } from '../../v3/api'

type ContentBot = {
  id: string
  name: string
  slug: string
  status: string
  source_bot_id: string
  settings: {
    provider: string
    model: string
    aspect_ratio: string
    watermark_text: string
    base_prompt: string
    seconds: number
  }
  has_api_key: boolean
  api_key_fingerprint: string | null
}

type MirrorBot = { id: string; name: string; slug: string }

export function ContentProduction() {
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'
  const { showToast } = useToast()
  const qc = useQueryClient()
  const [creating, setCreating] = useState(false)
  const bots = useQuery({
    queryKey: ['content-bots'],
    queryFn: () => v3api.get<ContentBot[]>('/api/content/bots'),
  })
  if (bots.isLoading) return <Spinner label="Carregando produção" />
  if (bots.isError) return <div className="page-error">{errorMessage(bots.error)}</div>
  return (
    <div>
      <PageHeader
        eyebrow="Conteúdo"
        title="Produção de Conteúdo"
        description="Bots que geram vídeos curtos a partir da esteira do Espelho. Até 3 itens por dia, com aprovação."
      />
      <div className="page-heading">
        <div />
        {isAdmin && (
          <button className="button primary" type="button" onClick={() => setCreating(true)}>
            <Plus /> Novo bot de vídeo
          </button>
        )}
      </div>
      <div className="responsive-table">
        <table>
          <thead>
            <tr>
              <th>Bot</th>
              <th>Provedor</th>
              <th>Proporção</th>
              <th>Chave</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {(bots.data ?? []).map((bot) => (
              <tr key={bot.id}>
                <td data-label="Bot">
                  <Link to={`/conteudo/${bot.id}`}>
                    <strong>{bot.name}</strong>
                  </Link>
                  <small>{bot.slug}</small>
                </td>
                <td data-label="Provedor">
                  {bot.settings.provider}
                  <small>{bot.settings.model}</small>
                </td>
                <td data-label="Proporção">{bot.settings.aspect_ratio}</td>
                <td data-label="Chave">{bot.has_api_key ? 'OK' : '—'}</td>
                <td data-label="Status">
                  <StatusBadge value={bot.status} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {creating && (
        <CreateModal
          onClose={() => setCreating(false)}
          onCreated={async () => {
            setCreating(false)
            await qc.invalidateQueries({ queryKey: ['content-bots'] })
            showToast('Bot de conteúdo criado.', 'success')
          }}
        />
      )}
    </div>
  )
}

type Provider = 'agnes' | 'zhipu' | 'stub'

const MODEL_BY_PROVIDER: Record<Provider, string> = {
  agnes: 'agnes-video-2.5-flash',
  zhipu: 'cogvideox-flash',
  stub: 'stub-local',
}

type CreateModalProps = Readonly<{ onClose: () => void; onCreated: () => void }>

function CreateModal({ onClose, onCreated }: CreateModalProps) {
  const { showToast } = useToast()
  const [name, setName] = useState('')
  const [slug, setSlug] = useState('')
  const [sourceBotId, setSourceBotId] = useState('')
  const [provider, setProvider] = useState<Provider>('stub')
  const mirrorBots = useQuery({
    queryKey: ['bots-for-content'],
    queryFn: async () => {
      const page = await v3api.get<{ items: MirrorBot[] }>('/api/bots?page_size=100')
      return page.items
    },
  })
  const save = useMutation({
    mutationFn: () =>
      v3api.post('/api/content/bots', {
        name,
        slug,
        source_bot_id: sourceBotId,
        settings: {
          provider,
          model: MODEL_BY_PROVIDER[provider],
          aspect_ratio: '9:16',
          watermark_text: '',
          base_prompt:
            'Product showcase video. Keep the exact same product from the reference image. Slow camera move, clean studio light.',
          seconds: 5,
        },
      }),
    onSuccess: onCreated,
    onError: (e) => showToast(errorMessage(e), 'error'),
  })
  return (
    <Modal title="Novo bot de vídeo" onClose={onClose}>
      <form
        className="form-grid"
        onSubmit={(event) => {
          event.preventDefault()
          save.mutate()
        }}
      >
        <Field label="Nome">
          <input required value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <Field label="Slug">
          <input
            required
            value={slug}
            onChange={(e) => setSlug(e.target.value)}
            placeholder="tech-videos"
          />
        </Field>
        <Field label="Bot do Espelho (fonte)">
          <select required value={sourceBotId} onChange={(e) => setSourceBotId(e.target.value)}>
            <option value="">Escolha…</option>
            {(mirrorBots.data ?? []).map((b) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Provedor">
          <select
            value={provider}
            onChange={(e) => setProvider(e.target.value as Provider)}
          >
            <option value="stub">Stub (testes)</option>
            <option value="agnes">Agnes Video 2.5 Flash</option>
            <option value="zhipu">Zhipu CogVideoX-Flash</option>
          </select>
        </Field>
        <div className="form-actions">
          <button type="button" className="button ghost" onClick={onClose}>
            Cancelar
          </button>
          <button type="submit" className="button primary" disabled={save.isPending}>
            Criar
          </button>
        </div>
      </form>
    </Modal>
  )
}
