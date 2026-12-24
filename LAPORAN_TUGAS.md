# LAPORAN TUGAS PERSONAL
## SECURE CONTAINERIZED APPLICATION: SISTEM KLINIK SEHAT
*(Build → Containerize → Test → Secure → Document)*

> **Catatan Penggunaan:** Salin isi draf ini ke Microsoft Word / Google Docs / Markdown-to-PDF, lengkapi Nama, NIM, dan sisipkan **14 screenshot wajib** sesuai tanda `[SISIPKAN SCREENSHOT #...]` agar panjang akhir tetap dalam rentang **10–15 halaman**.

---

## BAB 1 — PENDAHULUAN

### 1.1 Latar Belakang
Aplikasi web modern semakin banyak dijalankan menggunakan teknologi container seperti Docker karena portabilitas, konsistensi lingkungan (*environment*), dan kemudahan distribusi. Namun, menjalankan aplikasi di dalam container saja tidak otomatis membuatnya aman. Pada sistem informasi layanan kesehatan seperti **Sistem Klinik**, data yang dikelola bersifat sensitif (rekam medis pasien, keluhan, jadwal dokter). Tanpa kontrol keamanan yang memadai—seperti autentikasi, pembatasan hak akses berbasis peran (RBAC), pengelolaan rahasia (*secret management*), dan konfigurasi container yang aman—aplikasi rentan terhadap pencurian data, penyalahgunaan hak akses, maupun *privilege escalation*.

### 1.2 Tujuan
1. Membangun aplikasi web sederhana (**Sistem Klinik Sehat**) menggunakan Python/Flask dan SQLite.
2. Mengemas dan menjalankan aplikasi di dalam Docker Container melalui alur *Source Code → Dockerfile → Docker Image → Docker Container → Web Application*.
3. Melakukan *security assessment* untuk mengidentifikasi minimal 5 potensi risiko keamanan.
4. Menerapkan *security hardening* (Authentication, Authorization/RBAC, Least Privilege, Secret Management, dan Container Security).
5. Melakukan pengujian keamanan dan mendokumentasikan bukti hasilnya.

### 1.3 Deskripsi Aplikasi
**Sistem Klinik Sehat** adalah aplikasi web manajemen klinik sederhana yang menyediakan dashboard ringkasan, pengelolaan data **Pasien**, data **Dokter**, **Jadwal Pemeriksaan**, serta **Admin Panel** untuk pemantauan pengguna dan *audit log* keamanan.

---

## BAB 2 — PERANCANGAN APLIKASI

### 2.1 Arsitektur Aplikasi
Aplikasi berjalan secara terisolasi di dalam Docker Container menggunakan web server **Gunicorn** yang melayani aplikasi **Flask**, dengan penyimpanan data lokal pada **SQLite** (`/app/data/klinik.db`).

```text
Browser (User / Admin)
        │  HTTP (Port 5000)
        ▼
Docker Container (non-root: appuser, base: python:3.11-slim)
  ├── Gunicorn WSGI Server
  ├── Flask Web Application (app.py)
  │     ├── Authentication (Session + Password Hash)
  │     ├── Authorization / RBAC (@login_required, @admin_required)
  │     └── Audit Logger
  └── SQLite Database (data/klinik.db)
```

### 2.2 Fitur Utama
1. **Dashboard (`/`)**: Menampilkan statistik jumlah pasien, dokter, jadwal, dan 5 jadwal terbaru.
2. **Manajemen Pasien (`/pasien`)**: Melihat daftar pasien; role `ADMIN` dapat menambah dan menghapus data pasien.
3. **Manajemen Dokter (`/dokter`)**: Melihat daftar dokter & poli; role `ADMIN` dapat menambah dan menghapus dokter.
4. **Manajemen Jadwal (`/jadwal`)**: Melihat jadwal pemeriksaan; role `ADMIN` dapat membuat jadwal baru, mengubah status menjadi `Selesai`, dan menghapus jadwal.
5. **Admin Panel (`/admin`)**: Hanya dapat diakses oleh `ADMIN` untuk melihat daftar role pengguna dan *Security Audit Log*.

### 2.3 Perancangan Database (SQLite)
Database terdiri dari 5 tabel utama:
- `users (id, username, password_hash, full_name, role)`
- `pasien (id, no_rm, nama, umur, keluhan, tanggal_daftar)`
- `dokter (id, kode_dokter, nama, spesialisasi, poli)`
- `jadwal (id, pasien_id, dokter_id, tanggal, jam, status)`
- `audit_logs (id, timestamp, username, role, action, target, status)`

### 2.4 Flow Aplikasi
`User mengakses URL → Cek Session (Authentication) → Jika belum login diarahkan ke /login → Setelah login valid, cek Role (Authorization/RBAC) → Akses Dashboard & Fitur sesuai Least Privilege → Setiap aksi penting dicatat ke Audit Log`.

`[SISIPKAN SCREENSHOT #1: Source code aplikasi (app.py)]`

---

## BAB 3 — CONTAINERIZATION

### 3.1 Struktur Direktori
```text
project/
├── app.py
├── requirements.txt
├── Dockerfile
├── .dockerignore
├── .env.example
├── templates/
└── static/
```

### 3.2 Penjelasan Dockerfile
Instruksi utama pada `Dockerfile`:
- `FROM python:3.11-slim`: Menggunakan base image Python resmi yang minimal untuk memperkecil *attack surface*.
- `WORKDIR /app`: Menentukan direktori kerja di dalam container.
- `COPY` & `RUN`: Menyalin `requirements.txt` dan menginstal dependensi tanpa cache, lalu membuat non-root user `appuser`.
- `USER appuser`: Menjalankan proses aplikasi bukan sebagai `root`.
- `EXPOSE 5000`: Mendokumentasikan port yang digunakan aplikasi.
- `CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "app:app"]`: Menjalankan aplikasi secara stabil tanpa mode debug.

`[SISIPKAN SCREENSHOT #2: Dockerfile]`

### 3.3 Proses Build dan Menjalankan Container
1. Build Docker Image:
   ```bash
   docker build -t sistem-klinik .
   ```
   `[SISIPKAN SCREENSHOT #3: Proses docker build]`

2. Verifikasi Docker Image:
   ```bash
   docker images
   ```
   `[SISIPKAN SCREENSHOT #4: Hasil docker images]`

3. Menjalankan Docker Container (dengan menyuntikkan secret via `--env-file`):
   ```bash
   docker run -d --name klinik-app -p 5000:5000 --env-file .env sistem-klinik
   docker ps
   ```
   `[SISIPKAN SCREENSHOT #5: Hasil docker ps]`

4. Pengujian Akses melalui Browser (`http://localhost:5000`):
   `[SISIPKAN SCREENSHOT #6: Aplikasi berjalan melalui browser]`

---

## BAB 4 — SECURITY ASSESSMENT

### 4.1 Identifikasi Potensi Risiko Keamanan (Sebelum Hardening)
1. **Tidak ada authentication**: Siapa pun yang mengakses port 5000 dapat langsung membuka data pasien tanpa login.
2. **Semua user memiliki akses yang sama**: Tidak ada pembedaan antara staf/pengunjung biasa dan administrator (*excessive privilege*).
3. **Password ditulis di source code**: Jika kredensial ditulis langsung di `app.py` dan diunggah ke GitHub, terjadi kebocoran rahasia (*credential leakage*).
4. **Container berjalan sebagai root**: Secara default container Docker berjalan sebagai `root`, sehingga celah pada aplikasi berisiko menyebabkan *privilege escalation*.
5. **Endpoint sensitif & database tidak terlindungi otorisasi**: Operasi tambah/hapus data dan halaman `/admin` dapat dipanggil secara langsung tanpa verifikasi role.

### 4.2 Security Audit Matrix

| No. | Asset | Threat | Vulnerability | Risk | Security Control | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | User Account | Credential theft / akses tanpa identitas | Tidak ada autentikasi & password plaintext | High | Login session + password hashing (`werkzeug.security`) + `HttpOnly` cookie | Fixed |
| 2 | Database Pasien | Unauthorized access & manipulasi data | Tidak ada otorisasi pada fitur CRUD | High | RBAC (`ADMIN` vs `USER`) & Least Privilege (`@admin_required`) | Fixed |
| 3 | Source Code | Secret leakage | Password dan `SECRET_KEY` di-hardcode di kode | High | Environment Variables (`.env` di luar source code & masuk `.gitignore`) | Fixed |
| 4 | Docker Container | Privilege escalation & kebocoran file | Container berjalan sebagai `root` & image terlalu besar | Medium | Base image `python:3.11-slim`, non-root `USER appuser`, `.dockerignore` | Fixed |
| 5 | Endpoint Admin (`/admin` & CRUD) | Unauthorized operation | Access control lemah / hanya sembunyikan tombol di UI | High | Validasi role di sisi server (`@admin_required` → HTTP 403) + Audit Logging | Fixed |

`[SISIPKAN SCREENSHOT #13: Security assessment matrix]`

---

## BAB 5 — SECURITY HARDENING

### 5.1 Authentication
Aplikasi mewajibkan login melalui `/login` dengan memverifikasi username dan password hash menggunakan `check_password_hash`. Seluruh rute aplikasi dilindungi decorator `@login_required`, sedangkan cookie sesi dikonfigurasi dengan `SESSION_COOKIE_HTTPONLY = True` dan `SESSION_COOKIE_SAMESITE = "Lax"`.

### 5.2 Authorization / RBAC
Diterapkan 2 role utama:
- **ADMIN**: Memiliki hak Create, Read, Update, Delete (CRUD) pada data pasien, dokter, jadwal, serta akses ke `/admin`.
- **USER**: Hanya memiliki hak **Read** (melihat data) dan ditolak dengan HTTP **403 ACCESS DENIED** jika mencoba mengakses `/admin` atau mengirim permintaan POST ke endpoint admin.

### 5.3 Least Privilege
Role `USER` hanya diberikan tampilan dan hak akses minimum untuk membaca informasi klinik (`USER → View Data`), sedangkan manajemen data dibatasi khusus untuk `ADMIN` (`ADMIN → Manage Data`).

### 5.4 Secret Management
Tidak ada password atau `SECRET_KEY` yang ditulis langsung di dalam `app.py`. Semua kredensial dibaca melalui `os.environ.get(...)` dan disuntikkan saat runtime menggunakan `--env-file .env`. File `.env` dimasukkan ke `.gitignore` dan `.dockerignore` agar tidak masuk ke repository maupun Docker Image.

### 5.5 Container Security
Peningkatan keamanan container yang diterapkan:
1. Menggunakan base image minimal `python:3.11-slim`.
2. Menjalankan container sebagai non-root user (`USER appuser`).
3. Menggunakan `.dockerignore` untuk mengecualikan `.env`, database lokal, `.git`, dan file dokumentasi.
4. Tidak menyimpan secret di dalam `Dockerfile` atau Docker Image.
5. Menjalankan aplikasi dengan Gunicorn (tanpa mode `debug=True`) disertai `HEALTHCHECK`.

`[SISIPKAN SCREENSHOT #12: Konfigurasi security container (Dockerfile / whoami non-root)]`

---

## BAB 6 — PENGUJIAN & ANALISIS

### 6.1 Skenario dan Hasil Pengujian Keamanan

| Test | Skenario Pengujian | Hasil yang Diharapkan | Status |
| --- | --- | --- | --- |
| **Test 1 — Login** | Login dengan username & password valid (`admin`) | Login berhasil, masuk ke Dashboard | PASS |
| **Test 2 — Password Salah** | Login dengan username benar & password salah | Login ditolak dengan pesan error & tercatat di audit log | PASS |
| **Test 3 — User Akses `/admin`** | Login sebagai `staf` (`USER`), lalu buka `/admin` | Muncul halaman `403 — ACCESS DENIED` & tercatat di audit log | PASS |
| **Test 4 — Secret Management** | Inspeksi `app.py` dan jalankan `test_security.py` | Tidak ditemukan password/secret yang di-hardcode | PASS |
| **Test 5 — Container Security** | Jalankan `docker exec klinik-app whoami` & cek `Dockerfile` | Output `appuser` (non-root) dengan base image `slim` | PASS |

`[SISIPKAN SCREENSHOT #7: Halaman login]`
`[SISIPKAN SCREENSHOT #8: Login berhasil]`
`[SISIPKAN SCREENSHOT #9: Login gagal]`
`[SISIPKAN SCREENSHOT #10: Authorization / RBAC (tampilan ADMIN vs USER)]`
`[SISIPKAN SCREENSHOT #11: Akses yang ditolak (403 ACCESS DENIED)]`
`[SISIPKAN SCREENSHOT #14: Hasil security testing (python test_security.py)]`

### 6.2 Zero Trust Mini Analysis
Prinsip **Zero Trust** (*Never Trust, Always Verify*) diterapkan pada Sistem Klinik Sehat melalui alur berikut:
`User → Authentication → Authorization → Least Privilege → Application → Database`

1. **Authentication**: Tidak ada permintaan yang dipercaya secara implisit; setiap pengguna wajib terautentikasi melalui sesi login yang sah.
2. **Authorization**: Setiap permintaan ke endpoint sensitif diverifikasi ulang rolenya di sisi server (`@admin_required`), bukan hanya mengandalkan penyembunyian menu di tampilan antarmuka.
3. **Least Privilege**: Role `USER` hanya memperoleh izin baca (*read-only*) dan tidak dapat memodifikasi data medis.
4. **Verification**: Setiap request diverifikasi status sesi dan hak aksesnya secara eksplisit sebelum menyentuh database.
5. **Monitoring/Logging**: Aktivitas login berhasil, login gagal, akses ditolak (403), dan perubahan data dicatat ke tabel `audit_logs` dan log stdout container untuk deteksi anomali.

### 6.3 Jawaban 10 Pertanyaan Analisis
1. **Perbedaan authentication dan authorization pada aplikasi:** *Authentication* memverifikasi **siapa** pengguna (proses login username & password di `/login`), sedangkan *authorization* memverifikasi **apa yang boleh dilakukan** pengguna tersebut (pengecekan role `ADMIN` vs `USER` melalui `@admin_required`).
2. **Mengapa aplikasi membutuhkan RBAC:** Karena data klinik bersifat sensitif; RBAC memisahkan tugas antara administrator yang mengelola data dan pengguna biasa yang hanya melihat informasi secara terstruktur dan mudah dikelola.
3. **Risiko jika seluruh user diberikan hak akses administrator:** Terjadi *excessive privilege*—pengguna biasa dapat mengubah atau menghapus rekam medis pasien secara tidak sengaja maupun disengaja, dan dampak kebocoran satu akun menjadi fatal.
4. **Risiko jika password database/akun ditulis langsung di source code:** Menimbulkan *credential leakage*; siapa pun yang memiliki akses ke source code atau repository GitHub langsung mengetahui kredensial sistem.
5. **Risiko menjalankan container menggunakan user root:** Jika penyerang berhasil mengeksploitasi celah pada aplikasi web, mereka langsung memiliki hak `root` di dalam container sehingga mempermudah *privilege escalation* dan potensi *container escape*.
6. **Asset paling penting pada aplikasi:** Data rekam medis pasien (`pasien`), akun & kredensial pengguna (`users` & `.env`), database SQLite (`klinik.db`), serta source code dan container aplikasi.
7. **Minimal tiga threat:** (1) *Credential theft* / brute force login, (2) *Unauthorized access* & manipulasi data pasien, (3) *Secret leakage* dari source code atau image, (4) *Privilege escalation* melalui container root.
8. **Minimal tiga vulnerability yang ditemukan:** (1) Tidak adanya mekanisme autentikasi pada versi awal, (2) Tidak adanya pembatasan role (RBAC), (3) Risiko hard-code password di kode, (4) Container default berjalan sebagai `root`.
9. **Bagaimana security control mengurangi risiko tersebut:** Login & password hashing mencegah akses anonim; RBAC & Least Privilege memblokir operasi ilegal di sisi server (HTTP 403); Environment Variables mencegah kebocoran rahasia di repo/image; non-root user & slim image memperkecil dampak jika container dikompromikan.
10. **Penerapan prinsip Zero Trust pada aplikasi:** Dengan mewajibkan verifikasi identitas di setiap sesi, memvalidasi otorisasi per endpoint, membatasi hak akses ke tingkat minimum (*least privilege*), mengisolasi runtime di container non-root, serta mencatat seluruh aktivitas penting ke *audit log*.

---

## BAB 7 — KESIMPULAN

### 7.1 Hasil
Aplikasi **Sistem Klinik Sehat** berhasil dibangun menggunakan Python/Flask dan SQLite, dikemas dalam Docker Container yang aman, diaudit risikonya, diperkuat dengan kontrol keamanan (Authentication, RBAC, Least Privilege, Secret Management, dan Container Security), serta terbukti lolos seluruh skenario pengujian keamanan.

### 7.2 Keterbatasan
Aplikasi ini masih dijalankan secara lokal menggunakan SQLite tanpa HTTPS/TLS reverse proxy, belum memiliki fitur *rate limiting* untuk mencegah *brute force*, dan belum dilengkapi *Multi-Factor Authentication (MFA)*.

### 7.3 Pengembangan Selanjutnya
Ke depannya, aplikasi dapat dikembangkan dengan menambahkan HTTPS/TLS (misalnya melalui Nginx reverse proxy), *CSRF protection* (Flask-WTF), *rate limiting* login, database terpisah (PostgreSQL), serta *vulnerability scanning* otomatis menggunakan Trivy atau Docker Scout.

---

## CHECKLIST 14 SCREENSHOT WAJIB (Untuk Dilampirkan di Laporan)
- [ ] 1. Source code aplikasi (`app.py` di VS Code)
- [ ] 2. `Dockerfile` (di VS Code)
- [ ] 3. Proses `docker build -t sistem-klinik .`
- [ ] 4. Hasil `docker images`
- [ ] 5. Hasil `docker ps`
- [ ] 6. Aplikasi berjalan melalui browser (`http://localhost:5000`)
- [ ] 7. Halaman login (`/login`)
- [ ] 8. Login berhasil (masuk Dashboard sebagai `admin`)
- [ ] 9. Login gagal (notifikasi merah *Login ditolak!*)
- [ ] 10. Authorization/RBAC (tampilan `ADMIN` ada form tambah & tombol hapus vs `USER` hanya lihat data)
- [ ] 11. Akses yang ditolak (login sebagai `staf` lalu buka `http://localhost:5000/admin` → `403 — ACCESS DENIED`)
- [ ] 12. Konfigurasi security container (`Dockerfile` bagian `USER appuser` & hasil `docker exec klinik-app whoami`)
- [ ] 13. Security assessment matrix (tabel di BAB 4)
- [ ] 14. Hasil security testing (terminal menjalankan `python test_security.py` → semua PASS)
