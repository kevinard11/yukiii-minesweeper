<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { createGame, move, type Action, type Cell, type Difficulty, type Game } from './api'

const difficulty = ref<Difficulty>('beginner')
const game = ref<Game>()
const pending = ref(false)
const error = ref('')
const mode = ref<Action>('reveal')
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
    receivedAt.value = performance.now()
    now.value = receivedAt.value
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : 'Koneksi gagal.'
  } finally {
    pending.value = false
  }
}

async function reset(level = difficulty.value) {
  await sync(async () => {
    const next = await createGame(level)
    difficulty.value = level
    mode.value = 'reveal'
    return next
  })
}

function act(index: number, action?: Action) {
  const current = game.value
  if (!current || finished.value) return
  const selected = action ?? (current.cells[index].state === 'revealed' ? 'reveal' : mode.value)
  return sync(() => move(current, index, selected))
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

onMounted(() => {
  ticker = setInterval(() => { now.value = performance.now() }, 200)
  void reset()
})
onUnmounted(() => clearInterval(ticker))
</script>

<template>
  <main>
    <header><span class="mark" aria-hidden="true">✷</span><h1>Minesweeper</h1></header>
    <section class="console" aria-label="Permainan Minesweeper">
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
  </main>
</template>
