-- DrawMark AI — V001 Initial Schema
-- PostgreSQL 14+

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ─── USERS ────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id               SERIAL PRIMARY KEY,
    email            VARCHAR(255) NOT NULL UNIQUE,
    hashed_password  VARCHAR(255) NOT NULL,
    full_name        VARCHAR(255) NOT NULL,
    role             VARCHAR(50)  NOT NULL DEFAULT 'reviewer',
    organization     VARCHAR(200),
    license_number   VARCHAR(100),
    is_active        BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_role  ON users(role);

-- ─── BUILDING PROJECTS ────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS building_projects (
    id                    SERIAL PRIMARY KEY,
    permit_number         VARCHAR(50)  NOT NULL UNIQUE,
    project_name          VARCHAR(255) NOT NULL,
    address               TEXT         NOT NULL,
    city                  VARCHAR(100) NOT NULL,
    state                 VARCHAR(2)   NOT NULL,
    zip_code              VARCHAR(10)  NOT NULL,
    building_type         VARCHAR(100) NOT NULL,
    occupancy_class       VARCHAR(50)  NOT NULL,
    construction_type     VARCHAR(20)  NOT NULL,
    total_area_sqft       FLOAT        NOT NULL DEFAULT 0.0,
    stories               INTEGER      NOT NULL DEFAULT 1,
    occupant_load         INTEGER      NOT NULL DEFAULT 0,
    sprinklered           BOOLEAN      NOT NULL DEFAULT FALSE,
    applicant_name        VARCHAR(255) NOT NULL,
    architect_of_record   VARCHAR(255),
    status                VARCHAR(50)  NOT NULL DEFAULT 'submitted',
    submitted_at          TIMESTAMP    NOT NULL DEFAULT NOW(),
    assigned_reviewer_id  INTEGER      REFERENCES users(id) ON DELETE SET NULL,
    ai_risk_score         FLOAT        NOT NULL DEFAULT 0.0,
    ai_complexity         VARCHAR(20)  NOT NULL DEFAULT 'standard'
);

CREATE INDEX IF NOT EXISTS idx_projects_permit   ON building_projects(permit_number);
CREATE INDEX IF NOT EXISTS idx_projects_status   ON building_projects(status);
CREATE INDEX IF NOT EXISTS idx_projects_city     ON building_projects(city);
CREATE INDEX IF NOT EXISTS idx_projects_reviewer ON building_projects(assigned_reviewer_id);

-- ─── DRAWING SETS ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS drawing_sets (
    id           SERIAL PRIMARY KEY,
    project_id   INTEGER      NOT NULL REFERENCES building_projects(id) ON DELETE CASCADE,
    set_name     VARCHAR(200) NOT NULL,
    version      VARCHAR(20)  NOT NULL DEFAULT '1.0',
    submitted_at TIMESTAMP    NOT NULL DEFAULT NOW(),
    status       VARCHAR(50)  NOT NULL DEFAULT 'pending_review'
);

CREATE INDEX IF NOT EXISTS idx_drawing_sets_project ON drawing_sets(project_id);

-- ─── DRAWINGS ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS drawings (
    id                   SERIAL PRIMARY KEY,
    drawing_set_id       INTEGER      NOT NULL REFERENCES drawing_sets(id) ON DELETE CASCADE,
    sheet_number         VARCHAR(50)  NOT NULL,
    sheet_title          VARCHAR(255) NOT NULL,
    discipline           VARCHAR(50)  NOT NULL,
    filename             VARCHAR(255) NOT NULL,
    file_size_kb         INTEGER      NOT NULL DEFAULT 0,
    scale                VARCHAR(50),
    ai_analyzed          BOOLEAN      NOT NULL DEFAULT FALSE,
    ai_elements_detected TEXT,
    uploaded_at          TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_drawings_set        ON drawings(drawing_set_id);
CREATE INDEX IF NOT EXISTS idx_drawings_discipline ON drawings(discipline);

-- ─── COMPLIANCE REVIEWS ───────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS compliance_reviews (
    id              SERIAL PRIMARY KEY,
    project_id      INTEGER      NOT NULL REFERENCES building_projects(id) ON DELETE CASCADE,
    reviewer_id     INTEGER      NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    review_type     VARCHAR(50)  NOT NULL,
    code_standards  VARCHAR(200) NOT NULL DEFAULT 'IBC2021,ADA2010,NFPA72,ASHRAE90.1',
    status          VARCHAR(50)  NOT NULL DEFAULT 'in_progress',
    overall_result  VARCHAR(50),
    ai_summary      TEXT,
    created_at      TIMESTAMP    NOT NULL DEFAULT NOW(),
    completed_at    TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_reviews_project  ON compliance_reviews(project_id);
CREATE INDEX IF NOT EXISTS idx_reviews_reviewer ON compliance_reviews(reviewer_id);
CREATE INDEX IF NOT EXISTS idx_reviews_status   ON compliance_reviews(status);

-- ─── COMPLIANCE ITEMS ─────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS compliance_items (
    id                   SERIAL PRIMARY KEY,
    review_id            INTEGER     NOT NULL REFERENCES compliance_reviews(id) ON DELETE CASCADE,
    code_standard        VARCHAR(50) NOT NULL,
    code_section         VARCHAR(50) NOT NULL,
    requirement          TEXT        NOT NULL,
    status               VARCHAR(50) NOT NULL,
    finding              TEXT,
    severity             VARCHAR(20) NOT NULL DEFAULT 'major',
    sheet_reference      VARCHAR(100),
    correction_required  TEXT,
    resolved             BOOLEAN     NOT NULL DEFAULT FALSE,
    resolved_at          TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_items_review   ON compliance_items(review_id);
CREATE INDEX IF NOT EXISTS idx_items_standard ON compliance_items(code_standard);
CREATE INDEX IF NOT EXISTS idx_items_severity ON compliance_items(severity);

-- ─── ANNOTATIONS ──────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS annotations (
    id                   SERIAL PRIMARY KEY,
    drawing_id           INTEGER      NOT NULL REFERENCES drawings(id) ON DELETE CASCADE,
    compliance_item_id   INTEGER      REFERENCES compliance_items(id) ON DELETE SET NULL,
    author_id            INTEGER      NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    annotation_type      VARCHAR(50)  NOT NULL,
    x_position           FLOAT        NOT NULL,
    y_position           FLOAT        NOT NULL,
    content              TEXT         NOT NULL,
    color                VARCHAR(20)  NOT NULL DEFAULT '#FF0000',
    resolved             BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at           TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_annotations_drawing ON annotations(drawing_id);
CREATE INDEX IF NOT EXISTS idx_annotations_author  ON annotations(author_id);

-- ─── PERMIT PACKAGES ──────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS permit_packages (
    id                       SERIAL PRIMARY KEY,
    project_id               INTEGER     NOT NULL REFERENCES building_projects(id) ON DELETE CASCADE,
    package_type             VARCHAR(50) NOT NULL,
    issued_at                TIMESTAMP,
    expires_at               VARCHAR(20),
    status                   VARCHAR(50) NOT NULL DEFAULT 'pending',
    conditions               TEXT,
    ai_generated_conditions  TEXT
);

CREATE INDEX IF NOT EXISTS idx_permits_project ON permit_packages(project_id);
CREATE INDEX IF NOT EXISTS idx_permits_status  ON permit_packages(status);
