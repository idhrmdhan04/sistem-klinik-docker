import logging
import os
import secrets
import sqlite3
from datetime import datetime
from functools import wraps

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(path=".env"):
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as env_file:
                for line in env_file:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        key, val = line.split("=", 1)
                        os.environ.setdefault(key.strip(), val.strip())
from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

# Muat environment variables dari file .env jika dijalankan secara lokal
load_dotenv()

app = Flask(__name__)

# Secret key diambil dari environment variable (tidak di-hardcode)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["TEMPLATES_AUTO_RELOAD"] = True
app.config["DATABASE"] = os.environ.get("DATABASE_PATH", "data/klinik.db")

# Konfigurasi logging untuk monitoring aktivitas keamanan (Zero Trust)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("klinik_security")


def get_db():
    if "db" not in g:
        db_path = app.config["DATABASE"]
        db_dir = os.path.dirname(db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        g.db = sqlite3.connect(db_path)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def log_audit(username, role, action, target, status):
    """Mencatat aktivitas ke tabel audit_logs dan stdout container."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logger.info(
        "AUDIT | user=%s role=%s action=%s target=%s status=%s",
        username or "anonymous",
        role or "-",
        action,
        target,
        status,
    )
    try:
        db = get_db()
        db.execute(
            """
            INSERT INTO audit_logs (timestamp, username, role, action, target, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (timestamp, username or "anonymous", role or "-", action, target, status),
        )
        db.commit()
    except Exception as exc:
        logger.warning("Gagal menulis audit log ke DB: %s", exc)


def init_db():
    """Inisialisasi tabel database dan data awal dari environment variables."""
    db_path = app.config["DATABASE"]
    db_dir = os.path.dirname(db_path)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('ADMIN', 'USER'))
        );

        CREATE TABLE IF NOT EXISTS pasien (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            no_rm TEXT UNIQUE NOT NULL,
            nama TEXT NOT NULL,
            umur INTEGER NOT NULL,
            keluhan TEXT NOT NULL,
            tanggal_daftar TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS dokter (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kode_dokter TEXT UNIQUE NOT NULL,
            nama TEXT NOT NULL,
            spesialisasi TEXT NOT NULL,
            poli TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS jadwal (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pasien_id INTEGER NOT NULL,
            dokter_id INTEGER NOT NULL,
            tanggal TEXT NOT NULL,
            jam TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Terjadwal',
            FOREIGN KEY (pasien_id) REFERENCES pasien (id) ON DELETE CASCADE,
            FOREIGN KEY (dokter_id) REFERENCES dokter (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            username TEXT NOT NULL,
            role TEXT NOT NULL,
            action TEXT NOT NULL,
            target TEXT NOT NULL,
            status TEXT NOT NULL
        );
        """
    )

    # Seed akun ADMIN & USER dari Environment Variables (TANPA hard-code password)
    admin_user = os.environ.get("ADMIN_USERNAME")
    admin_pass = os.environ.get("ADMIN_PASSWORD")
    regular_user = os.environ.get("USER_USERNAME")
    regular_pass = os.environ.get("USER_PASSWORD")

    if admin_user and admin_pass:
        existing = cur.execute(
            "SELECT id FROM users WHERE username = ?", (admin_user,)
        ).fetchone()
        if not existing:
            cur.execute(
                "INSERT INTO users (username, password_hash, full_name, role) VALUES (?, ?, ?, ?)",
                (admin_user, generate_password_hash(admin_pass), "Administrator Klinik", "ADMIN"),
            )
    else:
        logger.warning(
            "ADMIN_USERNAME / ADMIN_PASSWORD belum diset di environment variable."
        )

    if regular_user and regular_pass:
        existing = cur.execute(
            "SELECT id FROM users WHERE username = ?", (regular_user,)
        ).fetchone()
        if not existing:
            cur.execute(
                "INSERT INTO users (username, password_hash, full_name, role) VALUES (?, ?, ?, ?)",
                (regular_user, generate_password_hash(regular_pass), "Staf Pengunjung", "USER"),
            )
    else:
        logger.warning(
            "USER_USERNAME / USER_PASSWORD belum diset di environment variable."
        )

    # Seed data contoh dokter, pasien, dan jadwal jika tabel masih kosong
    if cur.execute("SELECT COUNT(*) FROM dokter").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO dokter (kode_dokter, nama, spesialisasi, poli) VALUES (?, ?, ?, ?)",
            [
                ("DR-001", "dr. Andi Pratama", "Dokter Umum", "Poli Umum"),
                ("DR-002", "dr. Siti Rahmawati, Sp.A", "Spesialis Anak", "Poli Anak"),
                ("DR-003", "drg. Budi Santoso", "Dokter Gigi", "Poli Gigi"),
            ],
        )

    if cur.execute("SELECT COUNT(*) FROM pasien").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO pasien (no_rm, nama, umur, keluhan, tanggal_daftar) VALUES (?, ?, ?, ?, ?)",
            [
                ("RM-2026-001", "Ahmad Fauzi", 28, "Demam dan sakit kepala", "2026-12-15"),
                ("RM-2026-002", "Dewi Lestari", 34, "Kontrol rutin kesehatan", "2026-12-16"),
                ("RM-2026-003", "Rizky Ramadhan", 10, "Batuk dan pilek", "2026-12-17"),
            ],
        )

    if cur.execute("SELECT COUNT(*) FROM jadwal").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO jadwal (pasien_id, dokter_id, tanggal, jam, status) VALUES (?, ?, ?, ?, ?)",
            [
                (1, 1, "2026-12-20", "09:00", "Terjadwal"),
                (2, 3, "2026-12-20", "10:30", "Terjadwal"),
                (3, 2, "2026-12-21", "13:00", "Selesai"),
            ],
        )

    conn.commit()
    conn.close()


# --- Decorators Authentication & Authorization (RBAC) ---

def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            flash("Silakan login terlebih dahulu untuk mengakses sistem.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped_view


def admin_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            flash("Silakan login terlebih dahulu.", "warning")
            return redirect(url_for("login"))
        if session.get("role") != "ADMIN":
            log_audit(
                session.get("username"),
                session.get("role"),
                "UNAUTHORIZED_ACCESS",
                request.path,
                "DENIED",
            )
            abort(403)
        return view(*args, **kwargs)

    return wrapped_view


@app.errorhandler(403)
def forbidden_error(error):
    return render_template("403.html"), 403


# --- Routes: Authentication ---

@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()

        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["full_name"] = user["full_name"]
            session["role"] = user["role"]
            log_audit(user["username"], user["role"], "LOGIN", "/login", "SUCCESS")
            flash(f"Selamat datang, {user['full_name']} ({user['role']})!", "success")
            return redirect(url_for("dashboard"))

        log_audit(username, "-", "LOGIN", "/login", "FAILED")
        flash("Login ditolak! Username atau password salah.", "danger")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    log_audit(
        session.get("username"),
        session.get("role"),
        "LOGOUT",
        "/logout",
        "SUCCESS",
    )
    session.clear()
    flash("Anda telah berhasil logout.", "info")
    return redirect(url_for("login"))


# --- Routes: Dashboard ---

@app.route("/")
@login_required
def dashboard():
    db = get_db()
    total_pasien = db.execute("SELECT COUNT(*) FROM pasien").fetchone()[0]
    total_dokter = db.execute("SELECT COUNT(*) FROM dokter").fetchone()[0]
    total_jadwal = db.execute("SELECT COUNT(*) FROM jadwal").fetchone()[0]
    jadwal_terbaru = db.execute(
        """
        SELECT j.id, p.nama AS nama_pasien, d.nama AS nama_dokter, d.poli,
               j.tanggal, j.jam, j.status
        FROM jadwal j
        JOIN pasien p ON j.pasien_id = p.id
        JOIN dokter d ON j.dokter_id = d.id
        ORDER BY j.tanggal DESC, j.jam DESC
        LIMIT 5
        """
    ).fetchall()

    return render_template(
        "dashboard.html",
        total_pasien=total_pasien,
        total_dokter=total_dokter,
        total_jadwal=total_jadwal,
        jadwal_terbaru=jadwal_terbaru,
    )


# --- Routes: Fitur 1 - Data Pasien ---

@app.route("/pasien")
@login_required
def pasien_list():
    db = get_db()
    pasien = db.execute("SELECT * FROM pasien ORDER BY id DESC").fetchall()
    return render_template("pasien.html", pasien_list=pasien)


@app.route("/pasien/add", methods=["POST"])
@admin_required
def pasien_add():
    no_rm = request.form.get("no_rm", "").strip()
    nama = request.form.get("nama", "").strip()
    umur = request.form.get("umur", "").strip()
    keluhan = request.form.get("keluhan", "").strip()
    tanggal_daftar = datetime.now().strftime("%Y-%m-%d")

    if not (no_rm and nama and umur and keluhan):
        flash("Semua field pasien wajib diisi.", "danger")
        return redirect(url_for("pasien_list"))

    db = get_db()
    try:
        db.execute(
            "INSERT INTO pasien (no_rm, nama, umur, keluhan, tanggal_daftar) VALUES (?, ?, ?, ?, ?)",
            (no_rm, nama, int(umur), keluhan, tanggal_daftar),
        )
        db.commit()
        log_audit(session["username"], session["role"], "CREATE_PASIEN", no_rm, "SUCCESS")
        flash(f"Data pasien {nama} berhasil ditambahkan.", "success")
    except sqlite3.IntegrityError:
        flash("Nomor Rekam Medis sudah terdaftar.", "danger")
    return redirect(url_for("pasien_list"))


@app.route("/pasien/update/<int:pasien_id>", methods=["POST"])
@admin_required
def pasien_update(pasien_id):
    nama = request.form.get("nama", "").strip()
    umur = request.form.get("umur", "").strip()
    keluhan = request.form.get("keluhan", "").strip()

    db = get_db()
    db.execute(
        "UPDATE pasien SET nama = ?, umur = ?, keluhan = ? WHERE id = ?",
        (nama, int(umur), keluhan, pasien_id),
    )
    db.commit()
    log_audit(session["username"], session["role"], "UPDATE_PASIEN", f"id={pasien_id}", "SUCCESS")
    flash("Data pasien berhasil diperbarui.", "success")
    return redirect(url_for("pasien_list"))


@app.route("/pasien/delete/<int:pasien_id>", methods=["POST"])
@admin_required
def pasien_delete(pasien_id):
    db = get_db()
    db.execute("DELETE FROM pasien WHERE id = ?", (pasien_id,))
    db.commit()
    log_audit(session["username"], session["role"], "DELETE_PASIEN", f"id={pasien_id}", "SUCCESS")
    flash("Data pasien berhasil dihapus.", "info")
    return redirect(url_for("pasien_list"))


# --- Routes: Fitur 2 - Data Dokter ---

@app.route("/dokter")
@login_required
def dokter_list():
    db = get_db()
    dokter = db.execute("SELECT * FROM dokter ORDER BY id DESC").fetchall()
    return render_template("dokter.html", dokter_list=dokter)


@app.route("/dokter/add", methods=["POST"])
@admin_required
def dokter_add():
    kode_dokter = request.form.get("kode_dokter", "").strip()
    nama = request.form.get("nama", "").strip()
    spesialisasi = request.form.get("spesialisasi", "").strip()
    poli = request.form.get("poli", "").strip()

    if not (kode_dokter and nama and spesialisasi and poli):
        flash("Semua field dokter wajib diisi.", "danger")
        return redirect(url_for("dokter_list"))

    db = get_db()
    try:
        db.execute(
            "INSERT INTO dokter (kode_dokter, nama, spesialisasi, poli) VALUES (?, ?, ?, ?)",
            (kode_dokter, nama, spesialisasi, poli),
        )
        db.commit()
        log_audit(session["username"], session["role"], "CREATE_DOKTER", kode_dokter, "SUCCESS")
        flash(f"Data dokter {nama} berhasil ditambahkan.", "success")
    except sqlite3.IntegrityError:
        flash("Kode dokter sudah terdaftar.", "danger")
    return redirect(url_for("dokter_list"))


@app.route("/dokter/delete/<int:dokter_id>", methods=["POST"])
@admin_required
def dokter_delete(dokter_id):
    db = get_db()
    db.execute("DELETE FROM dokter WHERE id = ?", (dokter_id,))
    db.commit()
    log_audit(session["username"], session["role"], "DELETE_DOKTER", f"id={dokter_id}", "SUCCESS")
    flash("Data dokter berhasil dihapus.", "info")
    return redirect(url_for("dokter_list"))


# --- Routes: Fitur 3 - Jadwal Pemeriksaan ---

@app.route("/jadwal")
@login_required
def jadwal_list():
    db = get_db()
    jadwal = db.execute(
        """
        SELECT j.id, p.nama AS nama_pasien, p.no_rm, d.nama AS nama_dokter,
               d.poli, j.tanggal, j.jam, j.status
        FROM jadwal j
        JOIN pasien p ON j.pasien_id = p.id
        JOIN dokter d ON j.dokter_id = d.id
        ORDER BY j.tanggal DESC, j.jam DESC
        """
    ).fetchall()
    pasien = db.execute("SELECT id, no_rm, nama FROM pasien ORDER BY nama").fetchall()
    dokter = db.execute("SELECT id, nama, poli FROM dokter ORDER BY nama").fetchall()
    return render_template(
        "jadwal.html", jadwal_list=jadwal, pasien_list=pasien, dokter_list=dokter
    )


@app.route("/jadwal/add", methods=["POST"])
@admin_required
def jadwal_add():
    pasien_id = request.form.get("pasien_id")
    dokter_id = request.form.get("dokter_id")
    tanggal = request.form.get("tanggal", "").strip()
    jam = request.form.get("jam", "").strip()
    status = request.form.get("status", "Terjadwal").strip()

    if not (pasien_id and dokter_id and tanggal and jam):
        flash("Semua field jadwal wajib diisi.", "danger")
        return redirect(url_for("jadwal_list"))

    db = get_db()
    db.execute(
        "INSERT INTO jadwal (pasien_id, dokter_id, tanggal, jam, status) VALUES (?, ?, ?, ?, ?)",
        (int(pasien_id), int(dokter_id), tanggal, jam, status),
    )
    db.commit()
    log_audit(session["username"], session["role"], "CREATE_JADWAL", f"{tanggal} {jam}", "SUCCESS")
    flash("Jadwal pemeriksaan berhasil ditambahkan.", "success")
    return redirect(url_for("jadwal_list"))


@app.route("/jadwal/status/<int:jadwal_id>", methods=["POST"])
@admin_required
def jadwal_update_status(jadwal_id):
    status = request.form.get("status", "Selesai")
    db = get_db()
    db.execute("UPDATE jadwal SET status = ? WHERE id = ?", (status, jadwal_id))
    db.commit()
    log_audit(session["username"], session["role"], "UPDATE_JADWAL", f"id={jadwal_id}", "SUCCESS")
    flash("Status jadwal berhasil diperbarui.", "success")
    return redirect(url_for("jadwal_list"))


@app.route("/jadwal/delete/<int:jadwal_id>", methods=["POST"])
@admin_required
def jadwal_delete(jadwal_id):
    db = get_db()
    db.execute("DELETE FROM jadwal WHERE id = ?", (jadwal_id,))
    db.commit()
    log_audit(session["username"], session["role"], "DELETE_JADWAL", f"id={jadwal_id}", "SUCCESS")
    flash("Jadwal pemeriksaan berhasil dihapus.", "info")
    return redirect(url_for("jadwal_list"))


# --- Route: Panel Khusus Admin (/admin) ---

@app.route("/admin")
@admin_required
def admin_panel():
    db = get_db()
    users = db.execute("SELECT id, username, full_name, role FROM users").fetchall()
    logs = db.execute(
        "SELECT * FROM audit_logs ORDER BY id DESC LIMIT 30"
    ).fetchall()
    return render_template("admin.html", users=users, logs=logs)


@app.route("/health")
def health():
    return {"status": "ok", "service": "sistem-klinik"}, 200


# Inisialisasi database saat modul dimuat (berjalan baik di Flask maupun Gunicorn)
init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
