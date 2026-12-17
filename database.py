"""
database.py — SQLite veritabanı işlemleri.
İlanların kaydedilmesi, bildirim durumunun güncellenmesi ve
daha önce görülmüş ilanların kontrol edilmesi.
"""

import sqlite3
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from config import DATABASE_PATH

logger = logging.getLogger(__name__)

# ── Veritabanı şeması ─────────────────────────────────────────────────────
CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS adverts (
    id               TEXT PRIMARY KEY,
    title            TEXT,
    category         TEXT,
    city             TEXT,
    district         TEXT,
    advert_date      TEXT,
    description      TEXT,
    link             TEXT,
    first_seen       TEXT NOT NULL,
    notified         INTEGER NOT NULL DEFAULT 0,
    passenger_type   TEXT,
    owner_name       TEXT,
    raw_json         TEXT
);
"""

CREATE_INDEX_SQL = """
CREATE INDEX IF NOT EXISTS idx_adverts_notified ON adverts(notified);
"""


def get_connection() -> sqlite3.Connection:
    """Thread-safe bağlantı oluşturur."""
    db_path = Path(DATABASE_PATH)
    if db_path.parent and str(db_path.parent) not in ("", "."):
        db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def finalize_db() -> None:
    """WAL dosyasını ana veritabanına yazar ve tek dosya haline getirir."""
    conn = get_connection()
    try:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
        conn.execute("PRAGMA journal_mode=DELETE;")
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    """Veritabanı tablolarını oluşturur."""
    conn = get_connection()
    try:
        conn.execute(CREATE_TABLE_SQL)
        conn.execute(CREATE_INDEX_SQL)
        conn.commit()
        logger.info("Veritabanı başarıyla başlatıldı: %s", DATABASE_PATH)
    finally:
        conn.close()


def advert_exists(advert_id: str) -> bool:
    """Belirtilen ilan veritabanında var mı kontrol eder."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT 1 FROM adverts WHERE id = ?", (advert_id,)
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def save_advert(
    advert_id: str,
    title: str,
    category: str,
    city: str,
    district: str,
    advert_date: str,
    description: str,
    link: str,
    notified: bool = False,
    passenger_type: str = "",
    owner_name: str = "",
    raw_json: str = "",
) -> None:
    """Yeni ilanı veritabanına kaydeder."""
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO adverts
                (id, title, category, city, district, advert_date,
                 description, link, first_seen, notified, passenger_type,
                 owner_name, raw_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                advert_id,
                title,
                category,
                city,
                district,
                advert_date,
                description,
                link,
                datetime.now(timezone.utc).isoformat(),
                1 if notified else 0,
                passenger_type,
                owner_name,
                raw_json,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def mark_notified(advert_id: str) -> None:
    """İlanı 'bildirim gönderildi' olarak işaretler."""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE adverts SET notified = 1 WHERE id = ?", (advert_id,)
        )
        conn.commit()
    finally:
        conn.close()


def get_advert_count() -> int:
    """Veritabanındaki toplam ilan sayısını döndürür."""
    conn = get_connection()
    try:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM adverts").fetchone()
        return row["cnt"] if row else 0
    finally:
        conn.close()


def get_known_ids() -> set[str]:
    """Veritabanındaki tüm ilan ID'lerini döndürür."""
    conn = get_connection()
    try:
        rows = conn.execute("SELECT id FROM adverts").fetchall()
        return {r["id"] for r in rows}
    finally:
        conn.close()
