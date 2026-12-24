# Gunakan base image Python yang ringan dan minimal untuk mengurangi attack surface
FROM python:3.11-slim

# Mencegah Python menulis file .pyc dan menjaga output log tetap real-time
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# direktori kerja aplikasi di dalam container
WORKDIR /app

# dependensi terlebih dahulu agar memanfaatkan layer caching Docker
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Buat non-root user & group agar container tidak berjalan sebagai root (Container Security)
RUN addgroup --system appgroup && \
    adduser --system --ingroup appgroup appuser

# source code aplikasi ke dalam container
COPY app.py .
COPY templates ./templates
COPY static ./static

# folder data untuk SQLite dan berikan kepemilikan ke non-root user
RUN mkdir -p /app/data && chown -R appuser:appgroup /app

# Beralih ke non-root user
USER appuser

# Ekspos port aplikasi
EXPOSE 5000

# Healthcheck sederhana untuk memantau status aplikasi
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/health')" || exit 1

# Jalankan aplikasi menggunakan Gunicorn (non-debug, siap produksi ringan)
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "app:app"]
