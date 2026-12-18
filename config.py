"""
config.py — Uygulama yapılandırma dosyası.
Tüm ayarlar .env dosyasından okunur; .env yoksa varsayılan değerler kullanılır.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# .env dosyasını yükle
load_dotenv(Path(__file__).resolve().parent / ".env")

# ── Telegram ──────────────────────────────────────────────────────────────
TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID: str = os.getenv("TELEGRAM_CHAT_ID", "")
TELEGRAM_CHAT_IDS: list[str] = list(
    dict.fromkeys(
        cid.strip()
        for cid in TELEGRAM_CHAT_ID.replace(";", ",").replace("\n", ",").split(",")
        if cid.strip()
    )
)

# ── Kontrol aralığı (saniye) ──────────────────────────────────────────────
CHECK_INTERVAL: int = int(os.getenv("CHECK_INTERVAL", "60"))

# ── API ───────────────────────────────────────────────────────────────────
BASE_URL: str = "https://ilan.tasimacilar.com"
SEARCH_ENDPOINT: str = f"{BASE_URL}/api/listing/searchAdverts"

# Detay endpoint'leri – kategori koduna göre
DETAIL_ENDPOINTS: dict[str, str] = {
    "ivaa": f"{BASE_URL}/api/listing/getHaveJobLookVehicleAdvertDetailNoAuth",
    "avia": f"{BASE_URL}/api/listing/getHaveVehicleLookJobAdvertDetailNoAuth",
    "avsa": f"{BASE_URL}/api/listing/getHaveVehicleLookDriverAdvertDetailNoAuth",
    "sia":  f"{BASE_URL}/api/listing/getDriverLookJobAdvertDetailNoAuth",
}

# ── HTTP ──────────────────────────────────────────────────────────────────
REQUEST_TIMEOUT: int = int(os.getenv("REQUEST_TIMEOUT", "15"))
USER_AGENT: str = (
    "TasimacilarIlanTakip/1.0 "
    "(+https://github.com/user/servis-takip; bildirim botu)"
)

# Sayfa başına ilan sayısı (API limiti)
PAGE_SIZE: int = int(os.getenv("PAGE_SIZE", "20"))

# ── Filtre ayarları ───────────────────────────────────────────────────────
# Kategori kodu:  all | ivaa | avia | avsa | sia
#   ivaa = İŞ (İş var, araç arıyorum)
#   avia = ARAÇ (Araç var, iş arıyorum)
#   avsa = ŞOFÖR (Araç var, şoför arıyorum)
#   sia  = ŞOFÖR (Şoför, iş arıyorum)
#   all  = HEPSİ
FILTER_CATEGORY: str = os.getenv("FILTER_CATEGORY", "all")

# İlan / yolcu tipi:  personel | okul | turizm | all
#   personel = Personel Taşımacılığı (Personel Servisi)
#   okul     = Okul Taşımacılığı (Okul Servisi)
#   turizm   = Turizm Taşımacılığı (Turizm)
#   all      = HEPSİ
FILTER_TYPE: str = os.getenv("FILTER_TYPE", "all")

# Şehir filtresi (büyük-küçük harf duyarsız; boşsa filtre uygulanmaz)
FILTER_CITY: str = os.getenv("FILTER_CITY", "İstanbul")

# İlçe filtresi (virgülle ayrılmış liste; boşsa tüm ilçeler)
FILTER_DISTRICTS: list[str] = [
    d.strip()
    for d in os.getenv("FILTER_DISTRICTS", "").split(",")
    if d.strip()
]

# Başlıkta veya sahip adında aranacak kelimeler (OR mantığı; boşsa filtre uygulanmaz)
FILTER_TITLE_KEYWORDS: list[str] = [
    k.strip().lower()
    for k in os.getenv("FILTER_TITLE_KEYWORDS", "").split(",")
    if k.strip()
]

# Açıklamada aranacak kelimeler (OR mantığı; boşsa filtre uygulanmaz)
FILTER_DESC_KEYWORDS: list[str] = [
    k.strip().lower()
    for k in os.getenv("FILTER_DESC_KEYWORDS", "").split(",")
    if k.strip()
]

# Hariç tutulacak kelimeler (başlıkta veya açıklamada geçiyorsa ilan atlanır)
FILTER_EXCLUDE_KEYWORDS: list[str] = [
    k.strip().lower()
    for k in os.getenv("FILTER_EXCLUDE_KEYWORDS", "").split(",")
    if k.strip()
]

# ── Veritabanı ────────────────────────────────────────────────────────────
DATABASE_PATH: str = os.getenv("DATABASE_PATH", "adverts.db")

# ── Hata yönetimi ─────────────────────────────────────────────────────────
MAX_RETRIES: int = int(os.getenv("MAX_RETRIES", "5"))
RETRY_BACKOFF: int = int(os.getenv("RETRY_BACKOFF", "30"))  # saniye

# Kategori kod → Türkçe etiket eşlemesi
CATEGORY_LABELS: dict[str, str] = {
    "ivaa": "İŞ İLANI (Araç Aranıyor)",
    "avia": "ARAÇ İLANI (İş Aranıyor)",
    "avsa": "ŞOFÖR İLANI (Şoför Aranıyor)",
    "sia":  "ŞOFÖR İLANI (İş Arıyor)",
    "all":  "TÜM KATEGORİLER",
}

# Yolcu tipi eşlemesi (API değeri → filtre karşılığı)
PASSENGER_TYPE_MAP: dict[str, str] = {
    "personel": "Personel Taşımacılığı",
    "okul":     "Okul Taşımacılığı",
    "turizm":   "Turizm Taşımacılığı",
}
