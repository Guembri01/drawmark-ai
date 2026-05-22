# Quick Start — DrawMark AI

Clone-to-running in roughly five minutes on a developer laptop.

---

## Prerequisites
- Python **3.11+** — verify with `python --version`
- Node.js **18+** — verify with `node --version`
- Git

---

## Steps

1. **Clone**
   ```bash
   git clone <repo-url> drawmark-ai
   cd drawmark-ai
   ```

2. **Backend virtual env**
   ```bash
   cd backend
   python -m venv .venv
   .venv\Scripts\activate          # Windows
   # source .venv/bin/activate     # macOS / Linux
   ```

3. **Install backend deps**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure env**
   ```bash
   copy .env.example .env          # Windows
   # cp .env.example .env          # macOS / Linux
   ```
   Open `.env` and set:
   - `secret_key` — generate with `python -c "import secrets; print(secrets.token_hex(32))"`. Must be ≥ 32 chars.
   - `openai_api_key` — your OpenAI key (otherwise AI summaries fall back to deterministic mocks tagged `ai_source: "mock"`).
   - `deepinfra_api_key` — your DeepInfra key (otherwise Whisper falls back to a canned demo transcript).

5. **Bootstrap the database**

   Once Alembic ships (tracked in [CHANGELOG.md → 1.1.0](CHANGELOG.md)):
   ```bash
   alembic upgrade head
   ```

   Until then, use `seed_data.py` — it drops + recreates the schema and loads the demo dataset in one shot:
   ```bash
   python seed_data.py
   ```
   > `seed_data.py` is destructive on first run (it calls `Base.metadata.drop_all`). It is safe to re-run during development to reset to a clean demo state.

6. **Start the API**
   ```bash
   uvicorn app.main:app --reload --port 8033
   ```
   Swagger UI: http://localhost:8033/api/docs · Health: http://localhost:8033/health

7. **Frontend deps** *(new shell)*
   ```bash
   cd frontend
   npm install
   ```

8. **Start the frontend**
   ```bash
   npm run dev
   ```
   Open http://localhost:5033.

---

## Verify it works

1. Browse to **http://localhost:5033** — you should see the glassmorphism login screen.
2. Log in with **`admin@drawmark.test`** (current seed uses `admin@drawmark.ai`; check [README → Default credentials](README.md#default-credentials)) and the seeded password (`Admin123!` in current seed, target `Passw0rd!` post-rotation).
3. You should land on the dashboard with four KPI tiles (Total projects, Approved rate, Avg review days, Open deficiencies) and four building projects in the right rail.
4. Click the first project (**Downtown Office Tower**, permit `BP-2026-10001`). You should see:
   - A compliance review with **~12 items** spread across IBC / ADA / NFPA / ASHRAE.
   - The AI-generated summary populated (will show `ai_source: openai` if your key is set, `mock` otherwise).
   - Drawing sets in the lower section.
5. Navigate to **Analytics** — pie / bar charts should render with the four canonical code standards on the x-axis.

If any of those panels show "No data" with valid seed data loaded, see Troubleshooting below.

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `pydantic.ValidationError: secret_key must be at least 32 chars` on `uvicorn` startup | `.env` missing or `secret_key` too short / weak | Generate with `python -c "import secrets; print(secrets.token_hex(32))"` and set in `backend/.env`. |
| Browser console shows **CORS error** hitting `:8033` | `allowed_origins` doesn't include the frontend origin | Add `http://localhost:5033` to `allowed_origins` in `backend/.env` (it's a JSON array). Default already includes `:5173` and `:3000` but **not** `:5033`. |
| Compliance summary text reads "COMPLIANCE REVIEW SUMMARY — …" with no model-specific phrasing, or response shows `"ai_source": "mock"` | `openai_api_key` unset, invalid, or hit a quota | Set `openai_api_key` in `.env` and restart uvicorn. Check OpenAI dashboard for usage. |
| Voice annotation upload returns the same fixed transcript every time ("Egress corridor on Level 3 is 36 inches wide…") | `deepinfra_api_key` unset, or `mock_whisper=true` | Set `deepinfra_api_key` in `.env`. Confirm `mock_whisper` is unset / `false`. |
| `sqlite3.OperationalError: no such column: annotations.voice_transcript` after pulling new code | DB pre-dates the voice-annotation columns | The lifespan migration in `app/main.py` adds them via `PRAGMA table_info` + `ALTER TABLE` on boot. If you're on Postgres, run the Alembic revision (when shipped) or `python seed_data.py` to rebuild. |
| Frontend blank page / API calls 404 | Vite dev proxy not running, or backend not on `:8033` | Confirm `frontend/vite.config.ts` proxies `/api → http://localhost:8033` and uvicorn is on port 8033. |
| Port 8033 or 5033 already in use | Another uvicorn / node process | `netstat -ano | findstr :8033` (Windows) or `lsof -iTCP:8033` (*nix), kill the process, restart. |
| `alembic: command not found` | Alembic not yet shipped, or venv not activated | Use `python seed_data.py` as the schema-bootstrap fallback. See [CHANGELOG → 1.1.0](CHANGELOG.md#110---2026-05-21). |
| Swagger 404 at `/docs` | Swagger is mounted at `/api/docs`, not `/docs` | Browse to **http://localhost:8033/api/docs**. |

For everything else, file an issue with the `X-Request-ID` header from the failing response — every request line in the backend log is keyed by that UUID.
