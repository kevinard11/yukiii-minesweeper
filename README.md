# Minesweeper

Vue menampilkan papan dan mengirim aksi. Engine Python memvalidasi aksi,
menghitung waktu dan menentukan hasil. Permainan tamu tersedia dari Enjoy
atau URL game langsung dan disimpan sementara di memori. Pengguna yang
punya izin bermain dengan akun melalui dashboard KevInside.
Progres dapat dilanjutkan, hasil menang/kalah tersimpan, dan waktu kemenangan
terbaik per tingkat kesulitan masuk ranking. Memulai papan baru saat bermain
menandai papan sebelumnya sebagai dihentikan. Waktu tetap dihitung saat
permainan aktif ditinggal atau dilanjutkan.

## Menjalankan

Butuh Docker, Python 3.11+ dan Node 22.12+ untuk DEV. Jika `python3` masih versi lama, pilih interpreter seperti `make dev PYTHON=python3.12`.

| Perintah | Fungsi |
| --- | --- |
| `make dev` | Nyalakan PostgreSQL DEV, pasang dependensi bila perlu, build UI embed, lalu jalankan FastAPI dan Vite di background. |
| `make dev-logs` | Ikuti log setup, FastAPI, dan Vite. |
| `make dev-stop` | Hentikan FastAPI, Vite, dan PostgreSQL DEV. |
| `make up` | Build dan jalankan aplikasi serta PostgreSQL di Docker. |
| `make logs` | Ikuti log Docker Compose. |
| `make down` | Hentikan stack Docker. |

Vite DEV biasanya di http://127.0.0.1:5175, FastAPI di
http://127.0.0.1:8000, dan Swagger di /docs pada FastAPI.
Docker menyajikan build Vue dan API pada http://127.0.0.1:5175.
Jalankan DEV dan Docker bergantian jika port lokal diperlukan.
Perubahan Vue di Vite terlihat lewat HMR. Untuk menyegarkan build yang dipakai
iframe, jalankan `make build`. Restart DEV jika build belum ada saat API mulai.
Shutdown mempertahankan volume PostgreSQL. DEV dan Docker memiliki volume
berbeda dan tidak memakai database KevInside.

Untuk integrasi akun, salin .env.example ke .env dan isi MINESWEEPER_PROXY_KEY
dengan nilai acak minimal 32 karakter. Misalnya buat nilai secara lokal dengan
`openssl rand -hex 32`. Pasang nilai yang sama pada backend KevInside di
environment bersangkutan. Gunakan key dan password database berbeda per
environment. Untuk instalasi selain lab lokal, ganti password bawaan dan batasi
akses layanan ke jaringan privat. Jangan commit file .env. Pengguna login di
KevInside. KevInside memvalidasi sesi, origin, CSRF, dan izin read Minesweeper
sebelum mengirim identitas lewat koneksi server ke server.
Database game menyimpan ID serta username untuk ranking dan sama sekali
tidak menerima cookie maupun secret JWT KevInside.

## Cara bermain

Klik petak untuk membuka dan klik kanan atau tekan F untuk flag. Pada layar
sentuh gunakan ikon bom dan bendera. Di kedua mode, klik angka terbuka saat
jumlah flag di sekitarnya cocok untuk membuka tetangga. Flag salah posisi
tetap bisa menyebabkan kalah. Timer mulai pada pembukaan petak pertama.

## Belajar Python lewat perintah

1. Jalankan `make test` untuk menguji aturan tanpa menjalankan server.
2. Baca `backend/app/engine.py`. `Game.reveal` menangani klik dan klik ulang angka.
   `_flood_fill` memakai deque dan set untuk membuka area kosong.
3. Coba engine di terminal:

   ```sh
   cd backend
   python3 -i -c 'from app.engine import Game, DIFFICULTIES; game = Game(DIFFICULTIES["beginner"]); game.reveal((4, 4))'
   ```

   Jalankan `len(game.revealed)`, `game.elapsed()`, atau `list(game.neighbors((4, 4)))`.
4. Baca `backend/app/main.py` untuk model Pydantic, rute API, dan snapshot
   yang menyembunyikan ranjau. Baca `backend/app/store.py` untuk transaksi
   PostgreSQL, filter kepemilikan, dan query ranking.
5. Coba permainan tamu dari halaman Enjoy atau URL game langsung. Cek kesiapan
   FastAPI dan PostgreSQL dengan `curl -fsS http://127.0.0.1:8000/api/health`.

Tampilan awal terang. Tombol tema di header berganti antara Terang dan Gelap, dan browser menyimpan pilihan selama penyimpanan lokal tersedia.
