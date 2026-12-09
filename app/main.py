"""Roti & Kue Shila — Tugas Individu Cloud Computing (Deploy di PaaS Vercel).

Halaman & endpoint:
- GET  /                      Landing page toko: menu dari database + form pemesanan
- POST /api/orders            Simpan pesanan ke database, balas link WhatsApp berisi rincian pesanan
- GET  /admin                 Kelola toko: form tambah produk, daftar produk, pesanan masuk
- POST /products              Simpan produk baru (dari form di /admin) ke database
- POST /products/{id}/edit    Ubah produk
- POST /products/{id}/delete  Hapus produk
- GET  /products/{id}/image   Foto produk dari database
- GET  /api/products          Daftar produk (JSON)
- GET  /health                Cek aplikasi & koneksi database
"""
import os
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from app import db

# ====== Identitas toko & mahasiswa (ubah di sini) ======
STORE_NAME = "Roti & Kue Shila"
STORE_TAGLINE = "Roti & kue rumahan"
STORE_ADDRESS = "Pamulang, Kota Tangerang Selatan, Banten"
STORE_HOURS = "Senin – Sabtu, 07.00 – 19.00"
STORE_EMAIL = "shilarrrr123@gmail.com"
STUDENT_NAME = "Shila Rahmah"
STUDENT_NIM = "241011700108"
# Nomor WhatsApp penerima pesanan (format internasional, tanpa + dan tanpa 0 di depan).
# Bisa diganti lewat environment variable WHATSAPP_NUMBER di Vercel tanpa mengubah kode.
WHATSAPP_NUMBER = os.getenv("WHATSAPP_NUMBER", "6289637396581")
# =======================================================

CATEGORIES = ["Roti", "Kue Basah", "Kue Kering", "Cake & Tart", "Snack Box"]
UNITS = ["per pcs", "per box", "per loyang", "per toples", "per pack"]

# Aturan foto produk
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_IMAGE_BYTES = 2 * 1024 * 1024  # 2 MB (browser sudah mengecilkan foto sebelum dikirim)

WIB = timezone(timedelta(hours=7))
HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
         "Agustus", "September", "Oktober", "November", "Desember"]

app = FastAPI(title=STORE_NAME)
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")


def rupiah(value: int) -> str:
    """15000 -> 'Rp15.000'"""
    return "Rp" + f"{value:,}".replace(",", ".")


def tanggal_indo(d: date) -> str:
    """date(2026, 12, 10) -> 'Kamis, 10 Desember 2026'"""
    return f"{HARI[d.weekday()]}, {d.day} {BULAN[d.month - 1]} {d.year}"


templates.env.filters["rupiah"] = rupiah
templates.env.filters["tanggal"] = tanggal_indo


def store_context() -> dict:
    return {
        "store_name": STORE_NAME,
        "store_tagline": STORE_TAGLINE,
        "store_address": STORE_ADDRESS,
        "store_hours": STORE_HOURS,
        "store_email": STORE_EMAIL,
        "student_name": STUDENT_NAME,
        "student_nim": STUDENT_NIM,
        "wa_number": WHATSAPP_NUMBER,
        "wa_display": "0" + WHATSAPP_NUMBER[2:] if WHATSAPP_NUMBER.startswith("62") else WHATSAPP_NUMBER,
        "categories": CATEGORIES,
        "units": UNITS,
    }


# ================================================================ Landing page

@app.get("/")
def home(request: Request):
    db_error = ""
    products: list[dict] = []
    try:
        products = db.list_products()
    except Exception as exc:  # database belum terhubung / gagal
        print("DB error:", exc)  # detail lengkap hanya di log Vercel, tidak ditampilkan ke publik
        db_error = "Menu belum bisa dimuat. Cek koneksi database di /health."
    used = {p["category"] for p in products}
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            **store_context(),
            "products": products,
            "menu_categories": [c for c in CATEGORIES if c in used] + sorted(used - set(CATEGORIES)),
            "hero_photos": [p for p in products if p["has_image"]][:3],
            # Data ringkas untuk keranjang di JavaScript (harga final tetap dihitung server)
            "menu_data": [{"id": p["id"], "name": p["name"], "price": p["price"], "unit": p["unit"]} for p in products],
            "db_error": db_error,
            "min_date": datetime.now(WIB).date().isoformat(),
        },
    )


# ================================================================ Pesanan

class OrderItemIn(BaseModel):
    product_id: int
    qty: int


class OrderIn(BaseModel):
    name: str = ""
    phone: str = ""
    event_date: str = ""
    address: str = ""
    notes: str = ""
    items: list[OrderItemIn] = []


def bad_request(message: str) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": message})


@app.post("/api/orders")
def create_order(order: OrderIn):
    name = order.name.strip()
    address = order.address.strip()
    notes = order.notes.strip()
    phone = re.sub(r"[^\d+]", "", order.phone)

    # ---- Validasi (harga TIDAK diambil dari browser, tapi dihitung ulang dari database)
    if not order.items:
        return bad_request("Pilih minimal satu menu.")
    if not name or len(name) > 120:
        return bad_request("Nama pemesan wajib diisi (maks. 120 karakter).")
    if not re.fullmatch(r"(\+62|62|0)8\d{7,12}", phone):
        return bad_request("Nomor HP tidak valid. Contoh: 0812 3456 7890.")
    try:
        event_date = date.fromisoformat(order.event_date)
    except ValueError:
        return bad_request("Tanggal acara wajib diisi.")
    if event_date < datetime.now(WIB).date():
        return bad_request("Tanggal acara tidak boleh sebelum hari ini.")
    if not address or len(address) > 500:
        return bad_request("Alamat antar wajib diisi (maks. 500 karakter).")
    if len(notes) > 500:
        return bad_request("Catatan maksimal 500 karakter.")

    qty_by_id: dict[int, int] = {}
    for item in order.items:
        if item.qty < 1 or item.qty > 999:
            return bad_request("Jumlah setiap menu harus 1–999.")
        qty_by_id[item.product_id] = qty_by_id.get(item.product_id, 0) + item.qty

    try:
        products = db.get_products_by_ids(list(qty_by_id))
        if len(products) != len(qty_by_id):
            return bad_request("Ada menu yang sudah tidak tersedia. Muat ulang halaman.")

        items, total = [], 0
        for product_id, qty in qty_by_id.items():
            p = products[product_id]
            subtotal = p["price"] * qty
            total += subtotal
            items.append({"product_id": product_id, "name": p["name"], "unit": p["unit"],
                          "price": p["price"], "qty": qty, "subtotal": subtotal})

        saved = db.add_order(name, phone, event_date, address, notes or None, items, total)
    except Exception as exc:
        print("DB error:", exc)
        return JSONResponse(status_code=500, content={"detail": "Pesanan gagal disimpan. Coba lagi beberapa saat."})

    # ---- Susun pesan WhatsApp
    lines = [f"Halo {STORE_NAME}, saya ingin memesan:", ""]
    for i, it in enumerate(items, 1):
        lines.append(f"{i}. {it['name']} x{it['qty']} = {rupiah(it['subtotal'])}")
    lines += [
        "",
        f"*Total: {rupiah(total)}*",
        "",
        f"Nama: {name}",
        f"No. HP: {phone}",
        f"Tanggal acara: {tanggal_indo(event_date)}",
        f"Alamat antar: {address}",
    ]
    if notes:
        lines.append(f"Catatan: {notes}")
    lines += ["", f"No. pesanan: #{saved['id']}"]
    whatsapp_url = f"https://wa.me/{WHATSAPP_NUMBER}?text={quote(chr(10).join(lines))}"

    return {"order_id": saved["id"], "total": total, "whatsapp_url": whatsapp_url}


# ================================================================ Admin

def render_admin(
    request: Request,
    error: str = "",
    form: dict | None = None,
    status_code: int = 200,
    edit_id: int | None = None,
):
    db_error = ""
    products, orders = [], []
    try:
        products = db.list_products()
        orders = db.list_orders()
    except Exception as exc:
        print("DB error:", exc)
        db_error = "Database belum terhubung. Cek environment variable DATABASE_URL dan alamat /health."

    # Mode edit: /admin?edit=<id> -> form diisi data produk tersebut
    if edit_id is None:
        q = request.query_params.get("edit", "")
        edit_id = int(q) if q.isdigit() else None
    edit_product = next((p for p in products if p["id"] == edit_id), None) if edit_id else None
    if edit_product and form is None:
        form = {
            "name": edit_product["name"],
            "price": str(edit_product["price"]),
            "description": edit_product["description"] or "",
            "category": edit_product["category"],
            "unit": edit_product["unit"],
        }

    return templates.TemplateResponse(
        request,
        "admin.html",
        {
            **store_context(),
            "products": products,
            "orders": orders,
            "error": error,
            "db_error": db_error,
            "form": form or {},
            "edit_product": edit_product,
            "saved": request.query_params.get("saved") == "1",
            "updated": request.query_params.get("updated") == "1",
            "deleted": request.query_params.get("deleted") == "1",
        },
        status_code=status_code,
    )


@app.get("/admin")
def admin(request: Request):
    return render_admin(request)


def validate_product(name: str, price: str, description: str, category: str, unit: str, photo: UploadFile | None):
    """Validasi isian form produk. Hasil: (pesan_error, data_bersih)."""
    name = name.strip()
    description = description.strip()
    if not name:
        return "Nama produk wajib diisi.", None
    if len(name) > 120:
        return "Nama produk maksimal 120 karakter.", None
    if category not in CATEGORIES or unit not in UNITS:
        return "Kategori atau satuan tidak valid.", None
    try:
        price_value = int(price.replace(".", "").strip())
        if price_value < 0:
            raise ValueError
    except ValueError:
        return "Harga harus berupa angka (contoh: 15000).", None

    # Foto (opsional)
    image_bytes, image_type = None, None
    if photo is not None and photo.filename:
        image_bytes = photo.file.read(MAX_IMAGE_BYTES + 1)
        if len(image_bytes) > MAX_IMAGE_BYTES:
            return "Ukuran foto maksimal 2 MB.", None
        image_type = detect_image_type(image_bytes)
        if image_type not in ALLOWED_IMAGE_TYPES:
            return "Foto harus berformat JPG, PNG, atau WEBP.", None

    return None, {
        "name": name, "price": price_value, "description": description or None,
        "category": category, "unit": unit, "image": image_bytes, "image_type": image_type,
    }


@app.post("/products")
def create_product(
    request: Request,
    name: str = Form(""),
    price: str = Form(""),
    description: str = Form(""),
    category: str = Form(CATEGORIES[0]),
    unit: str = Form(UNITS[0]),
    photo: UploadFile | None = File(None),
):
    form = {"name": name, "price": price, "description": description, "category": category, "unit": unit}
    error, data = validate_product(name, price, description, category, unit, photo)
    if error:
        return render_admin(request, error, form, 400)

    try:
        db.add_product(data["name"], data["price"], data["description"], data["image"], data["image_type"],
                       data["category"], data["unit"])
    except Exception as exc:
        print("DB error:", exc)
        return render_admin(request, "Gagal menyimpan ke database. Coba lagi beberapa saat.", form, 500)

    # Pola Post/Redirect/Get: supaya refresh halaman tidak mengirim ulang formulir
    return RedirectResponse("/admin?saved=1", status_code=303)


@app.post("/products/{product_id}/edit")
def edit_product(
    request: Request,
    product_id: int,
    name: str = Form(""),
    price: str = Form(""),
    description: str = Form(""),
    category: str = Form(CATEGORIES[0]),
    unit: str = Form(UNITS[0]),
    photo: UploadFile | None = File(None),
    remove_photo: str = Form(""),
):
    form = {"name": name, "price": price, "description": description, "category": category, "unit": unit}
    error, data = validate_product(name, price, description, category, unit, photo)
    if error:
        return render_admin(request, error, form, 400, edit_id=product_id)

    try:
        found = db.update_product(product_id, **data, remove_image=remove_photo == "1")
    except Exception as exc:
        print("DB error:", exc)
        return render_admin(request, "Gagal menyimpan perubahan. Coba lagi beberapa saat.", form, 500, edit_id=product_id)
    if not found:
        return RedirectResponse("/admin", status_code=303)
    return RedirectResponse("/admin?updated=1", status_code=303)


@app.post("/products/{product_id}/delete")
def delete_product(product_id: int):
    try:
        db.delete_product(product_id)
    except Exception as exc:
        print("DB error:", exc)
    return RedirectResponse("/admin?deleted=1", status_code=303)


def detect_image_type(data: bytes) -> str | None:
    """Cek jenis gambar dari isi file (bukan dari nama file) supaya tidak bisa diakali."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


# ================================================================ Lain-lain

@app.get("/products/{product_id}/image")
def product_image(product_id: int):
    row = db.get_product_image(product_id)
    if not row:
        return Response(status_code=404)
    return Response(
        content=bytes(row["image"]),
        media_type=row["image_type"],
        headers={"Cache-Control": "public, max-age=86400"},  # disimpan di cache browser/CDN 1 hari
    )


@app.get("/api/products")
def api_products():
    products = db.list_products()
    for p in products:
        p["created_at"] = p["created_at"].isoformat()
        p["image_url"] = f"/products/{p['id']}/image?v={p['v']}" if p["has_image"] else None
    return products


@app.get("/health")
def health():
    """Memeriksa aplikasi DAN database (bukan sekadar 'ok')."""
    try:
        info = db.check_database()
        return {
            "status": "ok",
            "app": STORE_NAME,
            "database": "connected",
            **info,
            "student": {"name": STUDENT_NAME, "nim": STUDENT_NIM},
        }
    except Exception as exc:
        print("Health check gagal:", exc)  # detail di log Vercel saja
        return JSONResponse(
            status_code=503,
            content={"status": "error", "database": "disconnected", "detail": type(exc).__name__},
        )
