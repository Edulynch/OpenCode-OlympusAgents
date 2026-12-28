import type { TextKey } from './i18n'

export class StudioError extends Error {
  constructor(readonly key: TextKey) {
    super(key)
  }
}

export const agents = {
  kael: ['Kael', 691, 201, 142],
  atlas: ['Atlas', 1003, 220, 140],
  kovan: ['Kovan', 259, 454, 140],
  veyra: ['Veyra', 232, 196, 130],
  vera: ['Vera', 1453, 212, 139],
  talos: ['Talos', 1421, 451, 130],
} as const
export type Role = keyof typeof agents
export const roles = Object.keys(agents) as Role[]
export type Pair = { model: string; effort: string }
export type Team = Record<Role, Pair>
export type Library = {
  templates: Record<string, Team>
  saved: Record<string, Team>
  current: Team
  previous?: Team | null
  revision: string
  extensions: string[]
  limit: number
  installed: string
  catalog?: Catalog
}
export type Catalog = { models: Record<string, string[]>; live: boolean }
export type Release = {
  installed: string
  status: 'current' | 'available' | 'offline'
  latest?: string
  notes?: string
}
export const sandbox = document.documentElement.dataset.preview === 'sandbox'
if (location.hash) {
  sessionStorage.setItem('studio-token', location.hash.slice(1))
  history.replaceState(null, '', '/')
}

export async function rpc<T>(action: string, payload: object = {}): Promise<T> {
  const request = { action, ...(action === 'close' ? {} : { platform: 'opencode' }), ...payload }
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
  if (response.status === 403) throw new StudioError('privateLink')
  if (response.status === 409) throw new StudioError('newVersion')
  if (response.status === 423) throw new StudioError('updateBusy')
  if (response.status === 410) throw new StudioError('closed')
  if (response.status === 422) {
    if (action === 'save') throw new StudioError('saveError')
    if (action === 'validate') throw new StudioError('validateError')
    if (action === 'apply') throw new StudioError('applyError')
    throw new StudioError('operationError')
  }
  if (!response.ok) throw new StudioError(response.status === 400 ? 'invalid' : 'requestError')
  const result = await response.json()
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
