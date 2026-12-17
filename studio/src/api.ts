import { invoke } from '@tauri-apps/api/core'

export const agents = {
  kael: ['Kael', 'Orquestador', 691, 201, 142],
  atlas: ['Atlas', 'Planificador', 1003, 220, 140],
  kovan: ['Kovan', 'Desarrollador', 259, 454, 140],
  veyra: ['Veyra', 'Exploradora', 232, 196, 130],
  vera: ['Vera', 'Revisora', 1453, 212, 139],
  talos: ['Talos', 'Centinela', 1421, 451, 130],
} as const
export type Role = keyof typeof agents
export const roles = Object.keys(agents) as Role[]
export type Pair = { model: string; effort: string }
export type Team = Record<Role, Pair>
export type Library = {
  templates: Record<string, Team>
  saved: Record<string, Team>
  current: Team
  revision: string
  extensions: string[]
  limit: number
  installed: string
}
export type Catalog = { models: Record<string, string[]>; live: boolean }
export type Release = {
  installed: string
  status: 'current' | 'available' | 'offline'
  latest?: string
  notes?: string
}
export const preview = document.documentElement.dataset.preview
export const sandbox = preview === 'sandbox'
if (preview && location.hash) {
  sessionStorage.setItem('studio-token', location.hash.slice(1))
  history.replaceState(null, '', '/')
}

export async function rpc<T>(action: string, payload: object = {}): Promise<T> {
  const request = { action, ...payload }
  if (!preview) return invoke<T>('studio', { request })
  const response = await fetch('/api', {
    method: 'POST',
    mode: 'same-origin',
    redirect: 'error',
    credentials: 'omit',
    headers: {
      'Content-Type': 'application/json',
      Authorization: 'Bearer ' + sessionStorage.getItem('studio-token'),
    },
    body: JSON.stringify(request),
  })
  if (response.status === 403) throw new Error('Abre el enlace privado de la sesión de Studio.')
  const result = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(result.error || 'Solicitud no válida.')
  return result.data
}
export function differences(a: Team, b: Team) {
  return roles.flatMap((role) =>
    (['model', 'effort'] as const)
      .filter((key) => a[role][key] !== b[role][key])
      .map((key) => ({ role, key, from: a[role][key], to: b[role][key] })),
  )
}
export function activeName(state: Library) {
  return (
    Object.entries({ ...state.templates, ...state.saved }).find(
      ([, team]) => !differences(team, state.current).length,
    )?.[0] ?? 'Current'
  )
}
export function displayModel(id: string) {
  const match = /^openai\/gpt-([\d.]+)-(\w+)(-fast)?$/.exec(id)
  return match
    ? 'GPT-' + match[1] + ' ' + match[2][0].toUpperCase() + match[2].slice(1) + (match[3] ? ' Fast' : '')
    : id
}
