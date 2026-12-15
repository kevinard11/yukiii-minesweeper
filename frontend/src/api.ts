export type Difficulty = 'beginner' | 'intermediate' | 'expert'
export type Action = 'reveal' | 'flag'
export type Cell = {
  state: 'hidden' | 'revealed' | 'flagged' | 'mine' | 'exploded' | 'wrong-flag'
  number: number | null
}
export type Game = {
  id: string
  difficulty: Difficulty | null
  rows: number
  columns: number
  remaining: number
  status: 'ready' | 'playing' | 'won' | 'lost'
  elapsed: number
  cells: Cell[]
}

export type Dashboard = {
  statistics: { total: number; wins: number; losses: number; abandoned: number }
  history: { difficulty: Difficulty; status: 'won' | 'lost' | 'abandoned'; elapsed: number }[]
  ranking: { username: string; elapsed: number }[]
}

const embedded = location.pathname.startsWith('/apps/minesweeper/')
export const isAccount = embedded && new URLSearchParams(location.search).get('account') === '1'
const prefix = embedded ? `/api/minesweeper/${isAccount ? 'account' : 'casual'}` : '/api'

export class ServiceUnavailableError extends Error {
  constructor(public readonly accountConfig = false) {
    super(accountConfig
      ? 'Koneksi akun KevInside dan Minesweeper belum siap. Periksa konfigurasi integrasi akun.'
      : 'Layanan masih belum bisa dihubungi. Coba lagi beberapa saat lagi.')
  }
}

async function gameFetch(path: string, options: RequestInit): Promise<Response> {
  let response: Response
  try {
    response = await fetch(path, options)
  } catch {
    throw new ServiceUnavailableError()
  }
  if (response.status >= 500) {
    const detail = await response.json().catch(() => null)
    throw new ServiceUnavailableError(detail?.code === 'minesweeper_account_unconfigured')
  }
  return response
}

async function request<T>(path: string, body?: object): Promise<T> {
  const options: RequestInit = { cache: 'no-store' }
  if (body) {
    const headers = new Headers({ 'Content-Type': 'application/json' })
    if (isAccount) {
      const session = await gameFetch('/session', { cache: 'no-store' })
      const data = session.ok ? await session.json() : {}
      if (typeof data.csrf_token !== 'string' || !data.csrf_token) {
        throw new Error('Sesi KevInside berakhir. Silakan login kembali.')
      }
      headers.set('X-CSRF-Token', data.csrf_token)
    }
    Object.assign(options, { method: 'POST', headers, body: JSON.stringify(body) })
  }
  const response = await gameFetch(prefix + path, options)
  const data = await response.json()
  if (!response.ok) {
    const message = data.detail || data.error
    throw new Error(typeof message === 'string' ? message : 'Aksi tidak dapat diproses.')
  }
  return data as T
}

export function createGame(difficulty: Difficulty) {
  return request<Game>('/games', { difficulty })
}

export function currentGame() {
  return request<Game | null>('/current')
}

export function dashboard(difficulty: Difficulty) {
  return request<Dashboard>(`/dashboard?difficulty=${difficulty}`)
}

export function move(game: Game, index: number, action: Action) {
  return request<Game>(`/games/${game.id}/moves`, {
    action, row: Math.floor(index / game.columns), column: index % game.columns,
  })
}

export async function isGameReady(): Promise<boolean> {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), 4000)
  try {
    const response = await fetch(embedded ? '/apps/minesweeper/ready' : '/api/health', {
      cache: 'no-store',
      signal: controller.signal,
    })
    return embedded ? response.status === 204 : response.ok
  } catch {
    return false
  } finally {
    clearTimeout(timeout)
  }
}
