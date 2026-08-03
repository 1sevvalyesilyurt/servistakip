# 🚚 Taşımacılar.com İlan Takip Botu

[ilan.tasimacilar.com](https://ilan.tasimacilar.com) sitesine yeni eklenen ilanları takip edip filtrelere uyan ilanları **Telegram** üzerinden bildiren Python uygulaması.

## ✨ Özellikler

- **Otomatik takip**: Siteyi belirli aralıklarla kontrol eder (varsayılan: 60 sn)
- **Akıllı filtreleme**: Kategori, tür, şehir, ilçe ve anahtar kelimeye göre süzme
- **Telegram bildirimi**: Filtreye uyan yeni ilanlar için anlık bildirim
- **Tekrar bildirimi yok**: Her ilan için yalnızca bir kez bildirim gönderilir
- **SQLite veritabanı**: Tüm ilanlar kalıcı olarak saklanır
- **Hata toleransı**: Site kapalıysa bile program kapanmaz, yeniden dener
- **Docker desteği**: Sunucuda kesintisiz çalışma için Dockerfile

## 📁 Dosya Yapısı

```
servis-takip/
├── main.py            # Ana giriş noktası ve döngü
├── scraper.py         # API'den ilan çekme
├── filters.py         # İlan filtreleme mantığı
├── notifier.py        # Telegram bildirim gönderme
├── database.py        # SQLite veritabanı işlemleri
├── config.py          # Yapılandırma ayarları
├── requirements.txt   # Python bağımlılıkları
├── .env.example       # Örnek ortam değişkenleri
├── .gitignore         # Git dışında tutulacak dosyalar
├── Dockerfile         # Docker imajı
└── README.md          # Bu dosya
```

## 🔧 Kurulum

### 1. Python Ortamının Kurulması

Python 3.10 veya üzeri gereklidir.

```bash
# Python sürümünü kontrol et
python3 --version

# Projeyi indir veya klonla
cd servis-takip

# Sanal ortam oluştur
python3 -m venv venv

# Sanal ortamı etkinleştir
# macOS / Linux:
source venv/bin/activate
# Windows:
# venv\Scripts\activate
```

### 2. Bağımlılıkların Yüklenmesi

```bash
pip install -r requirements.txt
```

### 3. Telegram Botunun Oluşturulması

1. Telegram'da [@BotFather](https://t.me/BotFather) ile konuşun
2. `/newbot` komutunu gönderin
3. Bot için bir isim belirleyin (örn: "İlan Takip Botu")
4. Bot için bir kullanıcı adı belirleyin (örn: `ilan_takip_bot`)
5. BotFather size bir **token** verecektir (örn: `123456789:ABCdefGHI...`)
6. Bu token'ı saklayın

### 4. Chat ID'nin Bulunması

**Yöntem 1 — @userinfobot ile:**
1. Telegram'da [@userinfobot](https://t.me/userinfobot) ile konuşun
2. `/start` gönderin
3. Size gösterdiği `Id` değeri sizin **Chat ID**'nizdir

**Yöntem 2 — Bot API ile:**
1. Botunuza Telegram'dan herhangi bir mesaj gönderin
2. Tarayıcıda şu URL'yi açın:
   ```
   https://api.telegram.org/bot<TOKEN>/getUpdates
   ```
3. JSON yanıtında `"chat":{"id":123456789}` değerini bulun

### 5. .env Dosyasının Hazırlanması

```bash
# Örnek dosyayı kopyala
cp .env.example .env

# .env dosyasını düzenle
nano .env   # veya herhangi bir metin editörü
```

`.env` dosyasına Telegram bilgilerinizi ve filtre ayarlarınızı yazın:

```env
TELEGRAM_BOT_TOKEN=123456789:ABCdefGHIjklMNOpqrsTUVwxyz
TELEGRAM_CHAT_ID=987654321

# Filtreler
FILTER_CATEGORY=all
FILTER_TYPE=personel
FILTER_CITY=İstanbul
FILTER_DISTRICTS=Kadıköy,Maltepe,Kartal
```

### 6. Uygulamanın Çalıştırılması

```bash
python main.py
```

İlk çalıştırmada:
1. Veritabanı oluşturulur
2. Mevcut ilanlar sessizce kaydedilir (bildirim gönderilmez)
3. Telegram'a başlangıç mesajı gönderilir
4. Ardından düzenli kontrol döngüsü başlar

Durdurmak için `Ctrl+C` basın.

## 🐳 Docker ile Çalıştırma

### İmajı Oluştur

```bash
docker build -t ilan-takip .
```

### Çalıştır

```bash
docker run -d \
  --name ilan-takip \
  --restart unless-stopped \
  -e TELEGRAM_BOT_TOKEN="your-token" \
  -e TELEGRAM_CHAT_ID="your-chat-id" \
  -e FILTER_CATEGORY="all" \
  -e FILTER_TYPE="all" \
  -e FILTER_CITY="İstanbul" \
  -e CHECK_INTERVAL="60" \
  -v $(pwd)/data:/app/data \
  ilan-takip
```

### Logları İzle

```bash
docker logs -f ilan-takip
```

### Durdur / Kaldır

```bash
docker stop ilan-takip
docker rm ilan-takip
```

## 🖥️ Sunucuda Kesintisiz Çalıştırma

### Yöntem 1 — systemd servisi (Linux)

`/etc/systemd/system/ilan-takip.service` dosyası oluşturun:

```ini
[Unit]
Description=Tasimacilar.com İlan Takip Botu
After=network.target

[Service]
Type=simple
User=your-username
WorkingDirectory=/path/to/servis-takip
ExecStart=/path/to/servis-takip/venv/bin/python main.py
Restart=always
RestartSec=10
EnvironmentFile=/path/to/servis-takip/.env

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable ilan-takip
sudo systemctl start ilan-takip
sudo systemctl status ilan-takip

# Logları izle
sudo journalctl -u ilan-takip -f
```

### Yöntem 2 — Docker Compose

`docker-compose.yml` dosyası:

```yaml
version: "3.8"
services:
  ilan-takip:
    build: .
    restart: unless-stopped
    env_file: .env
    environment:
      - DATABASE_PATH=/app/data/adverts.db
    volumes:
      - ./data:/app/data
```

```bash
docker compose up -d
docker compose logs -f
```

### Yöntem 3 — screen / tmux

```bash
# screen ile
screen -S ilan-takip
python main.py
# Ctrl+A, D ile ayrıl

# tmux ile
tmux new -s ilan-takip
python main.py
# Ctrl+B, D ile ayrıl
```

## ⚙️ Filtre Ayarları

| Değişken | Açıklama | Değerler |
|----------|----------|----------|
| `FILTER_CATEGORY` | İlan kategorisi | `all`, `ivaa` (İŞ), `avia` (ARAÇ), `avsa` (ŞOFÖR), `sia` (ŞOFÖR-İŞ) |
| `FILTER_TYPE` | Yolcu/taşımacılık tipi | `all`, `personel`, `okul`, `turizm` |
| `FILTER_CITY` | Şehir | Herhangi bir şehir adı (örn: `İstanbul`) |
| `FILTER_DISTRICTS` | İlçeler | Virgülle ayrılmış (örn: `Kadıköy,Maltepe`) |
| `FILTER_TITLE_KEYWORDS` | Başlıkta aranacak kelimeler | Virgülle ayrılmış |
| `FILTER_DESC_KEYWORDS` | Açıklamada aranacak kelimeler | Virgülle ayrılmış |
| `FILTER_EXCLUDE_KEYWORDS` | Hariç tutulacak kelimeler | Virgülle ayrılmış |
| `CHECK_INTERVAL` | Kontrol aralığı (saniye) | Varsayılan: `60` |

## 🧪 Test Etme

### 1. API Bağlantı Testi

```bash
python -c "
from scraper import fetch_adverts
adverts = fetch_adverts(page=1)
print(f'{len(adverts)} ilan alındı')
for a in adverts[:3]:
    print(f'  - {a[\"ownerName\"]} ({a[\"type\"]}) — {a[\"createdAt\"][:10]}')
"
```

### 2. Filtre Testi

```bash
python -c "
from scraper import fetch_adverts, fetch_advert_detail, parse_advert
from filters import matches_filters

adverts = fetch_adverts(page=1)
for raw in adverts[:5]:
    detail = fetch_advert_detail(raw['id'], raw['type'])
    parsed = parse_advert(raw, detail)
    result = matches_filters(parsed)
    print(f'  {\"✅\" if result else \"❌\"} {parsed[\"title\"][:50]} | {parsed[\"city\"]}')
"
```

### 3. Telegram Bildirim Testi

```bash
python -c "
from notifier import send_telegram_notification

test_advert = {
    'title': 'Test İlanı — ARAÇ İLANI',
    'category': 'avia',
    'category_label': 'ARAÇ İLANI (İş Aranıyor)',
    'city': 'İstanbul (Avrupa)',
    'district': 'Beşiktaş',
    'advert_date': '2026-08-03T10:00:00Z',
    'description': 'Bu bir test bildirimidir.',
    'link': 'https://ilan.tasimacilar.com/',
    'id': 'test-123',
}

success = send_telegram_notification(test_advert)
print('Bildirim gönderildi!' if success else 'Bildirim gönderilemedi!')
"
```

### 4. Tam Sistem Testi

```bash
# Veritabanını sıfırla (isteğe bağlı)
rm -f adverts.db

# Uygulamayı başlat
python main.py
```

## 📋 Kategori Kodları Referansı

| Kod | Türkçe | Açıklama |
|-----|--------|----------|
| `ivaa` | İŞ İLANI | İş var, araç arıyorum |
| `avia` | ARAÇ İLANI | Araç var, iş arıyorum |
| `avsa` | ŞOFÖR İLANI | Araç var, şoför arıyorum |
| `sia` | ŞOFÖR İLANI | Şoför, iş arıyorum |
| `all` | HEPSİ | Tüm kategoriler |

## ⚠️ Önemli Notlar

- Bu uygulama `ilan.tasimacilar.com` sitesinin herkese açık API'sini kullanır
- Sunucuya aşırı yük bindirmemek için istekler arasında bekleme süresi uygulanır
- `robots.txt` kurallarına uyulur; admin, login gibi korunan alanlara erişilmez
- CAPTCHA veya giriş sistemi aşma yöntemi kullanılmaz
- Uygulamayı makul aralıklarla çalıştırın (minimum 30 saniye önerilir)

## 📄 Lisans

Bu proje kişisel kullanım amaçlıdır.
