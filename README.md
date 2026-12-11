# Roti & Kue Shila — Toko Online UMKM

Tugas Individu Cloud Computing: Deploy Aplikasi Web di PaaS Vercel
**Shila Rahmah — NIM 241011700108** · Sistem Informasi, Universitas Pamulang

Website toko roti & kue (UMKM fiktif) dengan menu yang diambil dari database **Postgres (Supabase) dari Vercel Marketplace**.
Pelanggan memilih menu, mengisi form pemesanan, lalu pesanan **disimpan ke database** dan rinciannya
**dikirim ke WhatsApp toko (0896-3739-6581)**. Pemilik toko menambah produk dan melihat pesanan di halaman `/admin`.

## Teknologi

| Bagian | Teknologi |
|---|---|
| Backend | Python 3 + FastAPI |
| Tampilan | Jinja2 (HTML dirender di server) + CSS + JavaScript (keranjang, animasi) |
| Database | Postgres — Supabase, dipasang lewat Vercel Marketplace |
| Driver DB | psycopg 3 |
| Hosting | Vercel (paket Hobby), deploy otomatis dari GitHub |

## Halaman

| Halaman | Isi |
|---|---|
| `/` | Landing page toko: Beranda, **Menu** (dari database, filter kategori, tombol Tambah), **Form Pemesanan** (data pemesan + ringkasan & total), Cara Pesan, Keunggulan, Tentang, Kontak |
| `/admin` | Kelola toko: **form tambah produk** (foto, kategori, satuan, harga, deskripsi), **daftar produk** dengan tombol **Edit** & **Hapus**, **pesanan masuk** |
| `/health` | Status aplikasi **dan** koneksi database (JSON) |

## Struktur

```
umkm-katalog/
├── app/
│   ├── main.py              # Route & logika (produk, pesanan, WhatsApp, /health)
│   ├── db.py                # Koneksi Postgres (env POSTGRES_URL / DATABASE_URL) + tabel products & orders
│   └── templates/
│       ├── index.html       # Landing page toko
│       └── admin.html       # Halaman kelola toko
├── requirements.txt
├── .env.example             # Contoh isi .env (tanpa kredensial asli)
├── .gitignore               # .env tidak ikut ke GitHub
└── PANDUAN-TUGAS.md         # Langkah deploy, preview branch, dan screenshot
```

Vercel mendeteksi FastAPI otomatis dari `app/main.py` (instance bernama `app`), jadi tidak perlu `vercel.json`.

## Endpoint

| Method | URL | Fungsi |
|---|---|---|
| GET | `/` | Landing page toko |
| POST | `/api/orders` | Simpan pesanan, balas `order_id`, `total`, dan `whatsapp_url` |
| GET | `/admin` | Halaman kelola produk & pesanan |
| POST | `/products` | Simpan produk baru (nama, kategori, satuan, harga, deskripsi, foto opsional) |
| POST | `/products/{id}/edit` | Ubah produk (foto bisa diganti atau dihapus) |
| POST | `/products/{id}/delete` | Hapus produk (pesanan lama tetap tersimpan) |
| GET | `/products/{id}/image` | Foto produk dari database |
| GET | `/api/products` | Daftar produk (JSON) |
| GET | `/health` | `200` + `"database": "connected"` bila sehat, `503` bila database gagal |

## Database

- **`products`**: `id, name, category, unit, price, description, image (BYTEA), image_type, created_at, updated_at`
- **`orders`**: `id, customer_name, phone, event_date, address, notes, items (JSONB), total, created_at`

Tabel dibuat otomatis saat aplikasi pertama kali mengakses database (`CREATE TABLE IF NOT EXISTS`),
lalu diberi **Row Level Security** supaya tidak bisa diakses lewat API publik Supabase.

## Alur pesanan

1. Pelanggan menekan **Tambah** di menu → masuk ke ringkasan pesanan (jumlah bisa diubah).
2. Pelanggan mengisi nama, nomor HP, tanggal acara, alamat, catatan → **Kirim Pesanan**.
3. Server memvalidasi data dan **menghitung ulang total dari harga di database** (harga dari browser tidak dipakai), lalu menyimpan ke tabel `orders`.
4. Server membalas link `https://wa.me/6289637396581?text=...` berisi rincian pesanan; browser membukanya sehingga pelanggan tinggal menekan kirim di WhatsApp.
5. Pesanan juga tampil di `/admin` → **Pesanan masuk**.

## Penyimpanan foto

Server Vercel tidak menyimpan file upload secara permanen (file hilang setiap deploy ulang),
jadi foto disimpan **di database Postgres** (kolom `image` bertipe `BYTEA`). Sebelum dikirim,
browser otomatis mengecilkan foto (sisi terpanjang maks. 1000 px, JPEG) sehingga ukurannya
biasanya hanya puluhan KB. Server menerima JPG/PNG/WEBP maks. 2 MB dan mengecek jenis file
dari isinya, bukan dari nama file.

## Keamanan kredensial

- Connection string database **tidak ditulis di kode**. `app/db.py` hanya membaca `POSTGRES_URL` (Supabase) atau `DATABASE_URL` (Neon) dari environment variable.
- Di Vercel, `POSTGRES_URL` diisi otomatis oleh integrasi Supabase (Settings → Environment Variables).
- Nomor WhatsApp bisa diganti lewat environment variable `WHATSAPP_NUMBER` (opsional).
- Di laptop, `DATABASE_URL` ditulis di file `.env` yang **diabaikan Git** (lihat `.gitignore`).
- Pesan error di halaman publik tidak menampilkan detail koneksi; detailnya hanya muncul di log Vercel.

## Menjalankan di laptop (opsional)

```bash
python -m venv venv
venv\Scripts\activate            # Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env           # Mac/Linux: cp .env.example .env
# isi DATABASE_URL di .env dengan connection string dari dashboard Supabase
uvicorn app.main:app --reload
```

Buka http://localhost:8000, http://localhost:8000/admin, dan http://localhost:8000/health

## Penggunaan alat bantu AI

Kode awal aplikasi ini dibuat dengan bantuan Claude (Anthropic), lalu dipelajari, dijalankan,
dan di-deploy sendiri oleh mahasiswa. Setiap konfigurasi dijelaskan di laporan.
