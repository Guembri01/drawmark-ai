# Database

DrawMark uses SQLAlchemy 2.0's async ORM. Eight tables — defined in `backend/app/models.py` — cover users, projects, drawing sets, drawings, reviews, compliance items, annotations, and permit packages. SQLite (`aiosqlite`) is the dev default; Postgres (`asyncpg`) is the production target.

---

## ER diagram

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
    COMPLIANCE_ITEMS ||--o{ ANNOTATIONS : "links"
```

Cardinality is `1 → many` everywhere; `Annotation.compliance_item_id` is optional (a free-floating annotation that isn't yet tied to a finding).

---

## Indexes

Today (declared via `index=True` on the ORM):

| Table | Column | Why |
|---|---|---|
| `users` | `email` (unique) | Login lookup. |
| `building_projects` | `permit_number` (unique) | Display-facing permit lookup, ensures no duplicates. |

Planned additions before scaling past a few thousand projects:

| Table | Column(s) | Why |
|---|---|---|
| `compliance_items` | `(review_id, code_standard)` | Analytics aggregation hits this combo every dashboard load. |
| `compliance_items` | `status` partial index where `resolved = false` | Open-deficiencies count. |
| `annotations` | `(drawing_id, annotation_type)` | Voice-vs-text split in the drawing viewer. |
| `compliance_reviews` | `(project_id, created_at DESC)` | "Latest review for project X" lookup in `projects.py`. |
| `building_projects` | `assigned_reviewer_id` | Ownership filter. |

---

## Migration policy

| State | Tool |
|---|---|
| Dev (SQLite) | `python seed_data.py` — destructive drop + recreate + seed |
| Dev (incremental) | Boot-time `Base.metadata.create_all` in `app/main.py` lifespan adds **missing tables**. The lifespan also runs a small in-place `PRAGMA table_info` + `ALTER TABLE` block to add the voice-annotation columns to pre-existing `annotations` rows. |
| Prod (planned) | Alembic. `backend/migrations/V001__init_schema.sql` is the raw-SQL snapshot of the v1.0.0 schema. Alembic auto-generation will replace it. |

Any model change today should:
1. Update `backend/app/models.py`.
2. Update `backend/app/schemas.py` if the field is exposed via the API.
3. Document in [CHANGELOG.md](../CHANGELOG.md) what data has to be rebuilt.
4. Once Alembic ships: run `alembic revision --autogenerate -m "<message>"`, review the diff, commit it.

`create_all` will **not** add new columns to existing tables — that's why the lifespan's `_migrate_annotations_for_voice` exists. Treat it as a temporary safety net, not a strategy.

---

## Soft delete

Not implemented. Today every `DELETE` (e.g. `DELETE /api/v1/annotations/{id}`) hard-deletes the row.

Planned approach: add a nullable `deleted_at` column on the four user-content tables — `annotations`, `compliance_items`, `drawing_sets`, `permit_packages`. Default queries get a `where deleted_at is null` filter via a SQLAlchemy `before_compile` event so callers don't have to remember. A `?include_deleted=true` query param will expose the soft-deleted set for admin review screens.

---

## Multi-tenancy roadmap

The system is **single-tenant** today — every authenticated user can see every project. The plan:

1. **Schema** — add `organization_id` (FK → `organizations.id`) on `users`, `building_projects`, `drawing_sets`, `drawings`, `compliance_reviews`, `compliance_items`, `annotations`, `permit_packages`. Backfill from the existing `users.organization` string.
2. **Identity** — embed `org_id` in the JWT claims. `auth/login` resolves it from the user row.
3. **Enforcement (app layer)** — every router dependency gets a `current_org_id` and filters queries by it. This lands first because it's framework-friendly.
4. **Enforcement (Postgres)** — once on Postgres, enable RLS:
   ```sql
   alter table building_projects enable row level security;
   create policy tenant_isolation on building_projects
     using (organization_id = current_setting('app.org_id')::int);
   ```
   The async engine sets `SET app.org_id = …` per connection from the JWT claim, giving defense-in-depth even if a router forgets the filter.
5. **Audit log** — an append-only `audit_events` table records every write op with `org_id`, `user_id`, `action`, `entity_type`, `entity_id`, `before`, `after`, `request_id`.

Tracked for v1.2.0 / v1.3.0 in [CHANGELOG.md](../CHANGELOG.md).
