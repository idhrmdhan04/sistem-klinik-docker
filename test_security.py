"""Pengujian keamanan otomatis untuk Sistem Klinik Sehat (Test 1 - Test 5)."""
import os
import re
import tempfile

# Gunakan database sementara untuk pengujian agar tidak mencemari data utama
tmp_db = os.path.join(tempfile.gettempdir(), "test_klinik_security.db")
if os.path.exists(tmp_db):
    os.remove(tmp_db)

os.environ["DATABASE_PATH"] = tmp_db
os.environ["SECRET_KEY"] = "test-secret-key-only-for-automated-testing"
os.environ["ADMIN_USERNAME"] = "admin"
os.environ["ADMIN_PASSWORD"] = "KlinikAdmin#2026"
os.environ["USER_USERNAME"] = "staf"
os.environ["USER_PASSWORD"] = "KlinikUser#2026"

import app as klinik_app  # noqa: E402


def run_tests():
    client = klinik_app.app.test_client()

    # Test 0: Unauthenticated user diarahkan ke /login
    res = client.get("/", follow_redirects=False)
    assert res.status_code == 302 and "/login" in res.headers["Location"], (
        f"Expected redirect to /login, got {res.status_code}"
    )
    print("[PASS] Test 0 - Akses tanpa login diarahkan ke /login")

    # Test 1: Login berhasil (username benar + password benar)
    res = client.post(
        "/login",
        data={"username": "admin", "password": os.environ["ADMIN_PASSWORD"]},
        follow_redirects=True,
    )
    assert res.status_code == 200 and b"Dashboard Sistem Klinik" in res.data, (
        "Login admin seharusnya berhasil"
    )
    print("[PASS] Test 1 - Login berhasil (admin)")

    # Pastikan ADMIN bisa akses /admin
    res = client.get("/admin")
    assert res.status_code == 200 and b"Admin Panel" in res.data
    print("[PASS] Test 1b - ADMIN dapat mengakses /admin")

    # Logout admin
    client.get("/logout", follow_redirects=True)

    # Test 2: Login gagal (username benar + password salah)
    res = client.post(
        "/login",
        data={"username": "admin", "password": "PasswordSalah123"},
        follow_redirects=True,
    )
    assert res.status_code == 200 and b"Login ditolak" in res.data, (
        "Login dengan password salah seharusnya ditolak"
    )
    print("[PASS] Test 2 - Password salah -> login ditolak")

    # Test 3: USER mengakses halaman /admin -> 403 ACCESS DENIED
    res = client.post(
        "/login",
        data={"username": "staf", "password": os.environ["USER_PASSWORD"]},
        follow_redirects=True,
    )
    assert res.status_code == 200 and b"USER" in res.data

    res_admin = client.get("/admin")
    assert res_admin.status_code == 403 and b"403" in res_admin.data and b"ACCESS DENIED" in res_admin.data, (
        f"USER seharusnya mendapat 403 ACCESS DENIED di /admin, dapat {res_admin.status_code}"
    )
    # Pastikan USER juga ditolak saat mencoba POST tambah pasien
    res_add = client.post(
        "/pasien/add",
        data={"no_rm": "RM-HACK", "nama": "Hacker", "umur": "20", "keluhan": "Test"},
    )
    assert res_add.status_code == 403, "USER seharusnya tidak boleh menambah pasien"
    print("[PASS] Test 3 - USER -> /admin & /pasien/add -> 403 ACCESS DENIED")

    # Test 4: Secret tidak di-hardcode di source code (app.py)
    with open("app.py", "r", encoding="utf-8") as f:
        source_code = f.read()
    assert "KlinikAdmin#2026" not in source_code
    assert "KlinikUser#2026" not in source_code
    assert not re.search(r'password\s*=\s*["\'][^"\']+["\']', source_code, re.IGNORECASE), (
        "Ditemukan potensi password hard-code di app.py"
    )
    print("[PASS] Test 4 - Tidak ada credential yang di-hardcode di app.py")

    # Test 5: Konfigurasi Container Security di Dockerfile & .dockerignore
    with open("Dockerfile", "r", encoding="utf-8") as f:
        dockerfile = f.read()
    with open(".dockerignore", "r", encoding="utf-8") as f:
        dockerignore = f.read()
    assert "slim" in dockerfile, "Dockerfile harus menggunakan base image minimal (slim)"
    assert "USER appuser" in dockerfile, "Dockerfile harus menjalankan container sebagai non-root user"
    assert ".env" in dockerignore, ".dockerignore harus mengabaikan file .env"
    print("[PASS] Test 5 - Konfigurasi Dockerfile aman (slim image, non-root appuser, .dockerignore)")

    if os.path.exists(tmp_db):
        os.remove(tmp_db)
    print("\nSEMUA 5 PENGUJIAN KEAMANAN BERHASIL (PASS)!")


if __name__ == "__main__":
    run_tests()
