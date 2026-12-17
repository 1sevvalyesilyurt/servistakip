"""
scraper.py — ilan.tasimacilar.com API'sinden ilan verisi çeker.
Herkese açık POST /api/listing/searchAdverts endpoint'ini kullanır.
Gerektiğinde ilan detaylarını da çeker.
"""

import json
import logging
import time
from typing import Any
from html import unescape
import re

import requests

from config import (
    SEARCH_ENDPOINT,
    DETAIL_ENDPOINTS,
    BASE_URL,
    REQUEST_TIMEOUT,
    USER_AGENT,
    PAGE_SIZE,
    FILTER_CATEGORY,
    CATEGORY_LABELS,
    MAX_RETRIES,
    RETRY_BACKOFF,
)

logger = logging.getLogger(__name__)

# ── Oturum ────────────────────────────────────────────────────────────────
_session = requests.Session()
_session.headers.update(
    {
        "User-Agent": USER_AGENT,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Referer": BASE_URL,
    }
)


def _strip_html(text: str) -> str:
    """HTML etiketlerini ve entity'leri temizler."""
    if not text:
        return ""
    text = unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _safe_request(
    method: str,
    url: str,
    **kwargs: Any,
) -> requests.Response | None:
    """HTTP isteği yapar; hata durumunda yeniden dener."""
    kwargs.setdefault("timeout", REQUEST_TIMEOUT)

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = _session.request(method, url, **kwargs)

            if resp.status_code == 429:
                wait = RETRY_BACKOFF * attempt
                logger.warning(
                    "429 Too Many Requests — %d sn bekleniyor (deneme %d/%d)",
                    wait, attempt, MAX_RETRIES,
                )
                time.sleep(wait)
                continue

            if resp.status_code == 403:
                logger.warning(
                    "403 Forbidden — erişim engellendi, %d sn sonra tekrar denenecek",
                    RETRY_BACKOFF,
                )
                time.sleep(RETRY_BACKOFF)
                continue

            if resp.status_code >= 500:
                wait = RETRY_BACKOFF * attempt
                logger.warning(
                    "Sunucu hatası %d — %d sn bekleniyor (deneme %d/%d)",
                    resp.status_code, wait, attempt, MAX_RETRIES,
                )
                time.sleep(wait)
                continue

            return resp

        except requests.exceptions.Timeout:
            logger.warning(
                "İstek zaman aşımına uğradı (%s) — deneme %d/%d",
                url, attempt, MAX_RETRIES,
            )
            time.sleep(RETRY_BACKOFF)

        except requests.exceptions.ConnectionError:
            wait = RETRY_BACKOFF * attempt
            logger.warning(
                "Bağlantı hatası (%s) — %d sn bekleniyor (deneme %d/%d)",
                url, wait, attempt, MAX_RETRIES,
            )
            time.sleep(wait)

        except requests.exceptions.RequestException as exc:
            logger.error("Beklenmeyen istek hatası: %s", exc)
            time.sleep(RETRY_BACKOFF)

    logger.error(
        "Tüm denemeler başarısız oldu: %s", url
    )
    return None


def fetch_adverts(page: int = 1) -> list[dict[str, Any]]:
    """
    Arama API'sinden ilan listesi çeker.
    Döndürülen her ilan: {id, type, ownerName, createdAt, routes, ...}
    """
    payload = {
        "category": FILTER_CATEGORY,
        "page": page,
        "limit": PAGE_SIZE,
    }

    resp = _safe_request("POST", SEARCH_ENDPOINT, json=payload)
    if resp is None:
        return []

    try:
        data = resp.json()
    except (json.JSONDecodeError, ValueError):
        logger.error("API yanıtı JSON olarak ayrıştırılamadı")
        return []

    if data.get("code") != 200:
        logger.warning("API hata döndürdü: %s", data.get("message", "?"))
        return []

    adverts = data.get("payload", {}).get("data", [])
    logger.info(
        "Sayfa %d — %d ilan alındı (toplam: %s)",
        page,
        len(adverts),
        data.get("payload", {}).get("totalDataCount", "?"),
    )
    return adverts


def fetch_advert_detail(advert_id: str, advert_type: str) -> dict[str, Any] | None:
    """
    İlan detayını NoAuth endpoint'inden çeker.
    Döndürülen veri: {id, advertDate, description, routes, passengerTypes, ...}
    """
    endpoint = DETAIL_ENDPOINTS.get(advert_type)
    if not endpoint:
        logger.debug(
            "Bilinmeyen kategori kodu '%s' — detay çekilemiyor", advert_type
        )
        return None

    resp = _safe_request("GET", endpoint, params={"advertID": advert_id})
    if resp is None:
        return None

    try:
        data = resp.json()
    except (json.JSONDecodeError, ValueError):
        logger.error("Detay yanıtı JSON olarak ayrıştırılamadı: %s", advert_id)
        return None

    if data.get("code") != 200:
        logger.debug(
            "Detay alınamadı (%s): %s", advert_id, data.get("message", "?")
        )
        return None

    return data.get("payload")


def build_advert_link(advert_id: str, advert_type: str) -> str:
    """İlan için tarayıcıda açılabilecek URL oluşturur."""
    # Site URL yapısı: /ilan-detay/{type}/{id}
    # Ancak hash router da kullanılıyor olabilir — en genel yapı:
    type_slug_map = {
        "ivaa": "is-var-arac-ariyorum",
        "avia": "arac-var-is-ariyorum",
        "avsa": "arac-var-sofor-ariyorum",
        "sia":  "sofor-is-ariyorum",
    }
    slug = type_slug_map.get(advert_type, advert_type)
    return f"{BASE_URL}/{slug}/{advert_id}"


def parse_advert(raw: dict[str, Any], detail: dict[str, Any] | None = None) -> dict[str, Any]:
    """
    API'den gelen ham ilan verisini standart formata dönüştürür.
    """
    advert_type = raw.get("type", "")
    advert_id = raw.get("id", "")

    # Rotalardan şehir/ilçe ve güzergah/saat bilgisini çıkar
    routes = (detail or {}).get("routes") or raw.get("routes") or []
    cities: list[str] = []
    districts: list[str] = []
    parsed_routes: list[dict[str, str]] = []
    for r in routes:
        sc = (r.get("startCity") or "").strip()
        sd = (r.get("startDistrict") or "").strip()
        sn = (r.get("startNeighbourhood") or "").strip()
        ec = (r.get("endCity") or "").strip()
        ed = (r.get("endDistrict") or "").strip()
        en = (r.get("endNeighbourhood") or "").strip()
        st = (r.get("startTime") or r.get("entryTime") or "").strip()
        et = (r.get("endTime") or r.get("leaveTime") or "").strip()

        if sc and sc not in cities:
            cities.append(sc)
        if ec and ec not in cities:
            cities.append(ec)
        if sd and sd not in districts:
            districts.append(sd)
        if ed and ed not in districts:
            districts.append(ed)

        if any((sc, sd, sn, ec, ed, en, st, et)):
            parsed_routes.append(
                {
                    "start_city": sc,
                    "start_district": sd,
                    "start_neighbourhood": sn,
                    "end_city": ec,
                    "end_district": ed,
                    "end_neighbourhood": en,
                    "start_time": st,
                    "end_time": et,
                }
            )

    city_str = ", ".join(cities) if cities else ""
    district_str = ", ".join(districts) if districts else ""

    # Detay bilgileri
    description = ""
    passenger_type = ""
    vehicle_size = ""
    phone = ""
    contact_name = ""
    distance = raw.get("distance")
    work_days = raw.get("workDays")

    if detail:
        description = _strip_html(detail.get("description", ""))
        passenger_type = (detail.get("passengerTypes") or "").strip()
        raw_size = str(detail.get("size") or "").strip()
        if raw_size not in ("", "-", "0"):
            vehicle_size = raw_size
        if detail.get("distance") is not None:
            distance = detail.get("distance")
        if detail.get("workDays") is not None:
            work_days = detail.get("workDays")
        advert_owner = detail.get("advertOwner") or {}
        if isinstance(advert_owner, dict):
            phone = str(advert_owner.get("phoneNumber") or "").strip()
            contact_name = str(advert_owner.get("fullName") or "").strip()

    def _clean_positive_num(val: Any) -> str:
        if val is None or val == "" or val == "-":
            return ""
        try:
            num = float(val)
            if num <= 0:
                return ""
            return str(int(num)) if num.is_integer() else str(num)
        except (TypeError, ValueError):
            return str(val).strip()

    distance_str = _clean_positive_num(distance)
    work_days_str = _clean_positive_num(work_days)

    # Başlık oluştur (API'de doğrudan "title" alanı yok; ownerName + kategori)
    owner = raw.get("ownerName", "")
    category_label = CATEGORY_LABELS.get(advert_type, advert_type)
    title = f"{owner} — {category_label}"
    if passenger_type:
        title += f" ({passenger_type})"

    link = build_advert_link(advert_id, advert_type)

    return {
        "id": advert_id,
        "title": title,
        "category": advert_type,
        "category_label": category_label,
        "city": city_str,
        "district": district_str,
        "advert_date": raw.get("createdAt", ""),
        "description": description,
        "link": link,
        "passenger_type": passenger_type,
        "owner_name": owner,
        "routes": parsed_routes,
        "vehicle_size": vehicle_size,
        "distance": distance_str,
        "work_days": work_days_str,
        "phone": phone,
        "contact_name": contact_name,
        "raw_json": json.dumps(raw, ensure_ascii=False),
    }
