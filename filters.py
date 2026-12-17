"""
filters.py — İlanları kullanıcının belirlediği filtrelere göre süzer.
"""

import logging
from typing import Any

from config import (
    FILTER_CITY,
    FILTER_DISTRICTS,
    FILTER_TITLE_KEYWORDS,
    FILTER_DESC_KEYWORDS,
    FILTER_EXCLUDE_KEYWORDS,
    FILTER_TYPE,
    PASSENGER_TYPE_MAP,
)

logger = logging.getLogger(__name__)


def _normalize(text: str) -> str:
    """Türkçe karşılaştırma için normalize eder."""
    return (
        text.replace("İ", "i")
        .replace("I", "ı")
        .lower()
        .strip()
    )


def matches_filters(advert: dict[str, Any]) -> bool:
    """
    Filtreleri uygular; tüm koşulları sağlayan ilan için True döndürür.
    """
    # ── Şehir filtresi ────────────────────────────────────────────────
    if FILTER_CITY and FILTER_CITY.lower() != "all":
        city = _normalize(advert.get("city", ""))
        filter_city = _normalize(FILTER_CITY)
        # "İstanbul" araması "İstanbul (Avrupa)" ve "İstanbul (Anadolu)"yu eşlesin
        if filter_city not in city:
            logger.debug(
                "Şehir eşleşmedi: '%s' ∌ '%s'", city, filter_city
            )
            return False

    # ── İlçe filtresi ─────────────────────────────────────────────────
    if FILTER_DISTRICTS:
        district = _normalize(advert.get("district", ""))
        matched = any(
            _normalize(d) in district for d in FILTER_DISTRICTS
        )
        if not matched:
            logger.debug(
                "İlçe eşleşmedi: '%s' ∉ %s", district, FILTER_DISTRICTS
            )
            return False

    # ── İlan türü filtresi (Personel / Okul / Turizm) ─────────────────
    if FILTER_TYPE and FILTER_TYPE.lower() != "all":
        expected_type = PASSENGER_TYPE_MAP.get(
            FILTER_TYPE.lower(), FILTER_TYPE
        )
        passenger_type = advert.get("passenger_type", "")
        if expected_type.lower() not in passenger_type.lower():
            logger.debug(
                "Yolcu tipi eşleşmedi: '%s' ≠ '%s'",
                passenger_type, expected_type,
            )
            return False

    # ── Hariç tutulacak kelimeler ──────────────────────────────────────
    if FILTER_EXCLUDE_KEYWORDS:
        haystack = _normalize(
            advert.get("title", "") + " " + advert.get("description", "")
        )
        for word in FILTER_EXCLUDE_KEYWORDS:
            if _normalize(word) in haystack:
                logger.debug("Hariç tutma kelimesi bulundu: '%s'", word)
                return False

    # ── Başlık / sahip adında aranan kelimeler (OR) ────────────────────
    if FILTER_TITLE_KEYWORDS:
        title = _normalize(advert.get("title", ""))
        matched = any(_normalize(k) in title for k in FILTER_TITLE_KEYWORDS)
        if not matched:
            logger.debug(
                "Başlık kelimesi eşleşmedi: '%s'", advert.get("title", "")
            )
            return False

    # ── Açıklamada aranan kelimeler (OR) ───────────────────────────────
    if FILTER_DESC_KEYWORDS:
        desc = _normalize(advert.get("description", ""))
        matched = any(_normalize(k) in desc for k in FILTER_DESC_KEYWORDS)
        if not matched:
            logger.debug(
                "Açıklama kelimesi eşleşmedi (ilan %s)", advert.get("id", "")
            )
            return False

    return True
