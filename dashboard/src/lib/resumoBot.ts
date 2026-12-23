import type { BotSettings } from '../api/management'

type Filters = NonNullable<BotSettings['filters']>
type Pacing = NonNullable<BotSettings['pacing']>

const reais = (valor: number) => `R$ ${valor.toLocaleString('pt-BR')}`

/** Uma linha com o que o bot espelha e em que ritmo, como no Pega Oferta. */
export function resumoBot(filters: Filters, pacing: Pacing, nomeNicho: (id: string) => string): string {
  const nichos = (filters.nichos ?? []).map(nomeNicho)
  const extras = (filters.palavras_chave ?? []).length
  const palavras = `${extras} palavra${extras === 1 ? '' : 's'} extra${extras === 1 ? '' : 's'}`
  let nicho = 'Lista padrão de casa e beleza'
  if (nichos.length) nicho = extras ? `${nichos.join(', ')} + ${palavras}` : nichos.join(', ')
  else if (extras) nicho = `Só ${palavras}`
  const partes = [nicho]
  if (filters.espelho_filtra_preco) {
    if (filters.desconto_minimo > 0) partes.push(`a partir de ${filters.desconto_minimo}% de desconto`)
    if (filters.preco_maximo > 0) partes.push(`de ${reais(filters.preco_minimo || 0)} a ${reais(filters.preco_maximo)}`)
    else if (filters.preco_minimo > 0) partes.push(`a partir de ${reais(filters.preco_minimo)}`)
  }
  if ((filters.nota_minima ?? 0) > 0) partes.push(`nota mínima ${filters.nota_minima}`)
  const dia = pacing.max_ofertas_por_dia > 0 ? `${pacing.max_ofertas_por_dia} por dia` : 'sem teto diário'
  partes.push(`até ${pacing.max_ofertas_por_hora} por hora e ${dia}`)
  return partes.join(' · ')
}
