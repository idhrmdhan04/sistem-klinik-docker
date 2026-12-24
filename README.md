# Sistem Klinik Sehat — Secure Containerized Application

Aplikasi web sederhana berbasis **Python (Flask)** dan **SQLite** yang dikemas dalam **Docker Container** dengan penerapan dasar **Security Assessment** dan **Security Hardening** (Authentication, RBAC, Least Privilege, Secret Management, dan Container Security).

## Fitur Aplikasi
- **Dashboard**: Ringkasan jumlah pasien, dokter, jadwal pemeriksaan, serta jadwal terbaru.
- **Manajemen Pasien**: Melihat, menambah, dan menghapus data pasien.
- **Manajemen Dokter**: Melihat, menambah, dan menghapus data dokter.
- **Jadwal Pemeriksaan**: Melihat, membuat, memperbarui status (`Terjadwal` / `Selesai`), dan menghapus jadwal.
- **Admin Panel (`/admin`)**: Daftar role pengguna dan **Audit Log** aktivitas keamanan (login berhasil/gagal, percobaan akses tidak sah, dan perubahan data).

## Kontrol Keamanan yang Diterapkan
1. **Authentication**: Login berbasis username & password dengan password tersimpan dalam bentuk hash (`werkzeug.security`) serta cookie sesi `HttpOnly` & `SameSite=Lax`.
2. **Authorization / RBAC**:
   - `ADMIN`: Create, Read, Update, Delete (CRUD) semua data + akses `/admin`.
   - `USER`: Hanya Read-Only (melihat data); akses ke `/admin` atau operasi tulis menghasilkan `403 ACCESS DENIED`.
3. **Least Privilege**: Role `USER` tidak melihat tombol/form perubahan data dan diblokir di sisi server (`@admin_required`).
4. **Secret Management**: Tidak ada password atau `SECRET_KEY` yang di-hardcode di source code; semuanya disuntikkan melalui Environment Variable (`.env` saat runtime, diabaikan oleh `.gitignore` dan `.dockerignore`).
5. **Container Security**:
   - Base image minimal (`python:3.11-slim`).
   - Berjalan sebagai **non-root user** (`appuser`).
   - Menggunakan `.dockerignore` agar `.env` dan database lokal tidak masuk ke image.
   - Menggunakan `gunicorn` (non-debug) dan `HEALTHCHECK`.

## Struktur Proyek
```text
project/
├── app.py
├── requirements.txt
├── Dockerfile
├── .dockerignore
├── .env.example
├── .gitignore
├── test_security.py
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── dashboard.html
│   ├── pasien.html
│   ├── dokter.html
│   ├── jadwal.html
│   ├── admin.html
│   └── 403.html
├── static/
│   └── style.css
├── README.md
└── LAPORAN_TUGAS.md
```

## Cara Menjalankan dengan Docker

1. **Siapkan file environment (`.env`)** dari contoh:
   ```powershell
   Copy-Item .env.example .env
   ```
   *(Sesuaikan username/password dan `SECRET_KEY` di `.env`.)*

2. **Build Docker Image**:
   ```powershell
   docker build -t sistem-klinik .
   ```

3. **Cek Docker Image**:
   ```powershell
   docker images
   ```

4. **Jalankan Container dengan Environment Variable**:
   ```powershell
   docker run -d --name klinik-app -p 5000:5000 --env-file .env sistem-klinik
   ```

5. **Cek Container Berjalan**:
   ```powershell
   docker ps
   ```

6. **Verifikasi Non-Root User di Container (Test 5)**:
   ```powershell
   docker exec klinik-app whoami
   # Output yang diharapkan: appuser
   ```

7. **Akses di Browser**:
   Buka `http://localhost:5000`

## Cara Menjalankan Pengujian Keamanan Otomatis
```powershell
python test_security.py
```

## Akun Demo (diatur melalui `.env`)
- **ADMIN**: `admin` / `KlinikAdmin#2026` *(ubah sesuai `.env` Anda)*
- **USER**: `staf` / `KlinikUser#2026` *(ubah sesuai `.env` Anda)*
