const MOTIVOS: Readonly<Record<string, string>> = {
  passou_o_dia: 'Chegou há mais de um dia',
  produto_velho: 'Antiga demais (mais de 2 h na fila)',
  cupom_velho: 'Cupom antigo (mais de 20 min na fila)',
  bot_inativo: 'Bot não estava ativo',
  bot_sem_grupo: 'Bot sem grupo de destino',
  sem_link_marketplace: 'Sem link de loja',
  sem_conta_loja: 'Bot sem conta de afiliado dessa loja',
  duplicado_produto: 'Mesmo produto já enviado há pouco',
  produto_com_link_cupom: 'Produto com link de cupom',
  produto_com_link_landing: 'Link leva a uma vitrine, não ao produto',
  titulo_vitrine: 'Mensagem de vitrine, sem produto',
  titulo_igual: 'Mesmo título já enviado',
  somente_video: 'Só vídeo, sem foto',
  envio_ou_afiliado: 'Falhou no envio ou no link de afiliado',
  envio_parcial_falhou: 'Falhou em parte dos grupos',
  manual: 'Pulada à mão',
}

/** Motivo gravado pelo worker no item da esteira, em português de gente. */
export function motivoEsteira(motivo: string | null | undefined): string {
  if (!motivo) return ''
  if (!motivo.startsWith('nicho:')) return MOTIVOS[motivo] ?? motivo
  const resto = motivo.slice('nicho:'.length)
  const bloqueio = resto.match(/bloqueado: ([^)]+)\)/)
  if (bloqueio) return `Bloqueada pela palavra "${bloqueio[1]}"`
  if (resto.startsWith('fora do nicho')) return 'Fora do nicho: nenhuma palavra casou'
  if (resto.startsWith('conteúdo infantil')) return 'Conteúdo infantil bloqueado'
  if (resto.startsWith('loja ')) return 'Loja fora da lista do bot'
  return resto.charAt(0).toLocaleUpperCase('pt-BR') + resto.slice(1)
}
