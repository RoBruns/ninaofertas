import { describe, expect, it } from 'vitest'
import { montarLegendaCupom, templateAPartirDaMensagem } from './cupomArte'

const base = {
  codigo: 'DESCONTO',
  loja: 'mercadolivre',
  arroba: '@ninamegaofertas',
}

describe('link do cupom', () => {
  it('troca o meli.la de outro afiliado pelo link da loja', () => {
    const texto = montarLegendaCupom({
      ...base,
      template: [
        '🎟️ CUPOM NOVO — {loja}',
        '',
        'Código: {codigo}',
        '👉 Resgate aqui: https://meli.la/2Eh5duu',
        '',
        'Via @ninamegaofertas',
      ].join('\n'),
      link: 'https://meli.la/nina-loja',
    })
    expect(texto).toContain('https://meli.la/nina-loja')
    expect(texto).not.toContain('2Eh5duu')
    expect(texto).toContain('DESCONTO')
    expect(texto).toContain('Mercado Livre')
  })

  it('sem link da loja não deixa o endereço do grupo', () => {
    const texto = montarLegendaCupom({
      ...base,
      template: 'Código: {codigo}\n👉 https://meli.la/2Eh5duu',
      link: '',
    })
    expect(texto).not.toContain('meli.la')
    expect(texto).toContain('DESCONTO')
  })

  it('ao salvar, o link alheio vira variável', () => {
    const template = templateAPartirDaMensagem(
      'Resgate aqui: https://meli.la/2Eh5duu\nVia @ninamegaofertas',
      { ...base, link: 'https://meli.la/nina-loja' },
    )
    expect(template).toContain('{link}')
    expect(template).not.toContain('2Eh5duu')
  })
})
