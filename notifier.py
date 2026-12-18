"""
notifier.py — Telegram Bot API aracılığıyla bildirim gönderir.
"""

from datetime import datetime, timedelta, timezone
from html import escape
import logging
import re
from typing import Any

import requests

from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_IDS, REQUEST_TIMEOUT

logger = logging.getLogger(__name__)

TELEGRAM_SEND_URL = "https://api.telegram.org/bot{token}/sendMessage"


def _truncate(text: str, max_len: int = 500) -> str:
    """Telegram mesaj uzunluğu sınırına uymak için metni kısaltır."""
    if len(text) <= max_len:
        return text
    return text[: max_len - 3] + "..."


def _format_point(city: str, district: str, neighbourhood: str, include_city: bool) -> str:
    """Tek bir başlangıç veya bitiş noktasını okunaklı formata çevirir."""
    parts: list[str] = []
    if include_city and city:
        parts.append(city)
    if district and neighbourhood and neighbourhood.lower() != district.lower():
        parts.append(f"{district} ({neighbourhood})")
    elif district:
        parts.append(district)
    elif neighbourhood:
        parts.append(neighbourhood)
    elif city and not parts:
        parts.append(city)
    return ", ".join(parts) or "—"


def _format_routes_block(routes: list[dict[str, str]]) -> str:
    """Güzergah (nereden → nereye) ve saat aralığı satırlarını oluşturur."""
    if not routes:
        return ""

    if len(routes) == 1:
        r = routes[0]
        diff_cities = bool(
            r.get("start_city")
            and r.get("end_city")
            and r.get("start_city") != r.get("end_city")
        )
        start_pt = _format_point(
            r.get("start_city", ""),
            r.get("start_district", ""),
            r.get("start_neighbourhood", ""),
            include_city=diff_cities,
        )
        end_pt = _format_point(
            r.get("end_city", ""),
            r.get("end_district", ""),
            r.get("end_neighbourhood", ""),
            include_city=diff_cities,
        )
        st = r.get("start_time", "")
        et = r.get("end_time", "")
        time_range = f"{st} - {et}" if (st and et) else (st or et)

        lines = [f"🛣️ <b>Güzergah:</b> {escape(start_pt)} → {escape(end_pt)}"]
        if time_range:
            lines.append(f"⏰ <b>Saat:</b> {escape(time_range)}")
        return "\n".join(lines) + "\n"

    lines = ["🛣️ <b>Güzergah &amp; Saatler:</b>"]
    for r in routes:
        diff_cities = bool(
            r.get("start_city")
            and r.get("end_city")
            and r.get("start_city") != r.get("end_city")
        )
        start_pt = _format_point(
            r.get("start_city", ""),
            r.get("start_district", ""),
            r.get("start_neighbourhood", ""),
            include_city=diff_cities,
        )
        end_pt = _format_point(
            r.get("end_city", ""),
            r.get("end_district", ""),
            r.get("end_neighbourhood", ""),
            include_city=diff_cities,
        )
        st = r.get("start_time", "")
        et = r.get("end_time", "")
        time_range = f"{st} - {et}" if (st and et) else (st or et)

        route_str = f"{escape(start_pt)} → {escape(end_pt)}"
        if time_range:
            lines.append(f"  • <b>{escape(time_range)}</b> | {route_str}")
        else:
            lines.append(f"  • {route_str}")
    return "\n".join(lines) + "\n"


def _format_phone(raw_phone: str) -> str:
    """Telefon numarasını Telegram'da tek dokunuşla aranabilir (+90 ...) biçime getirir."""
    cleaned = re.sub(r"[^\d+]", "", raw_phone or "")
    if not cleaned:
        return ""
    digits = cleaned.lstrip("+")
    if len(digits) == 11 and digits.startswith("0"):
        digits = "90" + digits[1:]
    elif len(digits) == 10 and digits[0] in ("2", "3", "4", "5", "8"):
        digits = "90" + digits
    if len(digits) == 12 and digits.startswith("90"):
        return f"+90 {digits[2:5]} {digits[5:8]} {digits[8:10]} {digits[10:12]}"
    return raw_phone.strip()


def _format_extra_details(advert: dict[str, Any]) -> str:
    """Araç kapasitesi, mesafe (km), çalışma günü ve telefon satırlarını oluşturur."""
    lines: list[str] = []

    meta_parts: list[str] = []
    vehicle_size = str(advert.get("vehicle_size") or "").strip()
    distance = str(advert.get("distance") or "").strip()
    work_days = str(advert.get("work_days") or "").strip()

    if vehicle_size:
        meta_parts.append(f"🚐 <b>Araç:</b> {escape(vehicle_size)}")
    if distance:
        meta_parts.append(f"📏 <b>Mesafe:</b> {escape(distance)} km")
    if work_days:
        meta_parts.append(f"🗓️ <b>Gün:</b> {escape(work_days)} gün")
    if meta_parts:
        lines.append("  |  ".join(meta_parts))

    phone = _format_phone(str(advert.get("phone") or ""))
    if phone:
        contact_name = str(advert.get("contact_name") or "").strip()
        owner_name = str(advert.get("owner_name") or "").strip()
        if contact_name and contact_name.lower() != owner_name.lower():
            lines.append(f"📞 <b>Telefon:</b> {escape(phone)} ({escape(contact_name)})")
        else:
            lines.append(f"📞 <b>Telefon:</b> {escape(phone)}")

    return ("\n".join(lines) + "\n") if lines else ""


def send_telegram_notification(advert: dict[str, Any]) -> bool:
    """
    Tek bir ilan için tanımlı tüm Telegram alıcılarına bildirim gönderir.
    En az bir alıcıya başarıyla giderse True, aksi halde False döndürür.
    """
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_IDS:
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

    routes_block = _format_routes_block(advert.get("routes") or [])
    extra_block = _format_extra_details(advert)

    message = (
        "🚚 <b>Yeni İlan Bulundu</b>\n\n"
        f"📌 <b>Başlık:</b> {title}\n"
        f"📂 <b>Kategori:</b> {category_label}\n"
        f"📍 <b>Konum:</b> {location}\n"
        f"{routes_block}"
        f"{extra_block}"
        f"📅 <b>Tarih:</b> {date_str}\n"
        f"📝 <b>Açıklama:</b> {description}\n\n"
        f"🔗 <a href=\"{link}\">İlanı aç</a>"
    )

    url = TELEGRAM_SEND_URL.format(token=TELEGRAM_BOT_TOKEN)
    any_success = False

    for chat_id in TELEGRAM_CHAT_IDS:
        payload = {
            "chat_id": chat_id,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        try:
            resp = requests.post(url, json=payload, timeout=REQUEST_TIMEOUT)
            if resp.status_code == 200 and resp.json().get("ok"):
                logger.info(
                    "Telegram bildirimi gönderildi: %s → chat_id=%s",
                    advert.get("id", "?"),
                    chat_id,
                )
                any_success = True
            else:
                logger.warning(
                    "Telegram API hatası (chat_id=%s, %d): %s",
                    chat_id,
                    resp.status_code,
                    resp.text[:200],
                )
        except requests.exceptions.RequestException as exc:
            logger.error("Telegram isteği başarısız (chat_id=%s): %s", chat_id, exc)

    return any_success


def send_startup_message(advert_count: int) -> None:
    """Uygulama başlatıldığında tanımlı tüm alıcılara bilgilendirme mesajı gönderir."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_IDS:
        return

    message = (
        "✅ <b>İlan Takip Botu Başlatıldı</b>\n\n"
        f"📊 Veritabanındaki ilan sayısı: {advert_count}\n"
        "🔄 Yeni ilanlar izleniyor..."
    )

    url = TELEGRAM_SEND_URL.format(token=TELEGRAM_BOT_TOKEN)
    for chat_id in TELEGRAM_CHAT_IDS:
        payload = {
            "chat_id": chat_id,
            "text": message,
            "parse_mode": "HTML",
        }
        try:
            resp = requests.post(url, json=payload, timeout=REQUEST_TIMEOUT)
            if resp.status_code == 200 and resp.json().get("ok"):
                logger.info("Başlangıç bildirimi gönderildi (chat_id=%s)", chat_id)
            else:
                logger.warning(
                    "Başlangıç bildirimi gönderilemedi (chat_id=%s): %s",
                    chat_id,
                    resp.text[:200],
                )
        except requests.exceptions.RequestException as exc:
            logger.error("Başlangıç bildirimi hatası (chat_id=%s): %s", chat_id, exc)
