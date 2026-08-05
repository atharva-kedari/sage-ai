"""
Application configuration.
Loads settings from the .env file so no secrets live in source code.
"""

import os
import secrets

from dotenv import load_dotenv

load_dotenv()

_INSECURE_DEFAULT_SECRET = "dev-secret-key"
_INSECURE_DEFAULT_DB_PASSWORD_HINTS = {"", "password", "root", "changeme"}


class Config:
    # Branding (change these two lines to rebrand the whole app)
    APP_NAME = os.getenv("APP_NAME", "Sage")
    APP_TAGLINE = os.getenv("APP_TAGLINE", "Talk it through. Sage keeps it organized.")

    # Flask
    # FLASK_DEBUG must be explicitly set to "True" to enable debug mode —
    # any missing/unrecognized value defaults to safe (False), unlike the
    # previous version which defaulted to True.
    DEBUG = os.getenv("FLASK_DEBUG", "False") == "True"
    # If no SECRET_KEY is set: in dev mode fall back to a random key
    # generated fresh each run (fine — it just means sessions reset on
    # restart); in production this stays empty and validate_production_config()
    # below refuses to start rather than run with no session security.
    SECRET_KEY = os.getenv("SECRET_KEY") or (secrets.token_hex(32) if DEBUG else "")

    # MySQL
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", 3306))
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "ai_chatbot_db")

    # AI provider selection: groq | openai | gemini
    AI_PROVIDER = os.getenv("AI_PROVIDER", "groq").lower()

    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")

    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")

    # ---- Outgoing mail (used for "forgot password" reset emails) ----
    # If MAIL_SERVER is left blank, the app still works locally: the reset
    # link is written to the server log (and, only while FLASK_DEBUG=True,
    # flashed on screen) instead of emailed, so you can test the flow
    # without setting up an SMTP account.
    MAIL_SERVER = os.getenv("MAIL_SERVER", "")
    MAIL_PORT = int(os.getenv("MAIL_PORT", 587))
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "True") == "True"
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER", "")

    # How long a password-reset link stays valid.
    RESET_TOKEN_MAX_AGE_MINUTES = 30

    # Per-user logo uploads
    UPLOAD_FOLDER = os.path.join("static", "uploads", "logos")
    ALLOWED_LOGO_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024  # 2 MB upload limit

    # Flask-Limiter storage backend.
    # "memory://" keeps counters in the process's own RAM, which is fine
    # for a single dev server but WRONG behind gunicorn with multiple
    # workers (Procfile runs --workers 3): each worker gets its own
    # counter, so a "10 per minute" limit becomes ~10 * workers per
    # minute in practice. Point this at Redis in production, e.g.
    # RATELIMIT_STORAGE_URI=redis://localhost:6379/0
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")

    # ---- Session / cookie hardening ----
    # These force cookies to be unreadable by JS and blocked from
    # cross-site requests — the main browser-side defenses against
    # session hijacking and CSRF.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    # SESSION_COOKIE_SECURE is its own setting (not tied to DEBUG) so you
    # can run FLASK_DEBUG=False locally over plain HTTP without the
    # browser silently dropping the session cookie (which breaks login
    # and CSRF validation with a 400). Defaults to True — the safe choice
    # for any real deployment, which must be served over HTTPS. Only set
    # this to False for local/LAN testing without HTTPS.
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "True") == "True"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 24 * 30  # 30 days


def validate_production_config():
    """
    Fail loudly at startup (instead of silently running insecurely) if
    required secrets are missing or still set to an obvious placeholder.
    Only enforced when DEBUG is off, i.e. in a real deployment.
    """
    if Config.DEBUG:
        return

    problems = []

    if not Config.SECRET_KEY or Config.SECRET_KEY == _INSECURE_DEFAULT_SECRET:
        problems.append(
            "SECRET_KEY is missing or still the placeholder value. "
            'Generate one with: python -c "import secrets; print(secrets.token_hex(32))"'
        )

    if not Config.DB_PASSWORD or Config.DB_PASSWORD.lower() in _INSECURE_DEFAULT_DB_PASSWORD_HINTS:
        problems.append("DB_PASSWORD is missing or looks like a placeholder/weak default.")

    # if Config.RATELIMIT_STORAGE_URI.startswith("memory://"):
    #     problems.append(
    #         "RATELIMIT_STORAGE_URI is 'memory://', which keeps a separate rate-limit "
    #         "counter per gunicorn worker (login/register limits become ~N times looser "
    #         "than configured). Set it to a shared backend, e.g. "
    #         "RATELIMIT_STORAGE_URI=redis://localhost:6379/0"
    #     )

    provider_key = {
        "groq": Config.GROQ_API_KEY,
        "openai": Config.OPENAI_API_KEY,
        "gemini": Config.GEMINI_API_KEY,
    }.get(Config.AI_PROVIDER, "")
    if not provider_key or provider_key.startswith("your_"):
        problems.append(
            f"AI_PROVIDER is set to '{Config.AI_PROVIDER}' but its API key is missing "
            "or still a placeholder."
        )

    if problems:
        formatted = "\n  - ".join(problems)
        raise RuntimeError(
            "Refusing to start with FLASK_DEBUG=False and an insecure configuration:\n  - "
            + formatted
            + "\n\nSet these in your .env (or your host's environment variable settings) "
            "and restart. This check only runs when FLASK_DEBUG is not 'True'."
        )


def generate_secret_key():
    """Helper for `python config.py` — prints a random key to paste into .env."""
    return secrets.token_hex(32)


if __name__ == "__main__":
    print(generate_secret_key())
