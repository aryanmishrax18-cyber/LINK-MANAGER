import io
import sqlite3
from datetime import datetime
from functools import wraps
from flask import (
    Flask, render_template, request, redirect, url_for,
    session, jsonify, send_file
)
from werkzeug.security import generate_password_hash, check_password_hash
import qrcode

app = Flask(__name__)
app.secret_key = "linkvault-dev-secret-key-change-in-prod"
DB_NAME = "linkvault.db"

RESERVED_USERNAMES = {
    "auth", "login", "register", "logout", "dashboard",
    "api", "r", "qr", "static", "admin", "settings"
}


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            display_name TEXT DEFAULT '',
            bio TEXT DEFAULT 'Building in public. Links, projects, and socials in one place.',
            avatar_url TEXT DEFAULT 'https://api.dicebear.com/9.x/avataaars/svg?seed=Creator',
            theme_mode TEXT DEFAULT 'dark',
            bg_color TEXT DEFAULT '#07070c',
            btn_style TEXT DEFAULT 'pill',
            font_family TEXT DEFAULT 'Plus Jakarta Sans',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            url TEXT NOT NULL,
            platform TEXT DEFAULT 'globe',
            position INTEGER DEFAULT 0,
            is_active INTEGER DEFAULT 1,
            clicks INTEGER DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS analytics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            link_id INTEGER,
            event_type TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


def detect_platform(url):
    u = url.lower()
    platforms = {
        "instagram.com": "instagram",
        "youtube.com": "youtube",
        "youtu.be": "youtube",
        "facebook.com": "facebook",
        "linkedin.com": "linkedin",
        "github.com": "github",
        "twitter.com": "x-twitter",
        "x.com": "x-twitter",
        "wa.me": "whatsapp",
        "whatsapp.com": "whatsapp",
        "t.me": "telegram",
        "telegram.me": "telegram"
    }
    for domain, icon in platforms.items():
        if domain in u:
            return icon
    return "globe"


def add_notification(conn, user_id, message):
    conn.execute(
        "INSERT INTO notifications (user_id, message) VALUES (?, ?)",
        (user_id, message)
    )


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("auth_page"))
        return f(*args, **kwargs)
    return decorated


# ---------------- PAGES ----------------

@app.route("/")
def index():
    return render_template("index.html", logged_in=("user_id" in session))


@app.route("/auth")
def auth_page():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return render_template("auth.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    links = conn.execute(
        "SELECT * FROM links WHERE user_id = ? ORDER BY position ASC, id ASC",
        (session["user_id"],)
    ).fetchall()
    notifs = conn.execute(
        "SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT 8",
        (session["user_id"],)
    ).fetchall()
    conn.close()
    return render_template(
        "dashboard.html",
        user=dict(user),
        links=[dict(l) for l in links],
        notifications=[dict(n) for n in notifs]
    )


# ---------------- AUTH APIs ----------------

@app.route("/api/check-username")
def check_username():
    username = request.args.get("username", "").strip().lower()
    if len(username) < 3 or not username.isalnum():
        return jsonify({"available": False, "reason": "Use 3+ letters or numbers."})
    if username in RESERVED_USERNAMES:
        return jsonify({"available": False, "reason": "Username is reserved."})
    conn = get_db()
    exists = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    return jsonify({"available": exists is None})


@app.route("/api/register", methods=["POST"])
def api_register():
    data = request.get_json() or {}
    username = data.get("username", "").strip().lower()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    display_name = data.get("display_name", "").strip() or username.capitalize()

    if len(username) < 3 or not username.isalnum() or username in RESERVED_USERNAMES:
        return jsonify({"error": "Invalid or reserved username."}), 400
    if "@" not in email or "." not in email:
        return jsonify({"error": "Please enter a valid email address."}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400

    conn = get_db()
    try:
        pw_hash = generate_password_hash(password)
        cur = conn.execute(
            "INSERT INTO users (username, email, password_hash, display_name) VALUES (?, ?, ?, ?)",
            (username, email, pw_hash, display_name)
        )
        user_id = cur.lastrowid
        conn.execute(
            "INSERT INTO links (user_id, title, url, platform, position) VALUES (?, ?, ?, ?, ?)",
            (user_id, "GitHub Profile", "https://github.com", "github", 0)
        )
        add_notification(conn, user_id, f"Account created. Your public page is live at /{username}.")
        conn.commit()
        session["user_id"] = user_id
        return jsonify({"success": True})
    except sqlite3.IntegrityError:
        return jsonify({"error": "Username or email is already taken."}), 400
    finally:
        conn.close()


@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json() or {}
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if user and check_password_hash(user["password_hash"], password):
        session["user_id"] = user["id"]
        add_notification(conn, user["id"], f"Signed in on {datetime.now().strftime('%b %d, %H:%M')}.")
        conn.commit()
        conn.close()
        return jsonify({"success": True})
    conn.close()
    return jsonify({"error": "Invalid email or password."}), 401


@app.route("/api/forgot-password", methods=["POST"])
def api_forgot_password():
    data = request.get_json() or {}
    email = data.get("email", "").strip().lower()
    new_password = data.get("new_password", "")
    if len(new_password) < 6:
        return jsonify({"error": "New password must be at least 6 characters."}), 400

    conn = get_db()
    user = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if not user:
        conn.close()
        return jsonify({"error": "No account found with that email."}), 404

    conn.execute(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        (generate_password_hash(new_password), user["id"])
    )
    add_notification(conn, user["id"], "Password was updated.")
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": "Password reset! Switch to Login to sign in."})


# ---------------- PROFILE & LINKS APIs ----------------

@app.route("/api/profile", methods=["POST"])
@login_required
def api_update_profile():
    data = request.get_json() or {}
    conn = get_db()
    conn.execute("""
        UPDATE users
        SET display_name = ?, bio = ?, avatar_url = ?,
            theme_mode = ?, bg_color = ?, btn_style = ?, font_family = ?
        WHERE id = ?
    """, (
        data.get("display_name", "").strip(),
        data.get("bio", "").strip(),
        data.get("avatar_url", "").strip(),
        data.get("theme_mode", "dark"),
        data.get("bg_color", "#07070c"),
        data.get("btn_style", "pill"),
        data.get("font_family", "Plus Jakarta Sans"),
        session["user_id"]
    ))
    add_notification(conn, session["user_id"], "Saved profile appearance settings.")
    conn.commit()
    conn.close()
    return jsonify({"success": True})


@app.route("/api/links", methods=["POST"])
@login_required
def api_add_link():
    data = request.get_json() or {}
    title = data.get("title", "").strip()
    url = data.get("url", "").strip()
    if not title or not url:
        return jsonify({"error": "Title and URL are required."}), 400
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    platform = detect_platform(url)
    conn = get_db()
    max_pos = conn.execute(
        "SELECT COALESCE(MAX(position), -1) FROM links WHERE user_id = ?",
        (session["user_id"],)
    ).fetchone()[0]
    cur = conn.execute(
        "INSERT INTO links (user_id, title, url, platform, position) VALUES (?, ?, ?, ?, ?)",
        (session["user_id"], title, url, platform, max_pos + 1)
    )
    add_notification(conn, session["user_id"], f"Added link '{title}'.")
    conn.commit()
    new_link = dict(conn.execute("SELECT * FROM links WHERE id = ?", (cur.lastrowid,)).fetchone())
    conn.close()
    return jsonify(new_link)


@app.route("/api/links/<int:link_id>", methods=["PUT", "DELETE"])
@login_required
def api_modify_link(link_id):
    conn = get_db()
    if request.method == "DELETE":
        conn.execute("DELETE FROM links WHERE id = ? AND user_id = ?", (link_id, session["user_id"]))
        add_notification(conn, session["user_id"], "Deleted a link.")
        conn.commit()
        conn.close()
        return jsonify({"success": True})

    data = request.get_json() or {}
    if "is_active" in data:
        conn.execute(
            "UPDATE links SET is_active = ? WHERE id = ? AND user_id = ?",
            (1 if data["is_active"] else 0, link_id, session["user_id"])
        )
    if "title" in data and "url" in data:
        url = data["url"].strip()
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        conn.execute(
            "UPDATE links SET title = ?, url = ?, platform = ? WHERE id = ? AND user_id = ?",
            (data["title"].strip(), url, detect_platform(url), link_id, session["user_id"])
        )
    conn.commit()
    conn.close()
    return jsonify({"success": True})


@app.route("/api/links/reorder", methods=["POST"])
@login_required
def api_reorder_links():
    order = (request.get_json() or {}).get("order", [])
    conn = get_db()
    for index, link_id in enumerate(order):
        conn.execute(
            "UPDATE links SET position = ? WHERE id = ? AND user_id = ?",
            (index, link_id, session["user_id"])
        )
    conn.commit()
    conn.close()
    return jsonify({"success": True})


# ---------------- ANALYTICS & QR CODE ----------------

@app.route("/api/analytics")
@login_required
def api_analytics():
    conn = get_db()
    uid = session["user_id"]
    total_views = conn.execute(
        "SELECT COUNT(*) FROM analytics WHERE user_id = ? AND event_type = 'view'", (uid,)
    ).fetchone()[0]
    total_clicks = conn.execute(
        "SELECT COUNT(*) FROM analytics WHERE user_id = ? AND event_type = 'click'", (uid,)
    ).fetchone()[0]
    ctr = round((total_clicks / total_views) * 100, 1) if total_views > 0 else 0.0

    daily = conn.execute("""
        SELECT DATE(created_at) as day,
               SUM(CASE WHEN event_type='view' THEN 1 ELSE 0 END) as views,
               SUM(CASE WHEN event_type='click' THEN 1 ELSE 0 END) as clicks
        FROM analytics
        WHERE user_id = ?
        GROUP BY DATE(created_at)
        ORDER BY day ASC LIMIT 7
    """, (uid,)).fetchall()
    conn.close()

    return jsonify({
        "total_views": total_views,
        "total_clicks": total_clicks,
        "ctr": ctr,
        "daily": [dict(r) for r in daily]
    })


@app.route("/qr/<username>")
def generate_qr(username):
    profile_url = request.host_url.rstrip("/") + "/" + username
    img = qrcode.make(profile_url)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png", download_name=f"{username}-qr.png")


# ---------------- CLICK TRACKER & PUBLIC PROFILE ----------------

@app.route("/r/<int:link_id>")
def redirect_link(link_id):
    conn = get_db()
    link = conn.execute("SELECT * FROM links WHERE id = ?", (link_id,)).fetchone()
    if not link:
        conn.close()
        return "Link not found", 404
    conn.execute("UPDATE links SET clicks = clicks + 1 WHERE id = ?", (link_id,))
    conn.execute(
        "INSERT INTO analytics (user_id, link_id, event_type) VALUES (?, ?, 'click')",
        (link["user_id"], link_id)
    )
    conn.commit()
    target = link["url"]
    conn.close()
    return redirect(target)


@app.route("/<username>")
def public_profile(username):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE username = ?", (username.lower(),)).fetchone()
    if not user:
        conn.close()
        return render_template("index.html", logged_in=("user_id" in session)), 404

    conn.execute(
        "INSERT INTO analytics (user_id, event_type) VALUES (?, 'view')",
        (user["id"],)
    )
    conn.commit()
    links = conn.execute(
        "SELECT * FROM links WHERE user_id = ? AND is_active = 1 ORDER BY position ASC",
        (user["id"],)
    ).fetchall()
    conn.close()
    return render_template("profile.html", user=dict(user), links=[dict(l) for l in links])


if __name__ == "__main__":
    init_db()
    app.run(debug=True)