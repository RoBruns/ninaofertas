/** Normalização de tags de filtro (espelha core/filter_terms.py). */

export const TERM_MIN_LEN = 3

export function semAcento(valor: string): string {
  return valor
    .normalize('NFD')
    .replace(/\p{M}/gu, '')
    .toLowerCase()
}

export function normalizarTermo(
  valor: string,
  minLen: number = TERM_MIN_LEN,
): string | null {
  const limpo = valor.trim().replace(/\s+/g, ' ')
  if (!limpo) return null
  if (semAcento(limpo).length < minLen) return null
  return limpo
}

export function dedupeTermos(
  valores: string[],
  minLen: number = TERM_MIN_LEN,
): string[] {
  const vistos = new Set<string>()
  const saida: string[] = []
  for (const bruto of valores) {
    const termo = normalizarTermo(bruto, minLen)
    if (!termo) continue
    const chave = semAcento(termo)
    if (vistos.has(chave)) continue
    vistos.add(chave)
    saida.push(termo)
  }
  return saida
}
