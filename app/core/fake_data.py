"""Test data generator (F30): realistic Turkish sample rows for any table (no Qt).

A generator is chosen per column from its name (``email``, ``sehir``, ``fiyat``…)
and declared type. INTEGER PRIMARY KEY columns are left to SQLite, foreign keys
take existing parent values, and rows breaking UNIQUE/CHECK constraints are
skipped with ``INSERT OR IGNORE`` and generated again.
"""

from __future__ import annotations

import random
import re
import string
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

from app.core import schema
from app.core.database import DatabaseManager
from app.core.utils import quote_identifier

FIRST_NAMES = ("Ayşe", "Mehmet", "Zeynep", "Mustafa", "Elif", "Ahmet", "Fatma", "Emre", "Merve",
               "Can", "Selin", "Burak", "Çağla", "Oğuz", "Gökçe", "İbrahim", "Şule", "Furkan",
               "Deniz", "Ümit", "Ece", "Kaan", "Büşra", "Serkan", "İrem", "Onur", "Gizem")
LAST_NAMES = ("Yılmaz", "Kaya", "Demir", "Şahin", "Çelik", "Yıldız", "Yıldırım", "Öztürk",
              "Aydın", "Özdemir", "Arslan", "Doğan", "Kılıç", "Aslan", "Çetin", "Kara", "Koç",
              "Kurt", "Özkan", "Şimşek", "Polat", "Erdoğan", "Güneş", "Aksoy")
CITIES = ("İstanbul", "Ankara", "İzmir", "Bursa", "Antalya", "Konya", "Adana", "Gaziantep",
          "Kayseri", "Eskişehir", "Samsun", "Trabzon", "Diyarbakır", "Mersin", "Çanakkale",
          "Muğla", "Edirne", "Çorum")
WORDS = ("hızlı", "güvenli", "yeni", "kaliteli", "pratik", "dayanıklı", "şık", "ekonomik",
         "modern", "klasik", "hafif", "güçlü", "renkli", "doğal", "özel", "akıllı", "büyük",
         "küçük", "sessiz", "taşınabilir")
NOUNS = ("ürün", "paket", "model", "seri", "set", "kutu", "cihaz", "kitap", "çanta", "masa",
         "lamba", "defter", "kalem", "bardak", "saat", "kulaklık")
STREETS = ("Atatürk Cd.", "Cumhuriyet Mh.", "İnönü Sk.", "Gazi Bulvarı", "Lale Sk.",
           "Bağdat Cd.", "Kordon Boyu", "Çiçek Sk.")
STATUSES = ("beklemede", "hazırlanıyor", "kargoda", "teslim edildi", "iptal")
DOMAINS = ("ornek.com", "posta.com.tr", "mail.net", "demo.org")

# generator kinds
(K_FIRST, K_LAST, K_FULL, K_EMAIL, K_PHONE, K_CITY, K_ADDRESS, K_DATE, K_DATETIME, K_MONEY,
 K_QUANTITY, K_AGE, K_BOOL, K_STATUS, K_URL, K_TEXT, K_SENTENCE, K_INT, K_REAL, K_BLOB,
 K_COUNTRY) = ("first_name", "last_name", "full_name", "email", "phone", "city", "address",
               "date", "datetime", "money", "quantity", "age", "bool", "status", "url", "text",
               "sentence", "int", "real", "blob", "country")

_NAME_RULES: list[tuple[str, str]] = [
    (r"e_?posta|e_?mail|^mail", K_EMAIL),
    (r"tel|phone|gsm", K_PHONE),
    (r"ad_?soyad|full_?name|^isim$|^name$|musteri_adi|kullanici", K_FULL),
    (r"soyad|surname|last_?name", K_LAST),
    (r"^ad$|^adi$|first_?name|^isim", K_FIRST),
    (r"sehir|şehir|^il$|city|ilce", K_CITY),
    (r"ulke|ülke|country", K_COUNTRY),
    (r"adres|address", K_ADDRESS),
    (r"zaman|datetime|timestamp|_at$|olusturma|guncelleme", K_DATETIME),
    (r"tarih|date|giris|dogum|kayit", K_DATE),
    (r"fiyat|price|tutar|ucret|ücret|maas|maaş|salary|toplam|total|amount|bakiye", K_MONEY),
    (r"adet|miktar|quantity|qty|stok|stock|sayi|count|degisim", K_QUANTITY),
    (r"^yas$|^yaş$|^age$", K_AGE),
    (r"^is_|^has_|aktif|active|enabled|onay", K_BOOL),
    (r"durum|status|state", K_STATUS),
    (r"url|web|site|link", K_URL),
    (r"aciklama|açıklama|description|not$|notlar|yorum|comment", K_SENTENCE),
]


@dataclass
class ColumnPlan:
    """How to fill one column."""

    name: str
    kind: str
    nullable: bool = True
    unique: bool = False
    choices: list[Any] | None = None  # existing parent values for foreign keys
    type: str = ""


@dataclass
class TablePlan:
    """Columns to fill (INTEGER PRIMARY KEY / generated columns are left out)."""

    table: str
    columns: list[ColumnPlan] = field(default_factory=list)
    missing_parents: list[str] = field(default_factory=list)  # NOT NULL FK with empty parent


def guess_kind(name: str, declared_type: str) -> str:
    """Generator kind for a column from its name, then its declared type."""
    lowered = name.lower()
    upper = declared_type.upper()
    if "BLOB" in upper:
        return K_BLOB
    numeric = any(t in upper for t in ("INT", "REAL", "FLOA", "DOUB", "NUM", "DEC"))
    for pattern, kind in _NAME_RULES:
        if re.search(pattern, lowered):
            if numeric and kind in (K_FIRST, K_LAST, K_FULL, K_CITY, K_ADDRESS, K_URL,
                                    K_SENTENCE, K_STATUS, K_EMAIL, K_COUNTRY):
                break  # a text-like name on a number column: use the type instead
            return kind
    if "DATETIME" in upper or "TIMESTAMP" in upper:
        return K_DATETIME
    if "DATE" in upper:
        return K_DATE
    if "BOOL" in upper:
        return K_BOOL
    if "INT" in upper:
        return K_INT
    if any(t in upper for t in ("REAL", "FLOA", "DOUB", "NUM", "DEC")):
        return K_REAL
    return K_TEXT


def plan_table(db: DatabaseManager, table: str, max_choices: int = 2000) -> TablePlan:
    """Inspect a table and decide how every column is generated."""
    plan = TablePlan(table)
    columns = schema.get_columns(db, table)
    pk = [c for c in columns if c.pk]
    rowid_alias = (len(pk) == 1 and pk[0].type.upper() == "INTEGER"
                   and not schema.is_without_rowid(db, table))
    unique_cols = {i.columns[0] for i in schema.get_indexes(db, table)
                   if i.unique and len(i.columns) == 1}
    foreign = {fk.from_column: fk for fk in schema.get_foreign_keys(db, table)}
    for col in columns:
        if col.generated or (rowid_alias and col.pk):
            continue
        nullable = not col.notnull and not col.pk
        column = ColumnPlan(col.name, guess_kind(col.name, col.type), nullable,
                            col.name in unique_cols or (col.pk and len(pk) == 1), type=col.type)
        fk = foreign.get(col.name)
        if fk is not None:
            parent_col = fk.to_column or next(
                (c.name for c in schema.get_columns(db, fk.table) if c.pk), "rowid")
            rows = db.fetchall(
                f"SELECT DISTINCT {quote_identifier(parent_col)} FROM "
                f"{quote_identifier(fk.table)} WHERE {quote_identifier(parent_col)} IS NOT NULL "
                f"LIMIT ?", (max_choices,))
            column.choices = [r[0] for r in rows]
            if not column.choices and not nullable:
                plan.missing_parents.append(fk.table)
        plan.columns.append(column)
    return plan


def _random_date(rng: random.Random) -> date:
    return date(2022, 1, 1) + timedelta(days=rng.randrange(0, 4 * 365))


def generate_value(column: ColumnPlan, rng: random.Random, serial: int,
                   person: tuple[str, str] | None = None) -> Any:
    """One value for ``column``; ``serial`` makes unique values distinct.

    ``person`` (first, last) keeps names and e-mail addresses of one row consistent.
    """
    if column.choices is not None:
        if not column.choices:
            return None
        return rng.choice(column.choices)
    if column.nullable and column.kind not in (K_FIRST, K_LAST, K_FULL) and rng.random() < 0.05:
        return None
    kind = column.kind
    first, last = person or (rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES))
    if kind == K_FIRST:
        value: Any = first
    elif kind == K_LAST:
        value = last
    elif kind == K_FULL:
        value = f"{first} {last}"
    elif kind == K_EMAIL:
        local = to_ascii(f"{first}.{last}").lower()
        number = serial if column.unique else rng.randint(1, 999)
        value = f"{local}{number}@{rng.choice(DOMAINS)}"
    elif kind == K_PHONE:
        value = f"05{rng.randint(30, 59)} {rng.randint(100, 999)} {rng.randint(10, 99)} " \
                f"{rng.randint(10, 99)}"
    elif kind == K_CITY:
        value = rng.choice(CITIES)
    elif kind == K_COUNTRY:
        value = rng.choice(("Türkiye", "Almanya", "Fransa", "İtalya", "Japonya"))
    elif kind == K_ADDRESS:
        value = f"{rng.choice(STREETS)} No:{rng.randint(1, 180)}, {rng.choice(CITIES)}"
    elif kind == K_DATE:
        value = _random_date(rng).isoformat()
    elif kind == K_DATETIME:
        moment = datetime.combine(_random_date(rng), datetime.min.time())
        value = (moment + timedelta(seconds=rng.randrange(86_400))).isoformat(sep=" ")
    elif kind == K_MONEY:
        value = round(rng.uniform(10, 5000), 2)
    elif kind == K_QUANTITY:
        value = rng.randint(1, 500)
    elif kind == K_AGE:
        value = rng.randint(18, 80)
    elif kind == K_BOOL:
        value = rng.randint(0, 1)
    elif kind == K_STATUS:
        value = rng.choice(STATUSES)
    elif kind == K_URL:
        value = f"https://www.{to_ascii(rng.choice(NOUNS))}{rng.randint(1, 99)}.com"
    elif kind == K_SENTENCE:
        value = f"{rng.choice(WORDS).capitalize()} ve {rng.choice(WORDS)} bir " \
                f"{rng.choice(NOUNS)}."
    elif kind == K_INT:
        value = rng.randint(1, 1_000_000 if column.unique else 1000)
    elif kind == K_REAL:
        value = round(rng.uniform(0, 1000), 2)
    elif kind == K_BLOB:
        value = bytes(rng.randrange(256) for _ in range(16))
    else:
        value = f"{rng.choice(WORDS).capitalize()} {rng.choice(NOUNS)}"
    if column.unique and isinstance(value, str) and kind != K_EMAIL:
        value = f"{value} #{serial}"
    return value


def to_ascii(text: str) -> str:
    """Turkish letters mapped to ASCII (for e-mail addresses and URLs)."""
    table = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    return "".join(c for c in text.translate(table) if c in string.ascii_letters + ".")


def generate_rows(plan: TablePlan, count: int, rng: random.Random,
                  start_serial: int = 1) -> list[tuple]:
    """``count`` rows of generated values (column order of ``plan.columns``)."""
    rows = []
    for i in range(count):
        person = (rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES))
        rows.append(tuple(generate_value(c, rng, start_serial + i, person)
                          for c in plan.columns))
    return rows


def preview(db: DatabaseManager, table: str, count: int = 5,
            seed: int | None = None) -> tuple[list[str], list[tuple]]:
    """Columns and a few generated rows, without inserting anything."""
    plan = plan_table(db, table)
    return [c.name for c in plan.columns], generate_rows(plan, count, random.Random(seed))


def insert_fake_rows(db: DatabaseManager, table: str, count: int,
                     seed: int | None = None, max_rounds: int = 5) -> int:
    """Insert ``count`` generated rows (fewer if constraints reject too many); returns inserted.

    Raises ValueError if a NOT NULL foreign key points to an empty parent table.
    """
    plan = plan_table(db, table)
    if plan.missing_parents:
        raise ValueError(", ".join(sorted(set(plan.missing_parents))))
    rng = random.Random(seed)
    target = quote_identifier(table)
    if plan.columns:
        names = ", ".join(quote_identifier(c.name) for c in plan.columns)
        marks = ", ".join("?" for _ in plan.columns)
        sql = f"INSERT OR IGNORE INTO {target} ({names}) VALUES ({marks})"
    else:
        sql = f"INSERT INTO {target} DEFAULT VALUES"
    inserted, serial = 0, int(db.fetchone(f"SELECT COUNT(*) FROM {target}")[0]) + 1
    with db.savepoint():
        for _round in range(max_rounds):
            missing = count - inserted
            if missing <= 0:
                break
            if not plan.columns:
                for _ in range(missing):
                    db.execute(sql)
                inserted = count
                break
            rows = generate_rows(plan, missing, rng, serial)
            serial += missing
            inserted += max(0, db.executemany(sql, rows))
    return inserted
