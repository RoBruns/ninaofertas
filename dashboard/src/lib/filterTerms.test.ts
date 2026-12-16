import { describe, expect, it } from 'vitest'
import { dedupeTermos, normalizarTermo } from './filterTerms'

describe('filterTerms', () => {
  it('remove curtos e duplicatas sem acento', () => {
    expect(dedupeTermos(['Sofá', 'sofa', 'ar', 'panela'])).toEqual(['Sofá', 'panela'])
  })

  it('rejeita termo curto', () => {
    expect(normalizarTermo('TV')).toBeNull()
    expect(normalizarTermo('top')).toBe('top')
  })
})
