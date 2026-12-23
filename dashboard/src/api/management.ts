import type { components } from './schema'

export type Account = components['schemas']['AccountResponse']
export type AccountCreate = components['schemas']['AccountCreate']
export type Bot = components['schemas']['BotResponse']
export type BotCreate = components['schemas']['BotCreate']
export type BotSettings = components['schemas']['BotSettings']
export type CredentialStatus = components['schemas']['CredentialStatus']
export type Group = components['schemas']['GroupResponse']
export type Niche = components['schemas']['NicheResponse']
export type Phone = components['schemas']['PhoneResponse']
export type PhoneRole = Phone['role']
export type MirrorSourceOption = components['schemas']['MirrorSourceOption']

export const phoneRoles: ReadonlyArray<Readonly<{ value: PhoneRole; label: string; description: string }>> = [
  { value: 'listen', label: 'Só espelha', description: 'Entra nos grupos de origem e lê as ofertas. Nunca envia nada.' },
  { value: 'send', label: 'Só envia', description: 'Publica as ofertas nos seus grupos. Não lê grupo de ninguém.' },
  { value: 'both', label: 'Espelha e envia', description: 'Faz as duas coisas. Se for banido, você perde a escuta e o envio juntos.' },
]

export function phoneRoleLabel(role: PhoneRole) {
  return phoneRoles.find((item) => item.value === role)?.label ?? role
}
export type Platform = components['schemas']['PlatformResponse']
export type UserResponse = components['schemas']['UserResponse']

export const defaultSettings: BotSettings = {
  schema_version: 1,
  filters: {
    preco_minimo: 20, preco_maximo: 5000, desconto_minimo: 15, espelho_filtra_preco: false, nota_minima: 0,
    lojas: [], categorias_meli: [], termos_busca: [], nichos: [], palavras_chave: [],
    bloquear_produtos: [], bloquear_termos: [], excecoes_bloqueio: [],
    origem_produtos: 'novidades', min_vendas: 100, comissao_minima_reais: 0, prioridade_loja: 'alternar',
    publico_alvo: '', classificador_publico: 'jev', relevancia_minima: 0.6,
    max_vendas: 20, max_idade_oferta_horas: 0,
    uma_loja_por_ciclo: false, ml_ignora_desconto_e_vendas: false,
    ml_categoria_dispensa_nicho: false,
  },
  pacing: {
    max_ofertas_por_ciclo: 1, intervalo_minutos_entre_ofertas: 5,
    max_ofertas_por_rajada: 3, janela_rajada_minutos: 15,
    pausa_entre_rajadas_minutos: 35, max_ofertas_por_hora: 6,
    max_ofertas_por_dia: 80, max_ofertas_globais_por_hora: 8,
    max_ofertas_globais_por_dia: 90, dedup_horas_produto: 24,
  },
  content: { recado_instagram: false, aceitar_cupons: true, aceitar_campanhas: false, cupom_venda_indireta: true, max_cupons_por_dia: 2, intervalo_cupom_minutos: 90, cupons_meli: [], produtos_meli: [], baseline_ciclos: 5, cartao_so_foto: false },
  schedule: { check_interval: 60, quiet_hours: { start: '00:00', end: '08:00' } },
  mirror: {
    enabled: true,
    source_group_names: [],
    nicho_por_fonte: {},
  },
}

export function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : 'Não foi possível concluir a solicitação.'
}
