import { describe, expect, it } from 'vitest'
import { defaultSettings } from '../api/management'
import { resumoBot } from './resumoBot'

const nomes: Readonly<Record<string, string>> = { casa: 'Casa & Cozinha', pet: 'Pet' }
const nomeNicho = (id: string) => nomes[id] ?? id
const filters = defaultSettings.filters!
const pacing = defaultSettings.pacing!

describe('resumoBot', () => {
  it('sem nicho avisa da lista padrão e mostra só o ritmo', () => {
    expect(resumoBot(filters, pacing, nomeNicho)).toBe('Lista padrão de casa e beleza · até 6 por hora e 80 por dia')
  })

  it('com preço desligado no espelho não fala de desconto nem faixa', () => {
    const resumo = resumoBot({ ...filters, nichos: ['casa', 'pet'], palavras_chave: ['airfryer'] }, pacing, nomeNicho)
    expect(resumo).toBe('Casa & Cozinha, Pet + 1 palavra extra · até 6 por hora e 80 por dia')
  })

  it('junta desconto, faixa, nota e teto diário desligado', () => {
    const resumo = resumoBot(
      { ...filters, nichos: ['casa'], espelho_filtra_preco: true, desconto_minimo: 20, preco_minimo: 0, preco_maximo: 1500, nota_minima: 60 },
      { ...pacing, max_ofertas_por_dia: 0 },
      nomeNicho,
    )
    expect(resumo).toBe('Casa & Cozinha · a partir de 20% de desconto · de R$ 0 a R$ 1.500 · nota mínima 60 · até 6 por hora e sem teto diário')
  })

  it('só palavras extras e só preço mínimo', () => {
    const resumo = resumoBot({ ...filters, palavras_chave: ['a', 'b'], espelho_filtra_preco: true, desconto_minimo: 0, preco_minimo: 30, preco_maximo: 0 }, pacing, nomeNicho)
    expect(resumo).toBe('Só 2 palavras extras · a partir de R$ 30 · até 6 por hora e 80 por dia')
  })
})
