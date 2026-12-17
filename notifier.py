"""
notifier.py — Telegram Bot API aracılığıyla bildirim gönderir.
"""

from datetime import datetime, timedelta, timezone
from html import escape
import logging
from typing import Any

import requests

from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, REQUEST_TIMEOUT

logger = logging.getLogger(__name__)

TELEGRAM_SEND_URL = "https://api.telegram.org/bot{token}/sendMessage"


def _truncate(text: str, max_len: int = 300) -> str:
    """Telegram mesaj uzunluğu sınırına uymak için metni kısaltır."""
    if len(text) <= max_len:
        return text
    return text[: max_len - 3] + "..."


def send_telegram_notification(advert: dict[str, Any]) -> bool:
    """
    Tek bir ilan için Telegram bildirimi gönderir.
    Başarılıysa True, hata olursa False döndürür.
    """
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        logger.warning(
            "Telegram token veya chat ID tanımlı değil — bildirim gönderilemiyor"
        )
        return False

    # Mesaj formatı
    description = _truncate(advert.get("description", "—") or "—")
    location_parts = []
    if advert.get("city"):
        location_parts.append(advert["city"])
    if advert.get("district"):
        location_parts.append(advert["district"])
    location = " / ".join(location_parts) or "—"

    # Tarih formatla (UTC -> Türkiye saati UTC+3)
    raw_date = advert.get("advert_date", "")
    date_str = raw_date or "—"
    if raw_date and "T" in raw_date:
        try:
            dt = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
            tr_tz = timezone(timedelta(hours=3))
            date_str = dt.astimezone(tr_tz).strftime("%d.%m.%Y %H:%M")
        except ValueError:
            date_str = raw_date.replace("T", " ").split(".")[0]

    title = escape(str(advert.get("title", "—") or "—"))
    category_label = escape(str(advert.get("category_label", advert.get("category", "—")) or "—"))
    location = escape(location)
    date_str = escape(date_str)
    description = escape(description)
    link = escape(str(advert.get("link", "#") or "#"), quote=True)

    message = (
        "🚚 <b>Yeni İlan Bulundu</b>\n\n"
        f"📌 <b>Başlık:</b> {title}\n"
        f"📂 <b>Kategori:</b> {category_label}\n"
        f"📍 <b>Konum:</b> {location}\n"
        f"📅 <b>Tarih:</b> {date_str}\n"
        f"📝 <b>Açıklama:</b> {description}\n\n"
        f"🔗 <a href=\"{link}\">İlanı aç</a>"
    )

    url = TELEGRAM_SEND_URL.format(token=TELEGRAM_BOT_TOKEN)
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }

    try:
        resp = requests.post(url, json=payload, timeout=REQUEST_TIMEOUT)
        if resp.status_code == 200 and resp.json().get("ok"):
            logger.info(
                "Telegram bildirimi gönderildi: %s", advert.get("id", "?")
            )
            return True
        else:
            logger.warning(
                "Telegram API hatası (%d): %s",
                resp.status_code,
                resp.text[:200],
            )
            return False

    except requests.exceptions.RequestException as exc:
        logger.error("Telegram isteği başarısız: %s", exc)
        return False


def send_startup_message(advert_count: int) -> None:
    """Uygulama başlatıldığında bilgilendirme mesajı gönderir."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return

    message = (
        "✅ <b>İlan Takip Botu Başlatıldı</b>\n\n"
        f"📊 Veritabanındaki ilan sayısı: {advert_count}\n"
        "🔄 Yeni ilanlar izleniyor..."
    )

    url = TELEGRAM_SEND_URL.format(token=TELEGRAM_BOT_TOKEN)
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
    }

    try:
        resp = requests.post(url, json=payload, timeout=REQUEST_TIMEOUT)
        if resp.status_code == 200 and resp.json().get("ok"):
            logger.info("Başlangıç bildirimi gönderildi")
        else:
            logger.warning("Başlangıç bildirimi gönderilemedi: %s", resp.text[:200])
    except requests.exceptions.RequestException as exc:
        logger.error("Başlangıç bildirimi hatası: %s", exc)
