<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { createGame, currentGame, dashboard, isAccount, isGameReady, move, ServiceUnavailableError, type Action, type Cell, type Dashboard, type Difficulty, type Game } from './api'

const difficulty = ref<Difficulty>('beginner')
const game = ref<Game>()
const pending = ref(false)
const error = ref('')
const unavailable = ref(false)
const retrying = ref(false)
const offlineDialog = ref<HTMLDialogElement | null>(null)
const outage = ref<ServiceUnavailableError>()
const summary = ref<Dashboard>()
const summaryError = ref('')
const mode = ref<Action>('reveal')
const theme = ref<'light' | 'dark'>('light')

function setTheme(next: 'light' | 'dark') {
  theme.value = next
  document.documentElement.dataset.theme = next
  try { localStorage.setItem('minesweeper-theme', next) } catch { /* penyimpanan opsional */ }
}

const now = ref(performance.now())
const receivedAt = ref(now.value)
let ticker: ReturnType<typeof setInterval>

const levels: { key: Difficulty; label: string; details: string }[] = [
  { key: 'beginner', label: 'Pemula', details: '9 × 9 · 10 ranjau' },
  { key: 'intermediate', label: 'Menengah', details: '16 × 16 · 40 ranjau' },
  { key: 'expert', label: 'Ahli', details: '16 × 30 · 99 ranjau' },
]

const finished = computed(() => game.value?.status === 'won' || game.value?.status === 'lost')
const status = computed(() => {
  if (!game.value) return pending.value ? 'Menyiapkan papan…' : 'Papan belum tersedia.'
  return {
    ready: 'Buka petak pertama untuk mulai.',
    playing: 'Temukan semua petak aman.',
    won: 'Menang! Semua petak aman terbuka.',
    lost: 'Ranjau terkena. Coba papan baru.',
  }[game.value.status]
})
const timer = computed(() => {
  const base = game.value?.elapsed ?? 0
  const seconds = base + (game.value?.status === 'playing'
    ? Math.max(0, Math.floor((now.value - receivedAt.value) / 1000))
    : 0)
  return [Math.floor(seconds / 60), seconds % 60].map(part => String(part).padStart(2, '0')).join(':')
})

async function sync(request: () => Promise<Game>) {
  if (pending.value) return
  pending.value = true
  error.value = ''
  try {
    game.value = await request()
    unavailable.value = false
    outage.value = undefined
    receivedAt.value = performance.now()
    now.value = receivedAt.value
  } catch (cause) {
    outage.value = cause instanceof ServiceUnavailableError ? cause : undefined
    unavailable.value = !!outage.value
    if (!unavailable.value) error.value = cause instanceof Error ? cause.message : 'Koneksi gagal.'
  } finally {
    pending.value = false
  }
}

async function refreshDashboard(level: Difficulty) {
  try {
    summary.value = await dashboard(level)
    summaryError.value = ''
  } catch {
    summaryError.value = 'Riwayat dan ranking tidak bisa dimuat.'
  }
}

async function reset(level = difficulty.value) {
  if (isAccount && game.value?.status === 'playing' &&
      !window.confirm('Hentikan permainan ini dan mulai papan baru?')) return
  await sync(async () => {
    const next = await createGame(level)
    difficulty.value = level
    mode.value = 'reveal'
    if (isAccount) void refreshDashboard(level)
    return next
  })
}

function act(index: number, action?: Action) {
  const current = game.value
  if (!current || finished.value) return
  const selected = action ?? (current.cells[index].state === 'revealed' ? 'reveal' : mode.value)
  return sync(async () => {
    const next = await move(current, index, selected)
    if (isAccount && (next.status === 'won' || next.status === 'lost')) {
      void refreshDashboard(difficulty.value)
    }
    return next
  })
}

function glyph(cell: Cell) {
  if (cell.state === 'revealed') return cell.number || ''
  if (cell.state === 'flagged') return '⚑'
  if (cell.state === 'wrong-flag') return '×'
  if (cell.state === 'mine' || cell.state === 'exploded') return '✷'
  return ''
}

function label(cell: Cell, index: number, columns: number) {
  const value = {
    hidden: 'tertutup', revealed: cell.number ? `angka ${cell.number}` : 'kosong',
    flagged: 'ditandai', 'wrong-flag': 'flag salah', mine: 'ranjau', exploded: 'ranjau meledak',
  }[cell.state]
  return `Baris ${Math.floor(index / columns) + 1}, kolom ${index % columns + 1}: ${value}`
}

async function loadGame() {
  if (isAccount) {
    await sync(async () => {
      const current = await currentGame()
      const next = current ?? await createGame(difficulty.value)
      difficulty.value = next.difficulty ?? difficulty.value
      void refreshDashboard(difficulty.value)
      return next
    })
  } else {
    await reset()
  }
}

async function retryGame() {
  if (retrying.value) return
  retrying.value = true
  try {
    if (await isGameReady()) await loadGame()
    if (unavailable.value) offlineDialog.value?.showModal()
  } finally {
    retrying.value = false
  }
}

onMounted(() => {
  try {
    if (localStorage.getItem('minesweeper-theme') === 'dark') setTheme('dark')
  } catch { /* pakai tema terang */ }
  ticker = setInterval(() => { now.value = performance.now() }, 200)
  void loadGame()
})
onUnmounted(() => clearInterval(ticker))
</script>

<template>
  <main>
    <header>
      <span class="mark" aria-hidden="true">✷</span><h1>Minesweeper</h1>
      <button type="button" class="theme-toggle" :aria-pressed="theme === 'dark'"
        aria-label="Tema gelap" @click="setTheme(theme === 'light' ? 'dark' : 'light')">
        <span aria-hidden="true">{{ theme === 'light' ? '☀' : '☾' }}</span>
        {{ theme === 'light' ? 'Terang' : 'Gelap' }}
      </button>
    </header>
    <section v-if="unavailable" class="console offline-game" aria-labelledby="offline-game-title">
      <span class="mark" aria-hidden="true">⚑</span>
      <h2 id="offline-game-title" role="alert">{{ outage?.accountConfig ? 'Koneksi akun Minesweeper perlu diperiksa' : 'Minesweeper sedang tidak tersedia' }}</h2>
      <p v-if="outage?.accountConfig">{{ outage.message }}</p>
      <p v-else-if="isAccount">Progres yang sudah tersimpan bisa dilanjutkan saat layanan kembali.</p>
      <p v-else>Papan tamu tersimpan sementara. Memuat ulang akan membuka papan baru.</p>
      <button type="button" class="new-game" :disabled="retrying" @click="retryGame">
        {{ retrying ? 'Memeriksa layanan…' : 'Coba lagi' }}
      </button>
      <dialog ref="offlineDialog" aria-labelledby="offline-dialog-title">
        <h2 id="offline-dialog-title">{{ outage?.accountConfig ? 'Koneksi akun perlu diperiksa' : 'Minesweeper belum siap' }}</h2>
        <p>{{ outage?.message ?? 'Layanan masih belum bisa dihubungi. Coba lagi beberapa saat lagi.' }}</p>
        <button type="button" autofocus @click="offlineDialog?.close()">Tutup</button>
      </dialog>
    </section>
    <section v-else class="console" aria-label="Permainan Minesweeper">
      <div class="toolbar">
        <div class="stats">
          <div><span>Sisa flag</span><strong>{{ game?.remaining ?? '–' }}</strong></div>
          <div><span>Waktu</span><strong>{{ timer }}</strong></div>
        </div>
        <label class="difficulty">Kesulitan
          <select :value="difficulty" :disabled="pending"
            @change="reset(($event.target as HTMLSelectElement).value as Difficulty)">
            <option v-for="level in levels" :key="level.key" :value="level.key">
              {{ level.label }} · {{ level.details }}
            </option>
          </select>
        </label>
        <button class="new-game" :disabled="pending" @click="reset()">Game baru</button>
      </div>
      <div class="controls">
        <div role="group" aria-label="Mode klik">
          <button class="mode-button" aria-label="Mode buka petak" :aria-pressed="mode === 'reveal'" @click="mode = 'reveal'">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <circle cx="10" cy="14" r="6.5" fill="currentColor" />
              <path d="m14.5 9.5 2-2V5.8a1.8 1.8 0 0 1 1.8-1.8H20m0-2v1m2 2h-1" />
            </svg>
          </button>
          <button class="mode-button" aria-label="Mode flag" :aria-pressed="mode === 'flag'" @click="mode = 'flag'">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M5 21V4m0 1c5-4 9 3 14-1v11c-5 4-9-3-14 1" />
            </svg>
          </button>
        </div>
        <p role="status" :class="game?.status">{{ status }}</p>
      </div>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <div v-if="game" class="board-scroll">
        <div class="board" role="group" aria-label="Papan ranjau" :style="{ '--cols': game.columns }">
          <button v-for="(cell, index) in game.cells" :key="game.id + ':' + index" class="cell"
            :class="cell.state" :data-number="cell.number" :aria-label="label(cell, index, game.columns)"
            :aria-disabled="finished || pending"
            @click="act(index)" @contextmenu.prevent="act(index, 'flag')" @keydown.f.prevent="act(index, 'flag')">
            {{ glyph(cell) }}
          </button>
        </div>
      </div>
      <p class="hint">Klik kanan atau tekan F pada petak untuk flag. Klik angka lagi saat jumlah flag di sekitarnya cocok, dalam kedua mode.</p>
    </section>
    <section v-if="isAccount && !unavailable" class="results" aria-label="Hasil permainan akun">
      <h2>Statistik dan riwayat</h2>
      <p v-if="summaryError" role="alert">{{ summaryError }}</p>
      <template v-if="summary">
        <p>{{ summary.statistics.total }} permainan · {{ summary.statistics.wins }} menang ·
          {{ summary.statistics.losses }} kalah · {{ summary.statistics.abandoned }} dihentikan</p>
        <ul v-if="summary.history.length">
          <li v-for="(entry, index) in summary.history" :key="index">
            {{ levels.find(level => level.key === entry.difficulty)?.label }} ·
            {{ { won: 'Menang', lost: 'Kalah', abandoned: 'Dihentikan' }[entry.status] }} ·
            {{ entry.elapsed }} detik
          </li>
        </ul>
        <p v-else>Belum ada riwayat.</p>
        <h2>Ranking · {{ levels.find(level => level.key === difficulty)?.label }}</h2>
        <ol v-if="summary.ranking.length">
          <li v-for="(entry, index) in summary.ranking" :key="index">
            {{ entry.username }} · {{ entry.elapsed }} detik
          </li>
        </ol>
        <p v-else>Belum ada kemenangan untuk kesulitan ini.</p>
      </template>
    </section>
  </main>
</template>
