"""
Production entrypoint.

Hosts that run WSGI apps (Render, Railway, Fly.io, a plain VPS, etc.)
should point at this file instead of running app.py directly:

    gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 3

app.py's `if __name__ == "__main__"` block (the Flask dev server) is
never used in production — gunicorn imports `app` from here instead.
"""

from app import app

if __name__ == "__main__":
    app.run()
