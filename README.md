# Sage — Full-Stack AI Chat Application

A full-stack AI chatbot web application with user authentication, chat CRUD
operations, a marketing landing page, and a reporting/analytics dashboard.

Rebranded from the original "AI Chatbot" starter to **Sage** — change it back
(or to anything else) in one place: `APP_NAME` / `APP_TAGLINE` in `config.py`
or `.env`. Every template reads from that single source.

**Live demo:** https://sage-ai-q8nu.onrender.com

## Screenshots

   **Landing Page**
   ![Landing Page](static/img/readme/landing.png)

   **Chat Interface**
   ![Chat Interface](static/img/readme/chat.png)

   **Analytics Dashboard**
   ![Analytics Dashboard](static/img/readme/dashboard.png)

## Tech Stack

| Layer          | Technology                                   |
|----------------|-----------------------------------------------|
| Front-End      | HTML5, CSS3, Bootstrap 5, JavaScript          |
| Back-End       | Python, Flask                                 |
| Database       | MySQL                                         |
| AI Integration | Groq API / OpenAI API / Google Gemini API     |

No new languages or frameworks were introduced in this pass — everything
below is built with what was already in the stack.

## Features

- **Landing page** (`/`) — a real marketing page for logged-out visitors,
  with an animated live chat demo, feature grid, provider band, dashboard
  teaser, and install callout. Logged-in users skip straight to chat.
- **Authentication** — register, log in, log out (hashed passwords, sessions)
- **CRUD** — create, rename, view, and delete conversations; messages are
  stored per conversation
- **AI Chat** — real AI-generated replies (pick Groq, OpenAI, or Gemini),
  now rendered as formatted Markdown (lists, code blocks, bold, links)
- **Expanded response options** on every AI reply:
  - **Copy** the reply in one click
  - **Regenerate** the last reply if it didn't land
  - **Thumbs up / down** feedback, saved per message
  - **Suggested follow-ups** as tappable chips after every answer (this
    used to be a backend-only endpoint with no UI — now it's wired up)
- **Content generation** — one-click AI **summary** of any conversation
- **Reporting / Analytics dashboard** — total conversations, total messages,
  average messages per conversation, and a 7-day messages chart
- **Responsive, installable UI** — works on Android and desktop browsers,
  and can be added to the home screen / dock as a standalone app (PWA
  manifest + icons included)

## Project Structure

```
sage-ai/
├── app.py                    # Flask app: routes (auth, CRUD, chat, analytics)
├── config.py                 # Loads settings from .env (incl. APP_NAME)
├── db.py                     # MySQL connection helper
├── ai_service.py             # Groq / OpenAI / Gemini API calls
├── requirements.txt
├── .env.example               # Copy to .env and fill in your values
├── database/
│   └── schema.sql             # MySQL tables: users, conversations, messages
├── templates/
│   ├── _head_meta.html        # Shared favicons / manifest / fonts
│   ├── base.html
│   ├── landing.html           # New marketing page
│   ├── login.html
│   ├── register.html
│   ├── chat.html
│   ├── _sidebar_content.html
│   └── dashboard.html
└── static/
    ├── css/style.css          # App shell styles
    ├── css/landing.css        # Landing page styles
    ├── js/chat.js
    ├── js/dashboard.js
    ├── js/landing.js
    ├── manifest.json          # PWA manifest (installable on Android/desktop)
    └── img/
        ├── logo-mark.svg       # Inline mark (nav/sidebar/footer)
        ├── icon.svg            # Rounded-tile favicon source
        ├── icon-square.svg     # Full-bleed source for app icons
        ├── icon-192.png / icon-512.png   # PWA icons
        ├── apple-touch-icon.png
        └── favicon-32.png / favicon-16.png
```

## Setup Instructions (VS Code)

### 1. Open the folder
Open the `sage-ai` folder in VS Code.

### 2. Create a virtual environment
```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Set up MySQL
Make sure MySQL Server is installed and running, then run the schema:
```bash
mysql -u root -p < database/schema.sql
```
This creates the `ai_chatbot_db` database and its tables.

Already had this project set up before this update? You only need one line
instead of dropping anything:
```sql
ALTER TABLE messages ADD COLUMN feedback ENUM('up','down') DEFAULT NULL;
```

### 5. Configure environment variables
Copy the example file and fill in your own values:
```bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```
Open `.env` and set:
- Your MySQL username/password
- `AI_PROVIDER` (`groq`, `openai`, or `gemini`) and the matching API key
  - Groq keys are free: https://console.groq.com/keys
- Optionally `APP_NAME` / `APP_TAGLINE` to rebrand without touching code

### 6. Run the app
```bash
python app.py
```
Open **http://localhost:5000** in your browser — you'll land on the new
marketing page if you're logged out.

### Installing it like an app (Android / desktop)
Once running behind a real URL (or `localhost` in Chrome/Edge), open the
site and use the browser's **"Install app" / "Add to Home screen"** option.
The manifest and icons are already wired up in `_head_meta.html`.

## Notes for the demo/presentation

- New accounts are created from the **Sign Up** page; passwords are stored
  as secure hashes, never in plain text.
- Each chat is a row in `conversations`; each message (from the user or the
  AI) is a row in `messages` linked to that conversation — this is the CRUD
  layer (create a chat, read messages, rename/update a chat, delete a chat,
  plus the new per-message feedback update).
- The **Summarize** button, the **suggested follow-ups**, and the
  **Dashboard** page all demonstrate the "content generation / summaries /
  analytics" requirement — all three are generated live by the AI API or
  aggregated live from MySQL, nothing is hardcoded.
- The UI uses Bootstrap 5's grid and an `offcanvas` sidebar for the app
  shell, and a dependency-free custom layout for the landing page, so it
  adapts cleanly between mobile and desktop without any custom breakpoints
  library.

## Security hardening (added for production)

This project was reviewed and hardened before publishing. Summary of what
changed and why:

| Area | What's in place |
|---|---|
| Secrets | Loaded only from environment variables (`.env` locally, host env vars in production). `.env` is git-ignored and never bundled into releases. |
| Startup validation | With `FLASK_DEBUG` off, the app **refuses to start** if `SECRET_KEY`, `DB_PASSWORD`, or the active AI provider's key is missing or still a placeholder — see `config.py::validate_production_config`. |
| Session cookies | `HttpOnly`, `SameSite=Lax`, and `Secure` (HTTPS-only) once `FLASK_DEBUG=False`. |
| CSRF | Every browser-submitted form (login, register, settings) carries a CSRF token via Flask-WTF. JSON `/api/*` endpoints are exempt since they're only ever called by same-origin `fetch()`, not a plain form. |
| Rate limiting | Login and registration: 10 attempts/minute per IP. AI chat: 20 messages/minute per session — protects your API quota/cost from abuse. |
| File upload | Extension allow-list **and** a magic-byte check so a renamed file (e.g. `.exe` → `.png`) is rejected, not just filtered by filename. Old logo files are cleaned up on replace. Oversized uploads return a clean 413 message instead of a stack trace. |
| Error pages | Custom 404/500 pages — no stack traces or internals ever reach the browser. Server-side errors are logged instead. |
| Security headers | `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy` on every response, plus HSTS once running over HTTPS. |
| AI provider errors | Failures are logged server-side only, with any API key redacted first (matters most for Gemini, whose key rides in the URL). The user-facing message never includes internals or a "check your .env" hint. |

**Before you deploy**, rotate any credentials that were ever shared,
committed, or zipped up outside your own machine — a new `SECRET_KEY`,
a new database password, and a new key from your AI provider's dashboard.
Old ones should be treated as burned.

## Deploying

1. **Generate a real secret key**
   ```bash
   python config.py
   ```
   Copy the output into `SECRET_KEY` in your host's environment variables.

2. **Set environment variables on your host** (Render, Railway, Fly.io, a VPS,
   etc.) — same names as `.env.example`, but with real values:
   `SECRET_KEY`, `FLASK_DEBUG=False`, `DB_HOST`, `DB_PORT`, `DB_USER`,
   `DB_PASSWORD`, `DB_NAME`, `AI_PROVIDER`, `RATELIMIT_STORAGE_URI`, and the
   API key for whichever provider you chose. **Never commit these or put
   them in a zip you share.**

   ⚠️ **Don't skip `RATELIMIT_STORAGE_URI`.** If it's left unset it falls
   back to `memory://`, which keeps a separate rate-limit counter *per
   gunicorn worker* — with `--workers 3` (see step 5), your "10 attempts/
   min" login limit silently becomes closer to 30, since each worker counts
   Point it at Redis instead, e.g.
  `RATELIMIT_STORAGE_URI=redis://<host>:6379/0` for a plain (non-TLS) Redis
  server, or `rediss://<host>:6379/0` (note the double-S) if your provider
  requires TLS — Upstash and most managed Redis hosts do.

3. **Create the database schema** by running `database/schema.sql` against
   your production MySQL instance.

4. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

5. **Run with gunicorn** (not `python app.py` — that's the dev server)
   ```bash
   gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 3 --timeout 60
   ```
   A `Procfile` is included for platforms that auto-detect it
   (Railway, Heroku-style buildpacks).

6. **Put it behind HTTPS.** Most platforms (Render, Railway, Fly.io) do this
   automatically. If you're on a raw VPS, put nginx or Caddy in front with a
   free Let's Encrypt certificate — `SESSION_COOKIE_SECURE` requires HTTPS
   to work, so cookies won't be set correctly over plain HTTP in production.

7. Visit your domain, confirm registration/login/chat/settings all work,
   then check `/this-should-404` renders the clean 404 page instead of a
   stack trace.
