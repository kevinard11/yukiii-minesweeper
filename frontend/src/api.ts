export type Difficulty = 'beginner' | 'intermediate' | 'expert'
export type Action = 'reveal' | 'flag'
export type Cell = {
  state: 'hidden' | 'revealed' | 'flagged' | 'mine' | 'exploded' | 'wrong-flag'
  number: number | null
}
export type Game = {
  id: string
  rows: number
  columns: number
  remaining: number
  status: 'ready' | 'playing' | 'won' | 'lost'
  elapsed: number
  cells: Cell[]
}

async function post(path: string, body: object): Promise<Game> {
  const response = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  const data = await response.json()
  if (!response.ok) {
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Aksi tidak dapat diproses.')
  }
  return data as Game
}

export function createGame(difficulty: Difficulty) {
  return post('/api/games', { difficulty })
}

export function move(game: Game, index: number, action: Action) {
  return post(`/api/games/${game.id}/moves`, {
    action,
    row: Math.floor(index / game.columns),
    column: index % game.columns,
  })
}
