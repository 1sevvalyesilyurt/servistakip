"""
main.py — İlan takip uygulamasının ana giriş noktası.

İlk çalıştırmada mevcut ilanları sessizce veritabanına kaydeder.
Sonraki döngülerde yeni ilanları tespit edip filtrelere uyanlara
Telegram bildirimi gönderir.
"""

import argparse
import logging
import os
import sys
import time
from datetime import datetime, timezone

from config import (
    CHECK_INTERVAL,
    FILTER_CATEGORY,
    FILTER_CITY,
    FILTER_TYPE,
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_IDS,
)
from database import (
    init_db,
    finalize_db,
    advert_exists,
    save_advert,
    mark_notified,
    get_advert_count,
    get_known_ids,
)
from scraper import fetch_adverts, fetch_advert_detail, parse_advert
from filters import matches_filters
from notifier import send_telegram_notification, send_startup_message

# ── Loglama yapılandırması ────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  [%(levelname)s]  %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("ilan_takip.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger("main")


def _write_github_output(key: str, value: str) -> None:
    """GitHub Actions adım çıktısına anahtar=değer yazar."""
    output_path = os.getenv("GITHUB_OUTPUT")
    if not output_path:
        return
    try:
        with open(output_path, "a", encoding="utf-8") as fh:
            fh.write(f"{key}={value}\n")
    except OSError as exc:
        logger.warning("GITHUB_OUTPUT yazılamadı: %s", exc)


def process_adverts(is_initial_run: bool = False) -> tuple[int, int]:
    """
    API'den ilan çeker, filtreler ve bildirim gönderir.
    Döndürülen değer: (veritabanına eklenen yeni ilan sayısı, gönderilen bildirim sayısı).
    """
    new_saved = 0
    notifications_sent = 0
    known_ids = get_known_ids()

    # İlk sayfa
    adverts = fetch_adverts(page=1)
    if not adverts:
        logger.warning("API'den ilan alınamadı")
        return 0, 0

    if is_initial_run:
        logger.info(
            "İlk çalıştırma — %d ilan veritabanına kaydediliyor (bildirim gönderilmeyecek)",
            len(adverts),
        )

    for raw in adverts:
        advert_id = raw.get("id", "")
        if not advert_id:
            continue

        # Zaten varsa atla
        if advert_id in known_ids:
            continue

        advert_type = raw.get("type", "")

        # İlk çalıştırmada sadece mevcut ilan ID'lerini kaydetmek yeterli;
        # detay çağrısı yapmadan hızlıca veritabanını doldur.
        detail = None if is_initial_run else fetch_advert_detail(advert_id, advert_type)

        # Standart formata dönüştür
        parsed = parse_advert(raw, detail)

        # Veritabanına kaydet
        save_advert(
            advert_id=parsed["id"],
            title=parsed["title"],
            category=parsed["category"],
            city=parsed["city"],
            district=parsed["district"],
            advert_date=parsed["advert_date"],
            description=parsed["description"],
            link=parsed["link"],
            notified=is_initial_run,
            passenger_type=parsed.get("passenger_type", ""),
            owner_name=parsed.get("owner_name", ""),
            raw_json=parsed.get("raw_json", ""),
        )
        known_ids.add(advert_id)
        new_saved += 1

        # İlk çalıştırmada bildirim gönderme
        if is_initial_run:
            continue

        # Filtrelere uyuyor mu?
        if matches_filters(parsed):
            logger.info("🔔 Filtreye uyan yeni ilan: %s", parsed["title"])
            success = send_telegram_notification(parsed)
            if success:
                mark_notified(advert_id)
                notifications_sent += 1
        else:
            # Filtreye uymasa da bildirim gönderildi olarak işaretle
            # (tekrar gönderilmesin)
            mark_notified(advert_id)
            logger.debug(
                "İlan filtreye uymadı: %s (%s)", parsed["title"], advert_id
            )

        # API'ye yük bindirmemek için küçük bekleme
        time.sleep(0.3)

    return new_saved, notifications_sent


def run_once() -> None:
    """Tek bir kontrol döngüsü çalıştırır ve çıkar (GitHub Actions / cron için)."""
    logger.info("=" * 60)
    logger.info("🚀 İlan Takip Botu (tek seferlik mod) çalışıyor…")
    logger.info(
        "   Filtreler → Kategori: %s | Tür: %s | Şehir: %s",
        FILTER_CATEGORY, FILTER_TYPE, FILTER_CITY or "TÜM",
    )
    logger.info("=" * 60)

    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_IDS:
        logger.error(
            "❌ TELEGRAM_BOT_TOKEN veya TELEGRAM_CHAT_ID tanımlı değil! "
            "GitHub Secrets ayarlarını kontrol edin."
        )
        sys.exit(1)

    init_db()
    existing_count = get_advert_count()
    is_initial = existing_count == 0

    if is_initial:
        logger.info("İlk çalıştırma tespit edildi — mevcut ilanlar yükleniyor…")
        new_saved, _ = process_adverts(is_initial_run=True)
        count_after = get_advert_count()
        if count_after > 0:
            logger.info("✅ %d mevcut ilan veritabanına kaydedildi", count_after)
            send_startup_message(count_after)
        else:
            logger.warning("İlk çalıştırmada ilan kaydedilemedi")
    else:
        logger.info("Veritabanında %d ilan mevcut — yeni ilanlar kontrol ediliyor…", existing_count)
        new_saved, sent = process_adverts(is_initial_run=False)
        if sent > 0:
            logger.info("📬 %d yeni ilan kaydedildi, %d bildirim gönderildi", new_saved, sent)
        elif new_saved > 0:
            logger.info("✔ %d yeni ilan kaydedildi (filtreye uyan yok)", new_saved)
        else:
            logger.info("✔ Yeni ilan yok")

    finalize_db()
    _write_github_output("db_updated", "true" if new_saved > 0 else "false")


def main() -> None:
    """Ana döngü."""
    logger.info("=" * 60)
    logger.info("🚀 İlan Takip Botu başlatılıyor…")
    logger.info(
        "   Filtreler → Kategori: %s | Tür: %s | Şehir: %s",
        FILTER_CATEGORY, FILTER_TYPE, FILTER_CITY or "TÜM",
    )
    logger.info("   Kontrol aralığı: %d saniye", CHECK_INTERVAL)
    logger.info("=" * 60)

    # Veritabanını başlat
    init_db()

    # İlk çalıştırma kontrolü
    existing_count = get_advert_count()
    is_initial = existing_count == 0

    if is_initial:
        logger.info("İlk çalıştırma tespit edildi — mevcut ilanlar yükleniyor…")
        process_adverts(is_initial_run=True)
        count_after = get_advert_count()
        logger.info("✅ %d mevcut ilan veritabanına kaydedildi", count_after)
        send_startup_message(count_after)
    else:
        logger.info("Veritabanında %d ilan mevcut — devam ediliyor", existing_count)
        send_startup_message(existing_count)

    # Ana döngü
    while True:
        try:
            logger.info("─" * 40)
            logger.info("🔍 Yeni ilanlar kontrol ediliyor…")
            _, sent = process_adverts(is_initial_run=False)
            if sent > 0:
                logger.info("📬 %d yeni bildirim gönderildi", sent)
            else:
                logger.info("✔ Yeni ilan yok")

        except KeyboardInterrupt:
            logger.info("⛔ Kullanıcı tarafından durduruldu")
            break

        except Exception as exc:
            logger.exception("❌ Beklenmeyen hata: %s", exc)
            logger.info(
                "⏳ %d saniye sonra tekrar denenecek…", CHECK_INTERVAL
            )

        # Sonraki kontrol döngüsü
        try:
            time.sleep(CHECK_INTERVAL)
        except KeyboardInterrupt:
            logger.info("⛔ Kullanıcı tarafından durduruldu")
            break


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Taşımacılar.com İlan Takip Botu")
    parser.add_argument(
        "--once",
        action="store_true",
        help="Tek seferlik kontrol yapıp çıkar (GitHub Actions / cron için)",
    )
    args = parser.parse_args()
    if args.once:
        run_once()
    else:
        main()
