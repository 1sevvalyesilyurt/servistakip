FROM python:3.12-slim

WORKDIR /app

# Bağımlılıkları yükle
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Uygulama dosyalarını kopyala
COPY config.py .
COPY database.py .
COPY scraper.py .
COPY filters.py .
COPY notifier.py .
COPY main.py .

# Veritabanı ve log için volume noktası
VOLUME ["/app/data"]

# Ortam değişkenleri .env yerine Docker run -e ile verilebilir
ENV DATABASE_PATH=/app/data/adverts.db

CMD ["python", "-u", "main.py"]
