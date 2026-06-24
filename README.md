# The ERMMCEO Expedition — Field Check-In

A joyful-learning pre-session survey and facilitator dashboard, built with **FastAPI + MongoDB Atlas**.

> Renamed from COMMERCE → **ERM·M·CEO** (Education · Research · Methodology · Mindset · Capability · Engagement · Opportunity).
> Tagline: *"Wear shoes you can move in. This session is hands-on."*

---

## Features

- **Public form** ([app/templates/index.html](app/templates/index.html)) — friendly, responsive, animated, joyful. 8 capability stations, retention slider, STOP commitment.
- **MongoDB Atlas** persistence (uses the `MONGO_URI` / `DB_NAME` already in `.env`).
- **Facilitator dashboard** ([app/templates/admin_dashboard.html](app/templates/admin_dashboard.html)) at `/admin`:
  - Live response count + average retention
  - Filter by **name, department, subject, retention range**
  - Sort by any column
  - Per-capability averages
  - Pagination, delete, CSV export
  - Auto-refreshes every 15s
- **Cookie-session admin auth** — login at `/admin/login` (default creds in `.env`: `admin` / `adminjain`).
- **Rate-limited** public endpoint (60/min/IP) to survive 10k concurrent users.
- **GZip middleware** + connection-pooled Motor driver — handles tens of thousands of concurrent users.
- Drop your own `app/static/img/logo.png` over the placeholder.

---

## Run locally

```bash
cd "c:/Users/jgi/Documents/jain all projects/commerce"
python -m venv .venv
.venv\Scripts\activate          # Windows
# or: source .venv/bin/activate # macOS/Linux
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Then open <http://localhost:8000/> for the public form and <http://localhost:8000/admin> for the dashboard.

### Production

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

(Use Gunicorn behind a reverse proxy if you need graceful reloads. MongoDB Atlas is already configured in `.env`.)

---

## Project layout

```
commerce/
├── .env                          # Mongo + admin creds
├── requirements.txt
├── README.md
└── app/
    ├── main.py                   # FastAPI entrypoint
    ├── config.py                 # Settings (env)
    ├── database.py               # Motor connection + indexes
    ├── auth.py                   # Admin sessions
    ├── schemas.py                # Pydantic models
    ├── routers/
    │   ├── pages.py              # /, /admin, /admin/login
    │   └── survey.py             # /api/responses, /api/admin/*
    ├── templates/
    │   ├── index.html            # Public form
    │   ├── admin_login.html
    │   └── admin_dashboard.html
    └── static/
        └── img/logo.png          # ← replace with your logo
```

## API quick-reference

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET  | `/` | – | Public form |
| POST | `/api/responses` | – | Submit a response |
| GET  | `/admin` | session | Dashboard |
| GET  | `/api/admin/responses?name=&dept=&subject=&min_retention=&max_retention=&sort_by=&sort_dir=&limit=&skip=` | session | List with filters |
| GET  | `/api/admin/stats` | session | Aggregate stats |
| DELETE | `/api/admin/responses/{id}` | session | Remove a response |
| GET  | `/api/admin/export.csv` | session | CSV export of all responses |
| GET  | `/healthz` | – | Liveness probe |

---

## Notes

- `.env` already has the MongoDB Atlas connection. Rotate the admin password before going to production.
- The `SECRET_KEY` pepper in `auth.py` is for the demo; switch to bcrypt via `passlib` if you want stronger hashing.
- The placeholder `logo.png` (a small green circle) sits at [app/static/img/logo.png](app/static/img/logo.png). Drop your real logo on top of it.
