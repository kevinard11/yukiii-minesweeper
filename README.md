# Minesweeper

Game lokal dengan Vue 3 + TypeScript dan FastAPI. Aturan permainan dan timer
ada di Python. Browser mengirim koordinat aksi dan menggambar papan yang
dikembalikan API. Sesi disimpan di memori dan hilang saat backend direstart.

## Menjalankan

Perlu Python 3.9+ dan Node 22.12+ (atau Node LTS yang lebih baru).

```sh
make dev     # memasang dependensi bila perlu, lalu menjalankan FastAPI dan Vite
```

Buka alamat Vite yang tercetak di terminal (biasanya http://localhost:5173).
Tekan Ctrl+C atau jalankan `make dev-stop` dari terminal kedua di folder repo
untuk menghentikan sesi development. Target `make setup`, `make backend`, dan
`make frontend` juga bisa dijalankan terpisah.
Backend menyediakan Swagger di http://127.0.0.1:8000/docs. Vite meneruskan
request /api ke FastAPI agar browser memakai origin frontend yang sama.

## Cara bermain

Pilih kesulitan, lalu buka petak pertama. Petak itu aman dan timer mulai.
Klik kanan atau tekan F saat petak fokus untuk memberi flag. Di layar sentuh
gunakan ikon bendera untuk menandai petak dan ikon bom untuk membuka petak.
Dalam kedua mode, klik lagi angka yang sudah terbuka ketika jumlah flag di
sekelilingnya cocok. Semua tetangga lain akan dibuka. Jika
jumlah flag cocok tetapi posisinya keliru, membuka ranjau tetap membuat kalah.
Timer berhenti saat menang atau kalah. Anda menang setelah semua petak aman terbuka.

## Belajar Python lewat perintah

1. Jalankan `make test`. Tes aturan permainan memakai random seed dan jam yang
   dapat dikendalikan, sehingga tidak bergantung pada keberuntungan atau tidur.
2. Buka `backend/app/engine.py`. `BoardSize` adalah dataclass untuk konfigurasi.
   `Game.reveal` mengatur klik biasa dan klik ulang angka. `neighbors`
   menggunakan `yield` untuk memberikan koordinat tetangga yang masih di papan.
3. Jalankan `cd backend && python3 -i -c 'from app.engine import Game, DIFFICULTIES; game = Game(DIFFICULTIES["beginner"]); game.reveal((4, 4))'`.
   Di prompt Python, coba `game.adjacent_mines((4, 4))`, `len(game.revealed)`,
   dan `game.elapsed()`. Keluar dengan `exit()`. Koordinat dimulai dari 0.
4. Baca `_flood_fill`. `deque` adalah antrean. Set menandai petak yang sudah
   dibuka. Tetangga dimasukkan ke antrean hanya dari petak kosong.
5. Buka `backend/app/main.py`. Model Pydantic memvalidasi JSON. FastAPI
   memanggil engine dan `snapshot` menyusun jawaban tanpa mengirim posisi ranjau
   yang tersembunyi. Coba API dari Swagger atau terminal:

```sh
curl -sS http://127.0.0.1:8000/api/games \
  -H 'Content-Type: application/json' -d '{"difficulty":"beginner"}'
# Ganti ID_GAME dengan id dari respons pertama.
curl -sS http://127.0.0.1:8000/api/games/ID_GAME/moves \
  -H 'Content-Type: application/json' -d '{"action":"reveal","row":4,"column":4}'
```

`make build` memeriksa TypeScript dan menghasilkan frontend/dist.
