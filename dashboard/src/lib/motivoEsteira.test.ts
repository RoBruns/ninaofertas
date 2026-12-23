import { describe, expect, it } from 'vitest'
import { motivoEsteira } from './motivoEsteira'

describe('motivoEsteira', () => {
  it('diz qual palavra bloqueou', () => {
    expect(motivoEsteira('nicho:produto fora do foco do grupo (bloqueado: geladeira)')).toBe('Bloqueada pela palavra "geladeira"')
  })

  it('traduz nicho sem palavra e motivos conhecidos', () => {
    expect(motivoEsteira('nicho:fora do nicho do grupo (nenhum termo casou)')).toBe('Fora do nicho: nenhuma palavra casou')
    expect(motivoEsteira("nicho:loja 'Amazon' não está na lista permitida")).toBe('Loja fora da lista do bot')
    expect(motivoEsteira('duplicado_produto')).toBe('Mesmo produto já enviado há pouco')
  })

  it('mostra os motivos de preço do espelho com maiúscula', () => {
    expect(motivoEsteira('nicho:desconto 9% (mínimo 20%)')).toBe('Desconto 9% (mínimo 20%)')
    expect(motivoEsteira('nicho:sem preço na mensagem')).toBe('Sem preço na mensagem')
  })

  it('mostra o texto cru quando não conhece', () => {
    expect(motivoEsteira('algo_novo')).toBe('algo_novo')
    expect(motivoEsteira(null)).toBe('')
  })
})
