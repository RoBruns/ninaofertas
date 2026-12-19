import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiFailure } from '../../api/client'
import { errorMessage } from '../../api/management'
import { Field } from '../../components/Management'
import { PageHeader } from '../../components/v3/PageHeader'
import { Spinner } from '../../components/Spinner'
import { useToast } from '../../components/useToast'
import { v3api } from '../../v3/api'

type FeedSource = {
  id: string
  slug: string
  name: string
  kind: string
  url: string
  enabled: boolean
  last_collected_at: string | null
  last_error: string | null
  total_collected: number
}

type SyncResult = {
  fontes: number
  lidas: number
  novas: number
  detalhes?: Array<{
    slug: string
    catalogadas?: number
    enfileiradas?: number
    aviso?: string
    erro?: string
  }>
}

function fmtWhen(iso: string | null) {
  if (!iso) return 'nunca'
  try {
    return new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
  } catch {
    return iso
  }
}

export function FontesEspelho() {
  const { showToast } = useToast()
  const qc = useQueryClient()
  const [rssName, setRssName] = useState('')
  const [rssUrl, setRssUrl] = useState('')

  const feeds = useQuery({
    queryKey: ['v3-sources'],
    queryFn: () => v3api.get<FeedSource[]>('/api/v3/sources'),
  })

  const toggle = useMutation({
    mutationFn: ({ id, enabled }: { id: string; enabled: boolean }) =>
      v3api.patch<FeedSource>(`/api/v3/sources/${id}`, { enabled }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['v3-sources'] })
    },
    onError: (e) => showToast(errorMessage(e), 'error'),
  })

  const sync = useMutation({
    mutationFn: () => v3api.post<SyncResult>('/api/v3/sources/sync'),
    onSuccess: async (data) => {
      await qc.invalidateQueries({ queryKey: ['v3-sources'] })
      await qc.invalidateQueries({ queryKey: ['v3-esteira'] })
      await qc.invalidateQueries({ queryKey: ['v3-offers'] })
      await qc.invalidateQueries({ queryKey: ['v3-coupons'] })
      const aviso = data.detalhes?.map((d) => d.aviso || d.erro).filter(Boolean)[0]
      const cat = data.detalhes?.reduce((n, d) => n + (d.catalogadas || 0), 0) ?? 0
      showToast(
        data.novas
          ? `Esteira +${data.novas}. Catálogo +${cat}.`
          : aviso || `Lidas ${data.lidas}. Catálogo +${cat}. Esteira sem item enviável.`,
        data.novas ? 'success' : 'info',
      )
    },
    onError: (e) => showToast(errorMessage(e), 'error'),
  })

  const addRss = useMutation({
    mutationFn: () =>
      v3api.post<FeedSource>('/api/v3/sources', {
        name: rssName,
        url: rssUrl,
        kind: 'rss',
        enabled: true,
      }),
    onSuccess: async () => {
      setRssName('')
      setRssUrl('')
      await qc.invalidateQueries({ queryKey: ['v3-sources'] })
      showToast('RSS adicionado e ligado.', 'success')
    },
    onError: (e) => showToast(errorMessage(e), 'error'),
  })

  const mirror = useQuery({
    queryKey: ['mirror-sources'],
    queryFn: async () => {
      const result = await api.GET('/api/phones/mirror-sources')
      if (!result.data) throw apiFailure(result.error, result.response)
      return result.data
    },
  })

  if (feeds.isLoading) return <Spinner label="Carregando fontes" />
  if (feeds.isError) return <div className="page-error">{errorMessage(feeds.error)}</div>

  return (
    <div>
      <PageHeader
        eyebrow="Fontes"
        title="Fontes & espelho"
        description="Coleta → aparece em Ofertas. Com bot ativo + telefone + link de loja, cai na Esteira e dispara sozinho."
        actions={
          <button
            className="button primary"
            type="button"
            disabled={sync.isPending}
            onClick={() => sync.mutate()}
          >
            {sync.isPending ? 'Sincronizando…' : 'Sincronizar agora'}
          </button>
        }
      />

      <section className="panel">
        <h2>Biblioteca BR</h2>
        <p className="muted">
          Ligar = coletor a cada ~45s. Oferta com link de loja vira pending na Esteira para cada bot ativo.
        </p>
        <div className="v3-grid">
          {(feeds.data ?? []).map((src) => (
            <article className="v3-card" key={src.id}>
              <div className="v3-card-body">
                <span className="v3-chip">{src.kind}</span>
                <h3>{src.name}</h3>
                <p className="muted" style={{ margin: 0, fontSize: '0.82rem', wordBreak: 'break-all' }}>
                  {src.url}
                </p>
                <small className="muted">
                  última: {fmtWhen(src.last_collected_at)} · {src.total_collected} na fila
                </small>
                {src.last_error ? (
                  <small style={{ color: 'var(--red-ink)' }}>{src.last_error}</small>
                ) : null}
                <label className="check">
                  <input
                    type="checkbox"
                    checked={src.enabled}
                    disabled={toggle.isPending}
                    onChange={(e) => toggle.mutate({ id: src.id, enabled: e.target.checked })}
                  />
                  {src.enabled ? 'Ligada' : 'Desligada'}
                </label>
              </div>
            </article>
          ))}
        </div>
      </section>

      <section className="panel">
        <h2>RSS customizado</h2>
        <div className="form-grid columns">
          <Field label="Nome">
            <input value={rssName} onChange={(e) => setRssName(e.target.value)} maxLength={80} />
          </Field>
          <Field label="URL do feed">
            <input value={rssUrl} onChange={(e) => setRssUrl(e.target.value)} placeholder="https://…" />
          </Field>
        </div>
        <div className="form-actions">
          <button
            className="button primary"
            type="button"
            disabled={addRss.isPending || rssName.trim().length < 2 || rssUrl.trim().length < 8}
            onClick={() => addRss.mutate()}
          >
            Adicionar RSS
          </button>
        </div>
      </section>

      <section className="panel">
        <h2>Espelho WhatsApp</h2>
        <p className="muted">
          Grupos lidos pelos números que espelham. Para mudar, edite o número em <Link to="/telefones">Telefones</Link>.
        </p>
        {mirror.isLoading ? (
          <Spinner label="Carregando origens" />
        ) : mirror.isError ? (
          <div className="page-error">{errorMessage(mirror.error)}</div>
        ) : mirror.data?.length ? (
          <ul>
            {mirror.data.map((item) => (
              <li key={`${item.phone_id}-${item.name}`}>
                {item.name} <small className="muted">· {item.phone_label}</small>
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted">Nenhum número espelhando.</p>
        )}
      </section>
    </div>
  )
}
