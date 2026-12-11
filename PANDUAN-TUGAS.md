# Panduan Mengerjakan Tugas Vercel PaaS (langkah demi langkah)

Batas pengumpulan: **Sabtu, 12 Desember 2026, 23:00 WIB** (LMS Mentari)

Checklist 5 ketentuan wajib:
- [ ] 1. Vercel terhubung ke GitHub, push ke `main` = deploy produksi otomatis
- [ ] 2. Bisa diakses publik di `*.vercel.app`
- [ ] 3. Satu perubahan di branch terpisah → preview deployment → di-merge ke `main`
- [ ] 4. Database Postgres (Supabase) dari Vercel Marketplace terhubung, bisa tambah produk (di `/admin`) & tampil produk (di halaman toko)
- [ ] 5. Kredensial hanya di environment variable Vercel, tidak ada di kode/GitHub

> **Tips screenshot:** setiap screenshot wajib memperlihatkan **nama akun Vercel atau GitHub**.
> Ambil screenshot **satu layar penuh** (tombol `Windows + Shift + S` → pilih layar penuh) supaya nama akun di pojok terlihat.
> Simpan semua screenshot di satu folder, misalnya `screenshot-tugas/`.

---

## Langkah 1 — Upload ke GitHub

1. Extract zip, buka folder `umkm-katalog` di VS Code.
2. Buat repo baru di **github.com/new** (akun `imutshila5-boop`):
   - Repository name: `umkm-katalog`
   - **Public** (supaya dosen bisa membuka)
   - Jangan centang "Add a README file" → **Create repository**
3. Di terminal VS Code (posisi di folder `umkm-katalog`):

```bash
git init
git add .
git commit -m "Aplikasi toko Roti & Kue Shila"
git branch -M main
git remote add origin https://github.com/imutshila5-boop/umkm-katalog.git
git push -u origin main
```

4. Buka repo di GitHub, pastikan **tidak ada file `.env`** di sana (hanya `.env.example`).

## Langkah 2 — Deploy ke Vercel (deploy pertama)

1. vercel.com → **Add New → Project** → pilih repo **`umkm-katalog`** → **Import**.
2. Project Name: `roti-kue-shila` (atau nama lain yang kamu suka — ini jadi alamat `roti-kue-shila.vercel.app`).
3. Root Directory: **biarkan `./`** (jangan diubah). Framework: biarkan, Vercel mendeteksi FastAPI.
4. Klik **Deploy**.
5. Setelah selesai, buka URL-nya. Halaman tampil tapi bagian Menu menunjukkan
   **"Menu belum bisa dimuat"** — ini **normal**, database belum dipasang.

## Langkah 3 — Pasang database Supabase dari Marketplace

1. Di project `roti-kue-shila`, buka tab **Storage** → **Create Database** (atau **Marketplace Database Providers**).
2. Pilih **Supabase** → **Continue**.
3. Isi:
   - Region: pilih **Singapore** (paling dekat dengan Indonesia)
   - Plan: **Free**
   - Nama database/project: `roti-kue-shila-db`
4. **Create** → saat diminta **Connect Project**, pilih project `roti-kue-shila`,
   centang environment **Production, Preview, Development** → **Connect**.
5. Cek **Settings → Environment Variables**: sudah ada `POSTGRES_URL`, `POSTGRES_URL_NON_POOLING`, `SUPABASE_URL`, dan beberapa variabel lain dari Supabase.
   Kamu tidak perlu mengetik kredensial apa pun.

> Kalau sebelumnya kamu sempat memasang **Neon** di project ini, lepaskan dulu (Storage → pilih database Neon → **Disconnect**),
> karena aplikasi mendahulukan `DATABASE_URL` dari Neon. Cukup pakai satu database saja.

📸 **Screenshot A** — tab Storage yang menunjukkan database Supabase terhubung ke project.
📸 **Screenshot B** — halaman Settings → Environment Variables. **Nilainya harus tersamar** (tampil `••••`). Jangan klik ikon mata/"reveal".

## Langkah 4 — Redeploy supaya database terbaca

Environment variable baru hanya dipakai oleh deployment **baru**. Cara paling rapi (sekaligus menambah riwayat push untuk rubrik):

1. Di VS Code, buka `app/main.py`, ubah sedikit tagline, misalnya:
   `STORE_HOURS = "Senin – Sabtu, 06.30 – 19.00"`
2. Push:

```bash
git add .
git commit -m "Ubah jam buka toko"
git push
```

3. Tab **Deployments** di Vercel otomatis memunculkan deployment baru (Production). Tunggu sampai **Ready**.
4. Buka `https://roti-kue-shila.vercel.app/admin` → tambahkan **5–6 produk lewat formulir "Tambah produk"** dengan foto dan kategori berbeda (jangan diisi manual dari dashboard Neon).
5. Buka `https://roti-kue-shila.vercel.app` → produk tampil di bagian **Menu**. Coba pesan: tekan **Tambah** di 2 menu, isi form pemesanan, tekan **Kirim Pesanan** → WhatsApp terbuka dengan rincian pesanan ke nomor 0896-3739-6581, dan pesanan muncul di `/admin` bagian **Pesanan masuk**.
6. Buka `https://roti-kue-shila.vercel.app/health` → harus muncul `"status":"ok"` dan `"database":"connected"`.

📸 **Screenshot C** — halaman toko bagian **Menu** yang menampilkan produk dari database (alamat URL di browser terlihat).
📸 **Screenshot C2** — halaman `/admin`: form tambah produk + daftar produk + pesanan masuk.
📸 **Screenshot D** — halaman `/health` (alamat URL terlihat).

## Langkah 5 — Preview deployment dari branch terpisah

Perubahan: menambahkan tombol **Edit** dan **Hapus** di setiap produk pada halaman `/admin`
(supaya produk yang salah input bisa diperbaiki atau dihapus).

File yang berubah (sudah ada di zip terbaru):
- `app/db.py` — fungsi `update_product()` dan `delete_product()`, kolom `updated_at`
- `app/main.py` — route `POST /products/{id}/edit` dan `POST /products/{id}/delete`, mode edit di `/admin?edit=<id>`
- `app/templates/admin.html` — tombol Edit & Hapus, form berubah jadi "Edit produk"
- `app/templates/index.html` — URL foto diberi versi (`?v=`) supaya foto yang diganti langsung berubah

1. Buat branch baru **dulu** (posisi di folder `umkm-katalog`):

```bash
git checkout -b fitur-edit-hapus-produk
```

2. **Timpa** 4 file di atas (dan boleh juga `README.md`, `PANDUAN-TUGAS.md`) dengan file dari zip terbaru.

3. Push branch-nya (bukan ke main):

```bash
git add .
git commit -m "Tambah fitur edit dan hapus produk"
git push -u origin fitur-edit-hapus-produk
```

4. Di Vercel → **Deployments**, muncul deployment baru berlabel **Preview** dengan branch `fitur-edit-hapus-produk` dan **URL sendiri** (beda dari URL produksi).
   Buka URL preview itu + `/admin` → tombol **Edit** dan **Hapus** sudah ada, sedangkan di `/admin` URL produksi **belum ada**.
5. Coba di URL preview: klik **Edit** pada produk yang salah input → perbaiki → **Simpan perubahan**.

📸 **Screenshot E** — daftar Deployments yang memperlihatkan deployment **Preview** (branch `fitur-edit-hapus-produk`) dan **Production**.
📸 **Screenshot F** — halaman `/admin` di **URL preview** dengan tombol Edit & Hapus (alamat URL preview terlihat).

> Catatan: environment variable Supabase berlaku untuk **Production and Preview**, jadi URL preview memakai database yang sama — produk yang ada di produksi juga terlihat di preview.

## Langkah 6 — Gabungkan ke main (produksi)

1. Buka repo di GitHub → muncul tombol kuning **Compare & pull request** → klik.
2. Judul: `Tambah fitur edit dan hapus produk` → **Create pull request**.
   (Di halaman PR, bot Vercel menampilkan link preview — bagus untuk screenshot tambahan.)
3. Klik **Merge pull request** → **Confirm merge**.
4. Vercel otomatis deploy ulang **Production**. Setelah Ready, buka `/admin` di URL produksi → tombol Edit & Hapus sudah muncul, dan **produk serta pesanan lama masih ada** (data tetap ada setelah deploy ulang ✔ rubrik Database skor 4).
5. Kembali ke laptop:

```bash
git checkout main
git pull
```

📸 **Screenshot G** — Deployments yang menunjukkan **beberapa** deployment Production (riwayat push) + Preview.
📸 **Screenshot H** (opsional) — halaman Pull Request yang sudah di-merge, ada komentar preview dari Vercel.

## Yang dikumpulkan ke LMS Mentari

1. **URL produksi**: `https://roti-kue-shila.vercel.app`
   **URL preview**: salin dari deployment Preview branch `fitur-edit-hapus-produk` (Deployments → klik deployment Preview → Domains)
2. **Repository GitHub**: `https://github.com/imutshila5-boop/umkm-katalog`
3. **Laporan PDF** 3–5 halaman: `CC-Vercel-241011700108-Shila Rahmah.pdf`

⚠ Aplikasi dan database **jangan dihapus** sampai nilai diumumkan.

## Penjelasan konfigurasi (siap-siap ditanya dosen)

| Pertanyaan | Jawaban singkat |
|---|---|
| Kenapa tidak ada `vercel.json`? | Vercel otomatis mengenali FastAPI dari `app/main.py` yang berisi `app = FastAPI()`. Dependensi dibaca dari `requirements.txt`. |
| Aplikasi jalan di mana? | Sebagai **Vercel Function** (serverless). Vercel yang mengurus server, Python, scaling, HTTPS. |
| Dari mana aplikasi tahu alamat database? | Dari environment variable `POSTGRES_URL` yang dipasang otomatis oleh integrasi Supabase (kode juga menerima `DATABASE_URL` dari Neon). Kode hanya memanggil `os.getenv(...)`, tidak ada password di kode. |
| Kenapa ada fungsi `clean_url()`? | Alamat dari Supabase memuat parameter `supa=base-pooler.x` yang ditolak library psycopg, jadi parameter itu dibuang sebelum koneksi. |
| Kenapa tabel diberi Row Level Security (RLS)? | Supabase juga membuka API publik untuk setiap tabel. RLS tanpa policy menutup akses itu, sedangkan aplikasi tetap bisa membaca & menulis karena terhubung sebagai pemilik tabel. Data pesanan pelanggan (nama, HP, alamat) jadi tidak bisa diintip lewat API publik. |
| Kenapa `.env` tidak ada di GitHub? | Tercantum di `.gitignore`. Kredensial hanya ada di Vercel (dan di laptop untuk development). |
| Tabel dibuat di mana? | Otomatis oleh fungsi `init_db()` di `app/db.py`: tabel `products` (menu) dan `orders` (pesanan), memakai `CREATE TABLE IF NOT EXISTS`. |
| Bagaimana pesanan sampai ke WhatsApp? | Form pemesanan mengirim data ke `POST /api/orders`. Server memvalidasi, **menghitung ulang total dari harga di database** (harga dari browser tidak dipercaya), menyimpan ke tabel `orders`, lalu membalas link `wa.me/6289637396581?text=...` berisi rincian pesanan. Browser membuka link itu sehingga pesan siap dikirim di WhatsApp. |
| Nomor WhatsApp bisa diganti? | Bisa, lewat environment variable `WHATSAPP_NUMBER` di Vercel (format `628...`) tanpa mengubah kode. Kalau tidak diisi, dipakai nomor bawaan 6289637396581. |
| Apa yang dicek `/health`? | Menjalankan query `SELECT NOW()` dan `COUNT(*)` ke database. Kalau gagal, balas status **503** dan `"database": "disconnected"`. |
| Kenapa setelah simpan produk ada redirect? | Pola **Post/Redirect/Get**: supaya refresh halaman tidak mengirim formulir dua kali. |
| Foto disimpan di mana? | Di database Postgres (kolom `image` tipe `BYTEA`), karena penyimpanan file di server Vercel tidak permanen. Browser mengecilkan foto dulu sebelum dikirim supaya hemat kuota database. |
| `prepare_threshold=None` untuk apa? | Supabase (Supavisor) dan Neon memakai connection pooler; opsi ini mematikan *prepared statement* otomatis psycopg yang bisa bermasalah lewat pooler. |
