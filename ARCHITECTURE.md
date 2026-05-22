# Architecture — DrawMark AI

DrawMark AI is an async-Python + React SPA for building-permit compliance review. The backend is intentionally small (one FastAPI process, one DB) and pushes heavy work — LLM calls, Whisper transcription, OCR — to third-party APIs to keep the box stateless.

---

## 1. System topology

```mermaid
flowchart TD
    Browser["Plan examiner browser<br/>(React 18 SPA, MediaRecorder)"]
    Vite["Vite dev server :5033<br/>(prod: Nginx static)"]
    API["FastAPI :8033<br/>uvicorn + slowapi + middlewares"]
    DB[("SQLAlchemy 2.0 async<br/>SQLite (dev) / Postgres (prod)")]
    Redis[("Redis<br/>planned — rate-limit + job queue")]
    S3[("Object storage<br/>planned — drawing files + audio")]
    OpenAI["OpenAI API<br/>gpt-4.1-mini-2025-04-14"]
    Deep["DeepInfra<br/>openai/whisper-large-v3"]
    Azure["Azure Document Intelligence<br/>optional — OCR"]

    Browser -- HTTPS --> Vite
    Vite -- /api proxy --> API
    API <--> DB
    API -. planned .-> Redis
    API -. planned .-> S3
    API -- chat completions --> OpenAI
    API -- audio.transcriptions --> Deep
    API -- analyze --> Azure
```

The frontend is a static SPA. In dev, Vite proxies `/api/**` → `http://localhost:8033` (see `frontend/vite.config.ts`). In prod, the same job is done by Nginx (or any reverse proxy). Backend default port is **8033**, frontend dev port is **5033**.

---

## 2. Request lifecycle — permit compliance review

```
POST /api/v1/projects/{id}/review
        │
        ▼
1. start_compliance_review (routers/projects.py)
        │  load project, create ComplianceReview row
        ▼
2. compliance_engine.run_all_checks(project)
        │  deterministic IBC/ADA/NFPA/ASHRAE checks
        │  → list[ComplianceItem dict]
        ▼
3. db.add_all(compliance_items)  →  commit
        │
        ▼
4. BackgroundTasks → _generate_and_save_summary(review_id, project, db)
        │  ai_service.generate_compliance_summary(project, items)
        │     ├── OpenAI gpt-4.1-mini-2025-04-14  → ai_source="openai"
        │     └── deterministic mock              → ai_source="mock"
        │  persist ComplianceReview.ai_summary
        ▼
5. Response: ReviewDetailOut (compliance items already attached)
```

The deterministic engine runs synchronously so the response is never empty; the AI summary lands a few seconds later. The frontend polls `GET /api/v1/reviews/{id}` to pick up the summary.

---

## 3. Voice-annotation pipeline (Phase A + Phase B)

```mermaid
sequenceDiagram
    autonumber
    participant UI as React (VoiceAnnotation.tsx)
    participant MR as MediaRecorder
    participant API as FastAPI
    participant Whisper as Whisper Large v3 (DeepInfra)
    participant DB as SQLite/Postgres
    participant Analyzer as drawing_review_analyzer
    participant PDF as review_brief_pdf_service

    UI->>MR: start recording (webm/opus)
    UI->>MR: stop → Blob
    UI->>API: POST /api/v1/voice-annotations/drawing/{id}/upload (multipart)
    API->>Whisper: audio.transcriptions.create(file, model=openai/whisper-large-v3)
    Whisper-->>API: { text, language }
    API->>DB: INSERT Annotation (annotation_type="voice", voice_transcript, transcript_status="completed")
    API-->>UI: serialized annotation row
    UI->>API: POST /api/v1/drawings/{id}/voice-cross-validate
    API->>Analyzer: detect_code_domains(transcript) + compare vs compliance_items
    Analyzer-->>API: { voice_only_findings, ai_only_findings, severity_drift, talking_points }
    API-->>UI: cross-validation report
    UI->>API: GET /api/v1/drawings/{id}/review-brief.pdf
    API->>PDF: reportlab compose (compliance items + talking points + voice transcripts)
    API-->>UI: application/pdf
```

`transcript_status` lifecycle values: `not_applicable` (text annotations), `pending`, `completed`, `failed`. When `DEEPINFRA_API_KEY` is unset or `MOCK_WHISPER=true`, `WhisperService` returns a deterministic AEC-flavoured mock so dev/CI runs work offline.

---

## 4. Module reference

### `backend/app/routers/`
| Module | Prefix | Purpose |
|---|---|---|
| `auth.py` | `/api/v1/auth` | `POST /register`, `POST /login` — JWT issuance, bcrypt password verify |
| `projects.py` | `/api/v1/projects` | CRUD + assign + run-review + permit-conditions |
| `drawings.py` | `/api/v1/drawings` | Drawing sets, upload, AI analyze, voice cross-validate, PDF brief |
| `reviews.py` | `/api/v1/reviews` | List, detail, regenerate summary, complete, item PATCH |
| `annotations.py` | `/api/v1/annotations` | Text annotations on drawings |
| `voice_annotations.py` | `/api/v1/voice-annotations` | Whisper upload + list per drawing |
| `analytics.py` | `/api/v1/analytics` | Dashboard KPIs aggregated on `compliance_items.code_standard` |

### `backend/app/services/`
| Module | Purpose |
|---|---|
| `ai_service.py` | OpenAI client wrapper. Methods: `analyze_drawing`, `generate_compliance_summary`, `generate_permit_conditions`, `classify_project_complexity`. Every output is tagged with `ai_source ∈ {openai, mock}` + `ai_model`. |
| `compliance_engine.py` | Pure Python rule engine. Runs IBC/ADA/NFPA/ASHRAE deterministic checks against project attributes (area, stories, occupancy, sprinklered). Emits compliance-item dicts that get persisted. |
| `whisper_service.py` | DeepInfra Whisper Large v3 client with OpenAI-compatible SDK. Cascading fallbacks: DeepInfra → OpenAI Whisper → mock. |
| `drawing_review_analyzer.py` | Cross-validation. Regex-based code-domain detection (IBC/ADA/NFPA/ASHRAE/OSHA) + severity keyword detection. Builds `voice_only_findings`, `ai_only_findings`, `severity_drift`, `talking_points`. |
| `review_brief_pdf_service.py` | reportlab-based PDF brief: project header, compliance items grouped by standard, voice transcripts, talking points, suggested permit conditions. |

---

## 5. Database ER

Eight tables. All FKs are integer-PK based; soft-delete is not yet implemented (see [docs/DATABASE.md](docs/DATABASE.md) for the planned roadmap).

```mermaid
erDiagram
    USERS ||--o{ BUILDING_PROJECTS : "assigned_reviewer"
    USERS ||--o{ COMPLIANCE_REVIEWS : "reviewer"
    USERS ||--o{ ANNOTATIONS : "author"
    BUILDING_PROJECTS ||--o{ DRAWING_SETS : "has"
    BUILDING_PROJECTS ||--o{ COMPLIANCE_REVIEWS : "has"
    BUILDING_PROJECTS ||--o{ PERMIT_PACKAGES : "has"
    DRAWING_SETS ||--o{ DRAWINGS : "contains"
    DRAWINGS ||--o{ ANNOTATIONS : "has"
    COMPLIANCE_REVIEWS ||--o{ COMPLIANCE_ITEMS : "contains"
    COMPLIANCE_ITEMS ||--o{ ANNOTATIONS : "linked-by"

    USERS {
      int id PK
      string email UK
      string hashed_password
      string full_name
      string role
      string organization
      string license_number
      bool is_active
      datetime created_at
    }
    BUILDING_PROJECTS {
      int id PK
      string permit_number UK
      string project_name
      string occupancy_class
      string construction_type
      float total_area_sqft
      int stories
      int occupant_load
      bool sprinklered
      string status
      int assigned_reviewer_id FK
      float ai_risk_score
      string ai_complexity
    }
    DRAWING_SETS {
      int id PK
      int project_id FK
      string set_name
      string version
      string status
    }
    DRAWINGS {
      int id PK
      int drawing_set_id FK
      string sheet_number
      string discipline
      string filename
      bool ai_analyzed
      text ai_elements_detected
    }
    COMPLIANCE_REVIEWS {
      int id PK
      int project_id FK
      int reviewer_id FK
      string review_type
      string code_standards
      string status
      string overall_result
      text ai_summary
    }
    COMPLIANCE_ITEMS {
      int id PK
      int review_id FK
      string code_standard
      string code_section
      text requirement
      string status
      text finding
      string severity
      text correction_required
      bool resolved
    }
    ANNOTATIONS {
      int id PK
      int drawing_id FK
      int compliance_item_id FK
      int author_id FK
      string annotation_type
      float x_position
      float y_position
      text content
      text voice_file_url
      text voice_transcript
      string transcript_status
    }
    PERMIT_PACKAGES {
      int id PK
      int project_id FK
      string package_type
      string status
      text conditions
      text ai_generated_conditions
    }
```

---

## 6. Security layers

Implemented today (verifiable in `backend/app/`):
- **Password hashing** — `passlib[bcrypt]` (`auth.py`).
- **JWT HS256** — `python-jose`, `algorithm` + `access_token_expire_minutes` from settings.
- **Rate limiting** — `slowapi`, default `60/minute`. As of v1.1.0 the limit key is **token-keyed** (per authenticated user) rather than IP, so a shared NAT egress doesn't get throttled.
- **CORS** — explicit allow-list from `settings.allowed_origins`. No wildcards in defaults.
- **Security headers middleware** (`main.py`): `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `X-XSS-Protection: 1; mode=block`, `Strict-Transport-Security: max-age=31536000; includeSubDomains`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: geolocation=(), microphone=(), camera=()`.
- **Request-ID correlation** — `request_id_middleware` injects a UUID4 into `request.state.request_id`, logs `method/path/status/duration_ms`, and echoes `X-Request-ID` to the client.
- **Secret-key strength validator** — Pydantic refuses any `secret_key` shorter than 32 chars or matching the known-weak default.
- **`.env` excluded from git** — `.env.LOCAL_DO_NOT_COMMIT` convention documented in `backend/.env.example`.

Planned (scaffolding in v1.1.0, full rollout v1.2.0):
- **Refresh tokens** — long-lived refresh + short-lived access, rotation on refresh, server-side revocation list.
- **Multi-tenancy** — `organization_id` on every domain table; PostgreSQL Row-Level Security policies bound to a tenant claim in the JWT.
- **Audit log** — append-only `audit_events` table for every write op.

See [docs/SECURITY.md](docs/SECURITY.md) for the full security model.

---

## 7. Observability

- **Structured logging** via stdlib `logging`, one log line per request emitted by `request_id_middleware`. Format is greppable key-value pairs (`request_id=… method=GET path=/api/v1/projects/ status=200 duration_ms=12.3`).
- **/health** endpoint returns `{"status": "ok", "service": "DrawMark AI"}` — wire to your load balancer.
- **Planned**: Sentry SDK for unhandled exceptions, OpenTelemetry traces (FastAPI + SQLAlchemy + httpx instrumentation) exported to OTLP.

---

## 8. Scaling considerations

The current architecture targets a single permit jurisdiction — low hundreds of plan examiners, drawing sets that are mostly documents, not raster images. The bottlenecks and planned mitigations:

| Bottleneck today | Mitigation |
|---|---|
| SQLite single-writer | Switch `database_url` to `postgresql+asyncpg://…`. Schemas are SQLite-/Postgres-compatible — no surrogate-type tricks. |
| Drawing files on the local FS | Move uploads to S3 / MinIO. `drawings.filename` already holds an opaque string ready to become an object key. |
| AI calls in request thread (`BackgroundTasks`) | Externalize to an async job queue — `arq` over Redis is the planned default. Compliance-review summary, voice transcription, PDF generation all become jobs with retry + idempotency. |
| Whisper latency on long recordings | Stream chunked uploads or pre-chunk client-side. DeepInfra accepts files up to 25 MB today. |
| Rate-limit storage in-process | Move slowapi to a Redis backend so all uvicorn workers share counters. |

Until those land, the safe operating envelope is one uvicorn process behind a reverse proxy, SQLite on a healthy SSD, and `BackgroundTasks` for the AI summary step.
