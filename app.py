"""
AI Chatbot - Flask application entry point.

Run with:  python app.py          (dev)
           gunicorn wsgi:app       (production — see README)
"""

from functools import wraps
from datetime import datetime, timedelta
import glob
import hashlib
import os
import re
import secrets
import smtplib
from email.message import EmailMessage

from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from flask_wtf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config, validate_production_config
import db
import ai_service
from icons import icon as icon_svg

# Refuse to boot with missing/placeholder secrets when not in debug mode.
# (No-op while FLASK_DEBUG=True, so local development is unaffected.)
validate_production_config()

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)
app.config.from_object(Config)
db.init_app(app)
os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)

app.jinja_env.globals["icon"] = icon_svg

csrf = CSRFProtect(app)
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["200 per hour"],
    storage_uri=Config.RATELIMIT_STORAGE_URI,
)

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_PASSWORD_MIN_LENGTH = 8
_PASSWORD_REQUIREMENTS_MSG = (
    "Password must be at least 8 characters and include an uppercase letter, "
    "a lowercase letter, and a number."
)


def _is_strong_password(password):
    """True if the password meets our minimum strength bar: 8+ chars,
    at least one uppercase letter, one lowercase letter, and one digit."""
    if len(password) < _PASSWORD_MIN_LENGTH:
        return False
    if not any(c.isupper() for c in password):
        return False
    if not any(c.islower() for c in password):
        return False
    if not any(c.isdigit() for c in password):
        return False
    return True

# Magic-byte signatures so a file can't slip past the extension check by
# just being renamed (e.g. a script renamed to "logo.png").
_FILE_SIGNATURES = {
    "png": [b"\x89PNG\r\n\x1a\n"],
    "jpg": [b"\xff\xd8\xff"],
    "jpeg": [b"\xff\xd8\xff"],
    "webp": [b"RIFF"],  # full check also verifies the "WEBP" tag at offset 8
}


def _looks_like_declared_type(head_bytes, ext):
    """Best-effort check that file content matches its claimed extension."""
    if ext == "webp":
        return head_bytes.startswith(b"RIFF") and b"WEBP" in head_bytes[:16]
    sigs = _FILE_SIGNATURES.get(ext)
    return bool(sigs) and any(head_bytes.startswith(sig) for sig in sigs)


def _wants_json():
    return (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or request.accept_mimetypes.best == "application/json"
    )


def _send_reset_email(to_email, reset_url):
    """
    Email a password-reset link. If SMTP isn't configured (MAIL_SERVER
    unset), this just logs the link instead of raising - keeps the flow
    fully testable in local dev without setting up a mail account.
    """
    if not Config.MAIL_SERVER:
        print(f"\n[Sage] Password reset link for {to_email}:\n  {reset_url}\n")
        app.logger.info("Password reset link for %s: %s", to_email, reset_url)
        return

    msg = EmailMessage()
    msg["Subject"] = f"Reset your {Config.APP_NAME} password"
    msg["From"] = Config.MAIL_DEFAULT_SENDER or Config.MAIL_USERNAME
    msg["To"] = to_email
    msg.set_content(
        f"We got a request to reset your {Config.APP_NAME} password.\n\n"
        f"Reset it here (link expires in {Config.RESET_TOKEN_MAX_AGE_MINUTES} minutes):\n"
        f"{reset_url}\n\n"
        "If you didn't request this, you can safely ignore this email."
    )

    try:
        with smtplib.SMTP(Config.MAIL_SERVER, Config.MAIL_PORT, timeout=10) as server:
            if Config.MAIL_USE_TLS:
                server.starttls()
            if Config.MAIL_USERNAME:
                server.login(Config.MAIL_USERNAME, Config.MAIL_PASSWORD)
            server.send_message(msg)
    except Exception:
        # Never let a mail-server hiccup surface a stack trace to the user,
        # or reveal (via timing/errors) whether the email address exists.
        app.logger.exception("Failed to send password reset email to %s", to_email)


@app.after_request
def set_security_headers(response):
    """Baseline browser-side hardening for every response."""
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if not Config.DEBUG:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'; "
        "style-src 'self' https://cdn.jsdelivr.net https://fonts.googleapis.com 'unsafe-inline'; "
        "font-src 'self' https://fonts.gstatic.com; "
        "img-src 'self' data: blob:; "
        "connect-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "form-action 'self'; "
        "frame-ancestors 'none'"
    )
    return response

@app.errorhandler(404)
def handle_not_found(e):
    return render_template("error.html", code=404, message="Page not found."), 404


@app.errorhandler(500)
def handle_server_error(e):
    # Never leak stack traces / internals to the client in production.
    app.logger.exception("Unhandled server error")
    return render_template("error.html", code=500, message="Something went wrong on our end."), 500


@app.context_processor
def inject_branding():
    user_logo = None
    user_theme = "system"
    user_name = None
    if current_user_id():
        row = db.query(
            "SELECT name, logo_path, theme_preference FROM users WHERE id = %s",
            (current_user_id(),), fetchone=True,
        )
        if row:
            user_name = row["name"]
            user_logo = row["logo_path"]
            user_theme = row["theme_preference"]
    return {
        "app_name": Config.APP_NAME,
        "app_tagline": Config.APP_TAGLINE,
        "user_logo": user_logo,
        "user_theme": user_theme,
        "user_name": user_name,
    }

# ----------------------------------------------------------------------
# Auth helpers
# ----------------------------------------------------------------------

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Not authenticated"}), 401
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def current_user_id():
    return session.get("user_id")



# ----------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------

@app.route("/settings", methods=["GET"])
@login_required
def settings_page():
    user = db.query(
        "SELECT name, email, logo_path, theme_preference FROM users WHERE id = %s",
        (current_user_id(),), fetchone=True,
    )
    return render_template("settings.html", user=user)


@app.route("/settings/profile", methods=["POST"])
@login_required
def update_profile():
    def fail(message, status=400):
        if _wants_json():
            return jsonify({"error": message}), status
        flash(message, "danger")
        return redirect(url_for("settings_page"))

    name = request.form.get("name", "").strip()
    theme_preference = request.form.get("theme_preference", "system")
    if theme_preference not in ("system", "light", "dark"):
        theme_preference = "system"

    if not name:
        return fail("Name cannot be empty.")

    if len(name) > 100:
        return fail("Name must be 100 characters or fewer.")

    logo_file = request.files.get("logo")
    logo_path = None
    if logo_file and logo_file.filename:
        ext = logo_file.filename.rsplit(".", 1)[-1].lower()
        if ext not in Config.ALLOWED_LOGO_EXTENSIONS:
            return fail("Logo must be a PNG, JPG, or WEBP file.")

        head = logo_file.stream.read(64)
        logo_file.stream.seek(0)
        if not _looks_like_declared_type(head, ext):
            return fail("That file doesn't look like a valid image. Try a different file.")

        filename = secure_filename(f"user_{current_user_id()}_logo.{ext}")
        logo_file.save(os.path.join(Config.UPLOAD_FOLDER, filename))
        logo_path = f"uploads/logos/{filename}"

        # Clean up a previous logo saved under a different extension so
        # old files don't linger on disk forever.
        for old_file in glob.glob(os.path.join(Config.UPLOAD_FOLDER, f"user_{current_user_id()}_logo.*")):
            if os.path.basename(old_file) != filename:
                try:
                    os.remove(old_file)
                except OSError:
                    pass

    if logo_path:
        db.query(
            "UPDATE users SET name = %s, theme_preference = %s, logo_path = %s WHERE id = %s",
            (name, theme_preference, logo_path, current_user_id()), commit=True,
        )
    else:
        db.query(
            "UPDATE users SET name = %s, theme_preference = %s WHERE id = %s",
            (name, theme_preference, current_user_id()), commit=True,
        )

    session["user_name"] = name

    if _wants_json():
        flash("Settings saved.", "success")
        return jsonify({"success": True})

    flash("Settings saved.", "success")
    return redirect(url_for("settings_page"))


@app.errorhandler(RequestEntityTooLarge)
def handle_file_too_large(e):
    message = "That file is too large. Max upload size is 2MB."
    if _wants_json():
        return jsonify({"error": message}), 413
    flash(message, "danger")
    return redirect(url_for("settings_page"))


@app.route("/settings/password", methods=["POST"])
@login_required
def update_password():
    current_password = request.form.get("current_password", "")
    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_password", "")

    user = db.query(
        "SELECT password_hash FROM users WHERE id = %s",
        (current_user_id(),), fetchone=True,
    )
    if not user or not check_password_hash(user["password_hash"], current_password):
        flash("Current password is incorrect.", "danger")
        return redirect(url_for("settings_page"))

    if not _is_strong_password(new_password):
        flash(_PASSWORD_REQUIREMENTS_MSG, "danger")
        return redirect(url_for("settings_page"))

    if new_password != confirm_password:
        flash("New passwords do not match.", "danger")
        return redirect(url_for("settings_page"))

    if check_password_hash(user["password_hash"], new_password):
        flash("New password must be different from your current password.", "danger")
        return redirect(url_for("settings_page"))

    db.query(
        "UPDATE users SET password_hash = %s WHERE id = %s",
        (generate_password_hash(new_password), current_user_id()), commit=True,
    )
    flash("Password updated.", "success")
    return redirect(url_for("settings_page"))


@app.route("/settings/delete-account", methods=["POST"])
@login_required
def delete_account():
    confirm_password = request.form.get("confirm_password", "")
    user = db.query(
        "SELECT password_hash FROM users WHERE id = %s",
        (current_user_id(),), fetchone=True,
    )
    if not user or not check_password_hash(user["password_hash"], confirm_password):
        flash("Password incorrect. Account not deleted.", "danger")
        return redirect(url_for("settings_page"))

    db.query("DELETE FROM users WHERE id = %s", (current_user_id(),), commit=True)
    session.clear()
    flash("Your account has been deleted.", "success")
    return redirect(url_for("index"))

# ----------------------------------------------------------------------
# Auth routes
# ----------------------------------------------------------------------

@app.route("/")
def index():
    if current_user_id():
        return redirect(url_for("chat_page"))
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not email or not password:
            flash("Please fill in every field.", "danger")
            return render_template("register.html")

        if len(name) > 100:
            flash("Name must be 100 characters or fewer.", "danger")
            return render_template("register.html")

        if not _EMAIL_RE.match(email):
            flash("Please enter a valid email address.", "danger")
            return render_template("register.html")

        if not _is_strong_password(password):
            flash(_PASSWORD_REQUIREMENTS_MSG, "danger")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html")

        existing = db.query(
            "SELECT id FROM users WHERE email = %s", (email,), fetchone=True
        )
        if existing:
            flash("An account with that email already exists — log in instead.", "danger")
            return render_template("register.html")

        password_hash = generate_password_hash(password)
        user_id = db.query(
            "INSERT INTO users (name, email, password_hash) VALUES (%s, %s, %s)",
            (name, email, password_hash),
            commit=True,
        )
        session.permanent = True
        session["user_id"] = user_id
        session["user_name"] = name
        return redirect(url_for("chat_page"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = db.query(
            "SELECT * FROM users WHERE email = %s", (email,), fetchone=True
        )
        if user and check_password_hash(user["password_hash"], password):
            session.permanent = True
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            return redirect(url_for("chat_page"))

        flash("Invalid email or password.", "danger")
        return render_template("login.html")

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    # POST-only (and CSRF-protected, like our other state-changing forms)
    # so logout can't be triggered just by getting a user to click/load a
    # forged link (<img src="/logout"> etc.) from another site.
    session.clear()
    return redirect(url_for("login"))


@app.route("/forgot-password", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()

        # Always show the same message whether or not the account exists,
        # so this endpoint can't be used to find out which emails are
        # registered.
        generic_message = (
            "If an account exists for that email, we've sent a link to reset "
            "your password."
        )

        if email and _EMAIL_RE.match(email):
            user = db.query(
                "SELECT id, email FROM users WHERE email = %s", (email,), fetchone=True
            )
            if user:
                plain_token = secrets.token_urlsafe(32)
                token_hash = hashlib.sha256(plain_token.encode()).hexdigest()
                expires = datetime.utcnow() + timedelta(
                    minutes=Config.RESET_TOKEN_MAX_AGE_MINUTES
                )
                db.query(
                    "UPDATE users SET reset_token_hash = %s, reset_token_expires = %s "
                    "WHERE id = %s",
                    (token_hash, expires, user["id"]),
                    commit=True,
                )
                reset_url = url_for("reset_password", token=plain_token, _external=True)
                _send_reset_email(user["email"], reset_url)

        flash(generic_message, "success")
        return render_template("forgot_password.html")

    return render_template("forgot_password.html")


@app.route("/reset-password/<token>", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def reset_password(token):
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    user = db.query(
        "SELECT id FROM users WHERE reset_token_hash = %s AND reset_token_expires > UTC_TIMESTAMP()",
        (token_hash,),
        fetchone=True,
    )

    if not user:
        flash("That reset link is invalid or has expired. Please request a new one.", "danger")
        return redirect(url_for("forgot_password"))

    if request.method == "POST":
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not _is_strong_password(new_password):
            flash(_PASSWORD_REQUIREMENTS_MSG, "danger")
            return render_template("reset_password.html", token=token)

        if new_password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("reset_password.html", token=token)

        db.query(
            "UPDATE users SET password_hash = %s, reset_token_hash = NULL, "
            "reset_token_expires = NULL WHERE id = %s",
            (generate_password_hash(new_password), user["id"]),
            commit=True,
        )

        # If this was done by someone already logged in as this exact
        # account (i.e. triggered from Settings, not the logged-out
        # "forgot password" flow from the login page), their session is
        # still valid - send them straight back into the app instead of
        # making them log in again.
        if current_user_id() == user["id"]:
            flash("Password updated.", "success")
            return redirect(url_for("chat_page"))

        flash("Your password has been reset. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("reset_password.html", token=token)


# ----------------------------------------------------------------------
# Pages
# ----------------------------------------------------------------------

@app.route("/chat")
@app.route("/chat/<int:conversation_id>")
@login_required
def chat_page(conversation_id=None):
    conversations = db.query(
        "SELECT id, title, updated_at FROM conversations "
        "WHERE user_id = %s ORDER BY updated_at DESC",
        (current_user_id(),),
        fetchall=True,
    )
    return render_template(
        "chat.html",
        conversations=conversations,
        active_conversation_id=conversation_id,
    )


@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html")


# ----------------------------------------------------------------------
# API: Conversations - CRUD
# ----------------------------------------------------------------------

@app.route("/api/conversations", methods=["GET"])
@login_required
def api_list_conversations():
    rows = db.query(
        "SELECT id, title, created_at, updated_at FROM conversations "
        "WHERE user_id = %s ORDER BY updated_at DESC",
        (current_user_id(),),
        fetchall=True,
    )
    return jsonify(_serialize_rows(rows))


@app.route("/api/conversations", methods=["POST"])
@login_required
def api_create_conversation():
    title = (request.json or {}).get("title", "New Chat").strip() or "New Chat"
    if len(title) > 200:
        return jsonify({"error": "Title must be 200 characters or fewer"}), 400
    new_id = db.query(
        "INSERT INTO conversations (user_id, title) VALUES (%s, %s)",
        (current_user_id(), title),
        commit=True,
    )
    return jsonify({"id": new_id, "title": title})


@app.route("/api/conversations/<int:conv_id>", methods=["PUT"])
@login_required
def api_rename_conversation(conv_id):
    _assert_owns_conversation(conv_id)
    title = (request.json or {}).get("title", "").strip()
    if not title:
        return jsonify({"error": "Title cannot be empty"}), 400
    if len(title) > 200:
        return jsonify({"error": "Title must be 200 characters or fewer"}), 400
    db.query(
        "UPDATE conversations SET title = %s WHERE id = %s",
        (title, conv_id),
        commit=True,
    )
    return jsonify({"success": True})


@app.route("/api/conversations/<int:conv_id>", methods=["DELETE"])
@login_required
def api_delete_conversation(conv_id):
    _assert_owns_conversation(conv_id)
    db.query("DELETE FROM conversations WHERE id = %s", (conv_id,), commit=True)
    return jsonify({"success": True})


@app.route("/api/conversations/<int:conv_id>/messages", methods=["GET"])
@login_required
def api_get_messages(conv_id):
    _assert_owns_conversation(conv_id)
    rows = db.query(
        "SELECT id, role, content, feedback, created_at FROM messages "
        "WHERE conversation_id = %s ORDER BY created_at ASC",
        (conv_id,),
        fetchall=True,
    )
    return jsonify(_serialize_rows(rows))


# ----------------------------------------------------------------------
# API: Chat (AI integration)
# ----------------------------------------------------------------------

@app.route("/api/chat", methods=["POST"])
@login_required
@limiter.limit("20 per minute")
def api_chat():
    data = request.json or {}
    conv_id = data.get("conversation_id")
    user_message = (data.get("message") or "").strip()

    if not user_message:
        return jsonify({"error": "Message cannot be empty"}), 400

    # Create a new conversation on the fly if needed
    if not conv_id:
        title = user_message[:40] + ("..." if len(user_message) > 40 else "")
        conv_id = db.query(
            "INSERT INTO conversations (user_id, title) VALUES (%s, %s)",
            (current_user_id(), title),
            commit=True,
        )
    else:
        _assert_owns_conversation(conv_id)

    # Save the user's message
    db.query(
        "INSERT INTO messages (conversation_id, role, content) VALUES (%s, 'user', %s)",
        (conv_id, user_message),
        commit=True,
    )

    # Build history from THIS conversation only (was pulling from every
    # conversation the user has, which leaked unrelated chats into context)
    history_rows = db.query(
        "SELECT role, content FROM messages "
        "WHERE conversation_id = %s "
        "ORDER BY created_at DESC LIMIT 30",
        (conv_id,),
        fetchall=True,
    )
    history_rows.reverse()  # put back in chronological order
    ai_reply = ai_service.get_ai_reply(history_rows)

    # Save the assistant's reply
    assistant_msg_id = db.query(
        "INSERT INTO messages (conversation_id, role, content) VALUES (%s, 'assistant', %s)",
        (conv_id, ai_reply),
        commit=True,
    )
    db.query(
        "UPDATE conversations SET updated_at = NOW() WHERE id = %s",
        (conv_id,),
        commit=True,
    )

    return jsonify({"conversation_id": conv_id, "reply": ai_reply, "message_id": assistant_msg_id})


@app.route("/api/conversations/<int:conv_id>/regenerate", methods=["POST"])
@login_required
def api_regenerate(conv_id):
    _assert_owns_conversation(conv_id)

    last_assistant = db.query(
        "SELECT id FROM messages WHERE conversation_id = %s AND role = 'assistant' "
        "ORDER BY created_at DESC LIMIT 1",
        (conv_id,), fetchone=True,
    )
    if not last_assistant:
        return jsonify({"error": "Nothing to regenerate yet."}), 400

    # Drop the old reply so the fresh one takes its place
    db.query("DELETE FROM messages WHERE id = %s", (last_assistant["id"],), commit=True)

    # History scoped to this conversation only (see /api/chat for the same fix)
    history_rows = db.query(
        "SELECT role, content FROM messages "
        "WHERE conversation_id = %s "
        "ORDER BY created_at DESC LIMIT 30",
        (conv_id,), fetchall=True,
    )
    history_rows.reverse()
    if not history_rows:
        return jsonify({"error": "Nothing to regenerate yet."}), 400

    ai_reply = ai_service.get_ai_reply(history_rows)

    new_msg_id = db.query(
        "INSERT INTO messages (conversation_id, role, content) VALUES (%s, 'assistant', %s)",
        (conv_id, ai_reply),
        commit=True,
    )
    db.query(
        "UPDATE conversations SET updated_at = NOW() WHERE id = %s",
        (conv_id,), commit=True,
    )

    return jsonify({"reply": ai_reply, "message_id": new_msg_id})


@app.route("/api/conversations/<int:conv_id>/summarize", methods=["POST"])
@login_required
def api_summarize(conv_id):
    _assert_owns_conversation(conv_id)
    rows = db.query(
        "SELECT role, content FROM messages WHERE conversation_id = %s ORDER BY created_at ASC",
        (conv_id,),
        fetchall=True,
    )
    if not rows:
        return jsonify({"summary": "This conversation has no messages yet."})
    summary = ai_service.summarize_conversation(rows)
    return jsonify({"summary": summary})


@app.route("/api/conversations/<int:conv_id>/suggestions", methods=["GET"])
@login_required
def api_suggestions(conv_id):
    _assert_owns_conversation(conv_id)
    rows = db.query(
        "SELECT role, content FROM messages WHERE conversation_id = %s ORDER BY created_at ASC",
        (conv_id,),
        fetchall=True,
    )
    if not rows:
        return jsonify({"suggestions": ""})
    suggestions = ai_service.suggest_follow_up_topics(rows)
    return jsonify({"suggestions": suggestions})


@app.route("/api/messages/<int:msg_id>/feedback", methods=["POST"])
@login_required
def api_message_feedback(msg_id):
    owned = db.query(
        "SELECT m.id FROM messages m JOIN conversations c ON c.id = m.conversation_id "
        "WHERE m.id = %s AND c.user_id = %s",
        (msg_id, current_user_id()), fetchone=True,
    )
    if not owned:
        from flask import abort
        abort(404)

    feedback = (request.json or {}).get("feedback")
    if feedback not in ("up", "down", None):
        return jsonify({"error": "Invalid feedback value"}), 400

    db.query(
        "UPDATE messages SET feedback = %s WHERE id = %s",
        (feedback, msg_id), commit=True,
    )
    return jsonify({"success": True, "feedback": feedback})


# ----------------------------------------------------------------------
# API: Reporting / Analytics
# ----------------------------------------------------------------------

@app.route("/api/analytics", methods=["GET"])
@login_required
def api_analytics():
    uid = current_user_id()

    total_conversations = db.query(
        "SELECT COUNT(*) AS c FROM conversations WHERE user_id = %s",
        (uid,), fetchone=True,
    )["c"]

    total_messages = db.query(
        "SELECT COUNT(*) AS c FROM messages m "
        "JOIN conversations c ON c.id = m.conversation_id WHERE c.user_id = %s",
        (uid,), fetchone=True,
    )["c"]

    user_messages = db.query(
        "SELECT COUNT(*) AS c FROM messages m "
        "JOIN conversations c ON c.id = m.conversation_id "
        "WHERE c.user_id = %s AND m.role = 'user'",
        (uid,), fetchone=True,
    )["c"]

    # Messages sent per day for the last 7 days
    since = datetime.utcnow() - timedelta(days=6)
    daily_rows = db.query(
        "SELECT DATE(m.created_at) AS day, COUNT(*) AS c FROM messages m "
        "JOIN conversations c ON c.id = m.conversation_id "
        "WHERE c.user_id = %s AND m.created_at >= %s "
        "GROUP BY DATE(m.created_at) ORDER BY day ASC",
        (uid, since), fetchall=True,
    )
    daily_map = {row["day"].isoformat(): row["c"] for row in daily_rows}
    labels, counts = [], []
    for i in range(6, -1, -1):
        day = (datetime.utcnow() - timedelta(days=i)).date().isoformat()
        labels.append(day)
        counts.append(daily_map.get(day, 0))

    avg_messages = round(total_messages / total_conversations, 1) if total_conversations else 0

    return jsonify({
        "total_conversations": total_conversations,
        "total_messages": total_messages,
        "user_messages": user_messages,
        "avg_messages_per_conversation": avg_messages,
        "daily_labels": labels,
        "daily_counts": counts,
    })


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------

def _assert_owns_conversation(conv_id):
    conv = db.query(
        "SELECT id FROM conversations WHERE id = %s AND user_id = %s",
        (conv_id, current_user_id()),
        fetchone=True,
    )
    if not conv:
        from flask import abort
        abort(404)


def _serialize_rows(rows):
    """Convert datetime objects to strings so jsonify can handle them."""
    serialized = []
    for row in rows:
        new_row = dict(row)
        for key, value in new_row.items():
            if isinstance(value, datetime):
                new_row[key] = value.strftime("%Y-%m-%d %H:%M")
        serialized.append(new_row)
    return serialized


# JSON API endpoints (/api/*) are called only via same-origin fetch() from
# our own JS, never via a plain HTML <form>, so they're exempted from the
# CSRF token requirement that applies to the browser-submitted forms
# (login, register, settings). They're still protected by @login_required
# and SESSION_COOKIE_SAMESITE=Lax, which blocks cross-site cookie use.
for _rule in app.url_map.iter_rules():
    if _rule.rule.startswith("/api/"):
        csrf.exempt(app.view_functions[_rule.endpoint])


if __name__ == "__main__":
    # threaded=True matters here: without it, the dev server can only handle
    # ONE request at a time. A slow AI call (e.g. generating suggestions
    # when you open a chat) would otherwise block every other request -
    # switching chats, sending a new message, even loading a static file -
    # until that call finished. This is what caused the app to feel laggy
    # or unresponsive. (Production via gunicorn already runs multiple
    # worker processes, so it isn't affected by this.)
    app.run(debug=Config.DEBUG, host="0.0.0.0", port=5000, threaded=True)
