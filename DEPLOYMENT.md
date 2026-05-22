# Deployment — DrawMark AI

Two supported paths. Path (b) is the one that works today; path (a) is the target full-stack layout once the worker queue and object storage land.

---

## (a) Docker Compose — *planned, full stack*

The future production topology bundles backend + worker + frontend + Postgres + Redis + MinIO + Nginx in a single compose file. The current `docker-compose.yml` at the repo root is a minimal dev stub (backend + frontend, SQLite, no worker).

```mermaid
flowchart LR
    Nginx -- /api/* --> Backend
    Nginx -- /* --> Frontend
    Backend --> Postgres
    Backend --> Redis
    Backend --> MinIO
    Worker --> Postgres
    Worker --> Redis
    Worker --> MinIO
    Worker --> OpenAI
    Worker --> DeepInfra
```

The compose file will look approximately like this (do not copy verbatim — services like `arq` worker are still being designed):

```yaml
services:
  nginx:        # TLS termination, static frontend, /api proxy
  backend:      # uvicorn app.main:app, depends on postgres + redis
  worker:       # arq worker, runs AI summaries + Whisper + PDF generation
  frontend:     # nginx-static, serves built /dist
  postgres:     # 16-alpine, persistent volume
  redis:        # 7-alpine, persistent volume
  minio:        # S3-compatible object storage for drawing files + audio
```

Track progress in [CHANGELOG.md](CHANGELOG.md). Until then use path (b).

---

## (b) Manual single-host — *current viable path*

Target: one Linux or Windows host, uvicorn behind a reverse proxy (Nginx / Caddy / IIS), Vite output served as static files.

### 1. Backend

```bash
cd backend
python -m venv .venv && .venv\Scripts\activate          # Windows
# source .venv/bin/activate                              # macOS / Linux
pip install -r requirements.txt
copy .env.example .env                                   # Windows: copy ; *nix: cp
# Edit .env — at minimum: secret_key, openai_api_key, deepinfra_api_key, allowed_origins, database_url

# Schema bootstrap (pick one):
alembic upgrade head        # NEW — once Alembic ships (tracked in CHANGELOG 1.1.0)
python seed_data.py         # current fallback: drops + recreates + loads demo data

# Serve
uvicorn app.main:app --host 0.0.0.0 --port 8033
# Production: drop --reload, add --workers $(nproc) and a process supervisor (systemd, sc.exe, supervisord).
```

> Until the Alembic migration ships, `seed_data.py` is the canonical way to bootstrap a schema — it runs `Base.metadata.drop_all` + `create_all` + demo inserts. A raw SQL snapshot is also kept at `backend/migrations/V001__init_schema.sql` for tools that prefer SQL.

### 2. Frontend

```bash
cd frontend
npm install
npm run build               # outputs frontend/dist/
# Serve frontend/dist/ from any static server (Nginx, Caddy, IIS, S3+CloudFront).
```

A minimal Nginx server block:

```nginx
server {
    listen 443 ssl http2;
    server_name drawmark.example.com;

    ssl_certificate     /etc/ssl/drawmark.crt;
    ssl_certificate_key /etc/ssl/drawmark.key;

    # Static frontend
    root /var/www/drawmark/dist;
    index index.html;
    location / { try_files $uri /index.html; }

    # Backend
    location /api/ {
        proxy_pass         http://127.0.0.1:8033;
        proxy_set_header   X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header   X-Forwarded-Proto $scheme;
        proxy_set_header   Host $host;
        proxy_read_timeout 120s;        # Whisper uploads can be slow
    }
    location = /health { proxy_pass http://127.0.0.1:8033; }
}
```

---

## Environment variables — production must-set

| Key | Why |
|---|---|
| `secret_key` | JWT signing key. Generate with `python -c "import secrets; print(secrets.token_hex(32))"`. Rotating this invalidates all existing tokens. |
| `database_url` | `postgresql+asyncpg://user:pass@host:5432/drawmark` in prod. SQLite is single-writer and not safe for multi-worker uvicorn. |
| `openai_api_key` | Without it, summaries, permit conditions, and drawing-analysis output fall back to deterministic mocks (visible via `ai_source: "mock"` in API responses). |
| `deepinfra_api_key` | Without it, voice transcription falls back to the canned demo transcript — Whisper is effectively disabled. |
| `allowed_origins` | JSON array. Set to your real domain(s) only — `["https://drawmark.example.com"]`. Never use `["*"]`. |

Full env reference: [README.md → Environment variables](README.md#environment-variables).

---

## Security hardening checklist

Before exposing the service on a public network:

- [ ] Rotate **both** demo passwords (`admin@drawmark.test`, `examiner@drawmark.test`). Drop seed users entirely if you don't need a demo path in prod.
- [ ] Set `secret_key` to a fresh 64-hex-char value. The Pydantic validator already refuses weak/short values, but verify on boot.
- [ ] Restrict `allowed_origins` to your real domain(s). No localhost, no wildcards.
- [ ] Front everything with HTTPS via a reverse proxy. HSTS is already emitted by the security-headers middleware.
- [ ] Restrict file permissions on `.env` to the backend service user only (`chmod 600 backend/.env`).
- [ ] Set planned `TRUSTED_HOSTS` / `ALLOWED_HOSTS` once the Starlette TrustedHostMiddleware ships (see [docs/SECURITY.md](docs/SECURITY.md#planned)).
- [ ] Enable a Sentry DSN (planned env: `sentry_dsn`) before flipping logs from stdout to ELK / Loki / Datadog — exceptions need a destination.
- [ ] Open only ports 80 + 443 in the firewall. The backend should not be reachable on `:8033` from the public internet.
- [ ] Configure logrotate (or Windows ETW) on stdout/stderr capture from uvicorn.

---

## Backups

### SQLite (dev / small single-host)

The DB is a single file. While the process is running, `sqlite3 .backup` is the safest path:

```bash
sqlite3 backend/drawmark.db ".backup '/var/backups/drawmark-$(date +%F).db'"
```

A plain `cp backend/drawmark.db …` works if you've quiesced the server, but is not safe under live writes.

### Postgres (prod)

```bash
pg_dump -Fc -h $PGHOST -U $PGUSER -d drawmark > drawmark-$(date +%F).dump
# Restore:
pg_restore -d drawmark drawmark-$(date +%F).dump
```

Run nightly. Retain ≥ 30 days. Test a restore quarterly.

---

## Monitoring

- **Health** — `GET /health` returns `{"status":"ok","service":"DrawMark AI"}`. Wire this to your load balancer's health check and any external uptime monitor.
- **Logs** — uvicorn writes to stdout. The request-ID middleware emits one structured line per request:
  `request_id=… method=POST path=/api/v1/projects/1/review status=201 duration_ms=14.2`.
  Ship that to whatever log pipeline you run (ELK, Loki, Datadog, CloudWatch).
- **Metrics** — not exposed yet. Planned: Prometheus-style `/metrics` endpoint via `prometheus-fastapi-instrumentator`.
- **Tracing** — planned OpenTelemetry export, with auto-instrumentation for FastAPI, SQLAlchemy, and httpx.
- **Exceptions** — planned Sentry SDK; for now, unhandled errors hit the global `500` handler in `app/main.py` and are logged with the request ID.

---

## Rollback

Per release tag in [CHANGELOG.md](CHANGELOG.md):

1. Stop uvicorn / docker compose.
2. `git checkout v1.0.0` (or whichever tag).
3. Reinstall the locked deps (`pip install -r backend/requirements.txt`, `npm ci`).
4. Restore DB from backup if the schema changed.
5. Restart.

Schema changes will be captured in Alembic revisions once the migration story lands. Until then, expect a destructive `seed_data.py` reset on downgrades that cross schema boundaries.
