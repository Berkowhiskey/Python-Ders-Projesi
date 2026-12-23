"""Create a demo SQLite database with Turkish content.

Usage:
    python sample_data/create_sample_db.py [output_path]

Default output: sample_data/demo.db (overwritten if it exists).
"""

from __future__ import annotations

import random
import sqlite3
import struct
import sys
import zlib
from datetime import date, timedelta
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent / "demo.db"

SCHEMA = [
    """CREATE TABLE kategoriler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ad TEXT NOT NULL UNIQUE,
    aciklama TEXT
)""",
    """CREATE TABLE urunler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ad TEXT NOT NULL,
    kategori_id INTEGER NOT NULL REFERENCES kategoriler(id),
    fiyat REAL NOT NULL CHECK (fiyat >= 0),
    stok INTEGER NOT NULL DEFAULT 0,
    gorsel BLOB
)""",
    """CREATE TABLE musteriler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ad TEXT NOT NULL,
    soyad TEXT NOT NULL,
    sehir TEXT,
    eposta TEXT UNIQUE,
    telefon TEXT,
    kayit_tarihi TEXT NOT NULL
)""",
    """CREATE TABLE "çalışanlar" (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ad TEXT NOT NULL,
    soyad TEXT NOT NULL,
    unvan TEXT,
    yonetici_id INTEGER REFERENCES "çalışanlar"(id),
    maas REAL,
    ise_giris TEXT
)""",
    """CREATE TABLE siparisler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    musteri_id INTEGER NOT NULL REFERENCES musteriler(id),
    calisan_id INTEGER REFERENCES "çalışanlar"(id),
    tarih TEXT NOT NULL,
    durum TEXT NOT NULL DEFAULT 'Hazırlanıyor',
    toplam REAL NOT NULL DEFAULT 0
)""",
    """CREATE TABLE siparis_detaylari (
    siparis_id INTEGER NOT NULL REFERENCES siparisler(id) ON DELETE CASCADE,
    urun_id INTEGER NOT NULL REFERENCES urunler(id),
    adet INTEGER NOT NULL CHECK (adet > 0),
    birim_fiyat REAL NOT NULL,
    PRIMARY KEY (siparis_id, urun_id)
)""",
    """CREATE TABLE stok_hareketleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    urun_id INTEGER NOT NULL REFERENCES urunler(id),
    degisim INTEGER NOT NULL,
    zaman TEXT NOT NULL DEFAULT (datetime('now'))
)""",
    "CREATE INDEX idx_siparisler_musteri ON siparisler (musteri_id, tarih DESC)",
    """CREATE VIEW musteri_siparis_ozeti AS
SELECT m.id AS musteri_id,
       m.ad || ' ' || m.soyad AS musteri,
       m.sehir,
       COUNT(s.id) AS siparis_sayisi,
       ROUND(COALESCE(SUM(s.toplam), 0), 2) AS toplam_harcama
FROM musteriler m
LEFT JOIN siparisler s ON s.musteri_id = m.id
GROUP BY m.id""",
    """CREATE TRIGGER trg_siparis_detay_stok
AFTER INSERT ON siparis_detaylari
BEGIN
    UPDATE urunler SET stok = stok - NEW.adet WHERE id = NEW.urun_id;
    INSERT INTO stok_hareketleri (urun_id, degisim) VALUES (NEW.urun_id, -NEW.adet);
END""",
]

KATEGORILER = [
    ("Elektronik", "Telefon, bilgisayar ve aksesuarlar"),
    ("Kitap", "Roman, şiir, ders kitapları"),
    ("Gıda", "Kuru gıda, içecek ve atıştırmalıklar"),
    ("Giyim", "Kadın, erkek ve çocuk giyim"),
    ("Ev & Yaşam", "Mutfak, dekorasyon ve bahçe"),
    ("Spor", "Spor ekipmanları ve outdoor"),
]

URUNLER = {
    "Elektronik": ["Akıllı Telefon", "Dizüstü Bilgisayar", "Kablosuz Kulaklık", "Tablet",
                   "Akıllı Saat", "Harici Disk 1TB", "Mekanik Klavye", "Oyuncu Faresi"],
    "Kitap": ["Tutunamayanlar", "İnce Memed", "Kürk Mantolu Madonna", "Saatleri Ayarlama Enstitüsü",
              "Beyaz Kale", "Çalıkuşu", "Sefiller", "Suç ve Ceza"],
    "Gıda": ["Türk Kahvesi 250g", "Çay 1kg", "Lokum Kutusu", "Fındık Ezmesi", "Zeytinyağı 1L",
             "Bal 450g", "Pul Biber", "Antep Fıstığı 500g"],
    "Giyim": ["Pamuklu Tişört", "Kot Pantolon", "Yün Kazak", "Spor Ayakkabı", "Deri Ceket",
              "Şal", "Çorap Seti"],
    "Ev & Yaşam": ["Çaydanlık", "Bakır Cezve", "Halı 120x180", "Masa Lambası", "Kırlent",
                   "Porselen Tabak Seti", "Çiçek Saksısı"],
    "Spor": ["Yoga Matı", "Dambıl Seti", "Futbol Topu", "Bisiklet Kaskı", "Kamp Çadırı",
             "Termos", "Koşu Bandı"],
}

ADLAR = ["Ahmet", "Mehmet", "Ayşe", "Fatma", "Mustafa", "Zeynep", "Emine", "Ali", "Hüseyin",
         "Elif", "Hatice", "İbrahim", "Özge", "Çağla", "Şule", "Gökhan", "Ümit", "Ömer",
         "Büşra", "Can", "Deniz", "Ece", "Burak", "Selin", "Oğuz", "İrem", "Kaan", "Merve"]
SOYADLAR = ["Yılmaz", "Kaya", "Demir", "Şahin", "Çelik", "Yıldız", "Yıldırım", "Öztürk",
            "Aydın", "Özdemir", "Arslan", "Doğan", "Kılıç", "Aslan", "Çetin", "Koç", "Kurt",
            "Özkan", "Şimşek", "Güneş", "Erdoğan", "Ünal", "Polat", "Akgül"]
SEHIRLER = ["İstanbul", "Ankara", "İzmir", "Bursa", "Antalya", "Eskişehir", "Konya",
            "Trabzon", "Gaziantep", "Muğla", "Çanakkale", "Diyarbakır", "Şanlıurfa", "Kayseri"]
DURUMLAR = ["Hazırlanıyor", "Kargoda", "Teslim Edildi", "Teslim Edildi", "Teslim Edildi",
            "İptal"]

TR_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def _png(width: int, height: int, rgb: tuple[int, int, int]) -> bytes:
    """Build a tiny solid-colour PNG image (for BLOB demo)."""
    raw = b"".join(b"\x00" + bytes(rgb) * width for _ in range(height))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def create_sample_db(path: Path, seed: int = 42) -> Path:
    """Create the demo database at ``path`` and return the path."""
    rng = random.Random(seed)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()

    conn = sqlite3.connect(path)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        for stmt in SCHEMA:
            conn.execute(stmt)

        conn.executemany("INSERT INTO kategoriler (ad, aciklama) VALUES (?, ?)", KATEGORILER)

        product_rows = []
        for cat_id, (cat_name, _) in enumerate(KATEGORILER, start=1):
            colour = (rng.randint(40, 230), rng.randint(40, 230), rng.randint(40, 230))
            for name in URUNLER[cat_name]:
                price = round(rng.uniform(15, 4000 if cat_name == "Elektronik" else 600), 2)
                image = _png(24, 24, colour) if rng.random() < 0.5 else None
                product_rows.append((name, cat_id, price, rng.randint(150, 600), image))
        conn.executemany(
            "INSERT INTO urunler (ad, kategori_id, fiyat, stok, gorsel) VALUES (?, ?, ?, ?, ?)",
            product_rows,
        )
        product_prices = {i: row[2] for i, row in enumerate(product_rows, start=1)}

        start = date(2023, 1, 1)
        customers = []
        used_emails: set[str] = set()
        for i in range(200):
            ad, soyad = rng.choice(ADLAR), rng.choice(SOYADLAR)
            email = f"{ad}.{soyad}{i}".lower().translate(TR_ASCII) + "@ornek.com.tr"
            used_emails.add(email)
            phone = f"05{rng.randint(30, 59)} {rng.randint(100, 999)} {rng.randint(10, 99)} " \
                    f"{rng.randint(10, 99)}" if rng.random() < 0.85 else None
            sehir = rng.choice(SEHIRLER) if rng.random() < 0.95 else None
            joined = start + timedelta(days=rng.randint(0, 600))
            customers.append((ad, soyad, sehir, email, phone, joined.isoformat()))
        conn.executemany(
            "INSERT INTO musteriler (ad, soyad, sehir, eposta, telefon, kayit_tarihi) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            customers,
        )

        employees = [
            ("Selim", "Karaca", "Genel Müdür", None, 95000, "2015-03-01"),
            ("Gülşen", "Ateş", "Satış Müdürü", 1, 68000, "2017-06-15"),
            ("Tolga", "Işık", "Depo Sorumlusu", 1, 42000, "2018-09-10"),
        ]
        titles = ["Satış Temsilcisi", "Müşteri Temsilcisi", "Depo Görevlisi"]
        for _ in range(12):
            title = rng.choice(titles)
            manager = 3 if title == "Depo Görevlisi" else 2
            hired = date(2019, 1, 1) + timedelta(days=rng.randint(0, 1500))
            employees.append((rng.choice(ADLAR), rng.choice(SOYADLAR), title, manager,
                              rng.randint(28000, 45000), hired.isoformat()))
        conn.executemany(
            'INSERT INTO "çalışanlar" (ad, soyad, unvan, yonetici_id, maas, ise_giris) '
            "VALUES (?, ?, ?, ?, ?, ?)",
            employees,
        )

        n_products = len(product_rows)
        for _ in range(500):
            customer_id = rng.randint(1, len(customers))
            employee_id = rng.randint(2, len(employees))
            order_date = date(2024, 1, 1) + timedelta(days=rng.randint(0, 700))
            cur = conn.execute(
                "INSERT INTO siparisler (musteri_id, calisan_id, tarih, durum) VALUES (?, ?, ?, ?)",
                (customer_id, employee_id, order_date.isoformat(), rng.choice(DURUMLAR)),
            )
            order_id = cur.lastrowid
            total = 0.0
            for product_id in rng.sample(range(1, n_products + 1), rng.randint(1, 4)):
                qty = rng.randint(1, 3)
                price = product_prices[product_id]
                total += qty * price
                conn.execute(
                    "INSERT INTO siparis_detaylari (siparis_id, urun_id, adet, birim_fiyat) "
                    "VALUES (?, ?, ?, ?)",
                    (order_id, product_id, qty, price),
                )
            conn.execute("UPDATE siparisler SET toplam = ? WHERE id = ?",
                         (round(total, 2), order_id))
        conn.commit()
    finally:
        conn.close()
    return path


def main() -> None:
    """Command-line entry point."""
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PATH
    create_sample_db(target)
    print(f"Demo veritabanı oluşturuldu: {target}")


if __name__ == "__main__":
    main()
