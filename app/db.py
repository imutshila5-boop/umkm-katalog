"""Koneksi ke database Postgres (Supabase / Neon dari Vercel Marketplace).

Kredensial TIDAK ditulis di kode. Alamat database dibaca dari environment variable:
- Di Vercel  : POSTGRES_URL diisi otomatis oleh integrasi Supabase (DATABASE_URL bila pakai Neon).
- Di laptop  : DATABASE_URL ditulis di file .env (file ini tidak ikut ke GitHub).

Tabel:
- products : menu roti & kue (nama, kategori, satuan, harga, deskripsi, foto)
- orders   : pesanan pelanggan dari form pemesanan
"""
import os
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

load_dotenv()  # baca file .env kalau ada (hanya berpengaruh di laptop)


def get_database_url() -> str:
    # DATABASE_URL  -> diisi integrasi Neon
    # POSTGRES_URL  -> diisi integrasi Supabase
    url = os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL")
    if not url:
        raise RuntimeError("Environment variable DATABASE_URL / POSTGRES_URL belum diatur")
    return clean_url(url)


# Parameter tambahan dari integrasi (mis. Supabase menambahkan "supa=base-pooler.x",
# Prisma memakai "pgbouncer=true") yang ditolak oleh psycopg -> dibuang.
IGNORED_URL_PARAMS = {"supa", "pgbouncer"}


def clean_url(url: str) -> str:
    parts = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k not in IGNORED_URL_PARAMS]
    return urlunsplit(parts._replace(query=urlencode(query)))


def get_connection() -> psycopg.Connection:
    # prepare_threshold=None: aman dipakai dengan connection pooler Neon
    return psycopg.connect(get_database_url(), row_factory=dict_row, prepare_threshold=None, connect_timeout=10)


_table_ready = False


def init_db() -> None:
    """Membuat / melengkapi tabel kalau belum ada (dijalankan sekali per instance).

    Semua perintah memakai IF NOT EXISTS, jadi aman untuk database yang sudah berisi data.
    """
    global _table_ready
    if _table_ready:
        return
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id          SERIAL PRIMARY KEY,
                name        VARCHAR(120) NOT NULL,
                price       INTEGER      NOT NULL CHECK (price >= 0),
                description TEXT,
                created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
            )
            """
        )
        # Kolom tambahan (ditambahkan belakangan)
        # Foto disimpan di database karena file di server Vercel tidak permanen.
        conn.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS image BYTEA")
        conn.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS image_type VARCHAR(30)")
        conn.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS category VARCHAR(40) NOT NULL DEFAULT 'Roti'")
        conn.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS unit VARCHAR(30) NOT NULL DEFAULT 'per pcs'")
        conn.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id             SERIAL PRIMARY KEY,
                customer_name  VARCHAR(120) NOT NULL,
                phone          VARCHAR(20)  NOT NULL,
                event_date     DATE         NOT NULL,
                address        TEXT         NOT NULL,
                notes          TEXT,
                items          JSONB        NOT NULL,
                total          INTEGER      NOT NULL CHECK (total >= 0),
                created_at     TIMESTAMPTZ  NOT NULL DEFAULT NOW()
            )
            """
        )
        # Row Level Security: menutup akses langsung lewat API publik Supabase (anon key).
        # Aplikasi ini terhubung sebagai pemilik tabel, jadi tetap bisa membaca & menulis.
        conn.execute("ALTER TABLE products ENABLE ROW LEVEL SECURITY")
        conn.execute("ALTER TABLE orders ENABLE ROW LEVEL SECURITY")
    _table_ready = True


# ---------------------------------------------------------------- produk

# v = versi data (berubah setiap produk diedit) -> dipakai di URL foto supaya cache browser ikut diperbarui
PRODUCT_COLUMNS = (
    "id, name, category, unit, price, description, created_at, (image IS NOT NULL) AS has_image, "
    "CAST(EXTRACT(EPOCH FROM updated_at) AS BIGINT) AS v"
)


def list_products() -> list[dict]:
    init_db()
    with get_connection() as conn:
        # Isi foto tidak ikut diambil di sini (berat); cukup tanda ada/tidaknya foto
        return conn.execute(f"SELECT {PRODUCT_COLUMNS} FROM products ORDER BY created_at DESC, id DESC").fetchall()


def get_products_by_ids(ids: list[int]) -> dict[int, dict]:
    init_db()
    with get_connection() as conn:
        rows = conn.execute(f"SELECT {PRODUCT_COLUMNS} FROM products WHERE id = ANY(%s)", (ids,)).fetchall()
    return {row["id"]: row for row in rows}


def add_product(
    name: str,
    price: int,
    description: str | None,
    image: bytes | None = None,
    image_type: str | None = None,
    category: str = "Roti",
    unit: str = "per pcs",
) -> dict:
    init_db()
    with get_connection() as conn:
        return conn.execute(
            "INSERT INTO products (name, price, description, image, image_type, category, unit) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id, name, price",
            (name, price, description, image, image_type, category, unit),
        ).fetchone()


def update_product(
    product_id: int,
    name: str,
    price: int,
    description: str | None,
    category: str,
    unit: str,
    image: bytes | None = None,
    image_type: str | None = None,
    remove_image: bool = False,
) -> bool:
    """Ubah produk. Foto: diganti kalau ada foto baru, dihapus kalau remove_image, selain itu tetap."""
    init_db()
    with get_connection() as conn:
        if image is not None:
            sql, extra = ", image = %s, image_type = %s", [image, image_type]
        elif remove_image:
            sql, extra = ", image = NULL, image_type = NULL", []
        else:
            sql, extra = "", []
        row = conn.execute(
            f"UPDATE products SET name = %s, price = %s, description = %s, category = %s, unit = %s, updated_at = NOW(){sql} "
            "WHERE id = %s RETURNING id",
            [name, price, description, category, unit, *extra, product_id],
        ).fetchone()
    return row is not None


def delete_product(product_id: int) -> None:
    init_db()
    with get_connection() as conn:
        conn.execute("DELETE FROM products WHERE id = %s", (product_id,))


def get_product_image(product_id: int) -> dict | None:
    init_db()
    with get_connection() as conn:
        return conn.execute(
            "SELECT image, image_type FROM products WHERE id = %s AND image IS NOT NULL", (product_id,)
        ).fetchone()


# ---------------------------------------------------------------- pesanan

def add_order(customer_name: str, phone: str, event_date, address: str, notes: str | None, items: list, total: int) -> dict:
    init_db()
    with get_connection() as conn:
        return conn.execute(
            "INSERT INTO orders (customer_name, phone, event_date, address, notes, items, total) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id, created_at",
            (customer_name, phone, event_date, address, notes, Jsonb(items), total),
        ).fetchone()


def list_orders(limit: int = 30) -> list[dict]:
    init_db()
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, customer_name, phone, event_date, address, notes, items, total, created_at "
            "FROM orders ORDER BY created_at DESC, id DESC LIMIT %s",
            (limit,),
        ).fetchall()


# ---------------------------------------------------------------- health

def check_database() -> dict:
    """Dipakai /health: benar-benar menjalankan query ke database."""
    init_db()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT NOW() AS server_time, "
            "(SELECT COUNT(*) FROM products) AS total_products, "
            "(SELECT COUNT(*) FROM orders) AS total_orders"
        ).fetchone()
    return {
        "server_time": row["server_time"].isoformat(),
        "total_products": row["total_products"],
        "total_orders": row["total_orders"],
    }
