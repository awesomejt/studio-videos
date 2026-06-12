# studio-videos — Technical Specification

## Stack

Python 3.14 · Flask + flask-restx (Swagger) · SQLAlchemy 2.x · Alembic · UV · pytest ·
PostgreSQL 18. Shared subsystems from `studio-core`
(`pip install "studio-core @ git+https://github.com/<owner>/studio-shared@python-core-vX.Y.Z#subdirectory=python/studio-core"`).

## Repository layout

```
studio-videos/
  app/
    __init__.py          # app factory; registers studio_core blueprints (health, todos,
                         # audit, settings, todoist) + domain namespaces
    models.py            # Organization, Video, VideoAsset (+ studio_core mixins for
                         # todos/audit/integration tables)
    routes_videos.py
    routes_assets.py
    routes_snapshots.py  # sibling-facing read API
    contracts.py         # flask-restx models
    config.py
  migrations/            # alembic
  tests/                 # pytest, route-level
  integration-tests/     # HTTP-level, compose `test` profile
  compose.yaml           # api :5003 + postgres :5435 + test profile
  k8s/base/              # app-owned Kubernetes base, composed by studio-deploy
  pyproject.toml         # uv-managed
  openapi.json           # committed, regenerated in CI
```

## Database schema

```sql
CREATE TABLE organizations (
    id           SERIAL PRIMARY KEY,
    key          VARCHAR(100) NOT NULL UNIQUE,        -- slug, shared by convention across apps
    display_name VARCHAR(255) NOT NULL,
    settings     JSONB NOT NULL DEFAULT '{}',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TYPE video_status AS ENUM
    ('planning','scripting','recording','editing','publishing','captioning','published','archived');
CREATE TYPE video_type AS ENUM ('presentation','screen','talking_head','short','other');

CREATE TABLE videos (
    id               SERIAL PRIMARY KEY,
    organization_id  INTEGER NOT NULL REFERENCES organizations(id),
    title            VARCHAR(255) NOT NULL,
    short_name       VARCHAR(100),
    slug             VARCHAR(255) NOT NULL,
    description      TEXT,
    video_type       video_type NOT NULL DEFAULT 'other',
    status           video_status NOT NULL DEFAULT 'planning',
    instructors      JSONB NOT NULL DEFAULT '[]',     -- [{name, email}] — shared shape
    tags             TEXT[] NOT NULL DEFAULT '{}',
    target_platform  VARCHAR(50) NOT NULL DEFAULT 'youtube',
    youtube_video_id VARCHAR(20),
    duration_seconds INTEGER,
    relative_path    TEXT,                            -- e.g. videos/<slug>; CLI resolves root
    published_at     TIMESTAMPTZ,
    extra            JSONB NOT NULL DEFAULT '{}',     -- escape hatch; promote keys when stable
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (organization_id, slug)
);
CREATE INDEX idx_videos_org_status ON videos(organization_id, status);
CREATE INDEX idx_videos_tags ON videos USING GIN (tags);

-- Vocabulary mirrors studio_core.enums; values are the canonical shared set.
CREATE TYPE asset_type AS ENUM
    ('outline','script','audio_recording','audio_editing','video_recording',
     'video_editing','illustrations','titles','captions');
CREATE TYPE asset_state AS ENUM
    ('not_applicable','not_started','in_progress','blocked','done');

CREATE TABLE video_assets (
    id         SERIAL PRIMARY KEY,
    video_id   INTEGER NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
    asset_type asset_type NOT NULL,
    state      asset_state NOT NULL DEFAULT 'not_started',
    notes      TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (video_id, asset_type)
);

-- todos, audit_events, settings, integration_connections/mappings/sync_state:
-- created from studio_core model factories; todos FK target is videos(id).
```

Design notes vs the monorepo:
* No `parent_id`, no `content_type` — a video is a video. Hierarchy bugs (video parenting
  a course) become unrepresentable.
* `asset_progress` JSONB → `video_assets` rows: typed, queryable ("all videos with
  captions blocked"), and maps 1:1 to Todoist subtasks later.
* Old `metadata` JSONB keys promoted to typed columns; `extra` retains the escape hatch.

## API surface

All routes org-scoped (`X-Organization` header, `?organization=` fallback).

| Method & path | Purpose |
|---|---|
| `GET/POST /videos/` | list (filters: status, tag, platform, q) / create |
| `GET/PUT/DELETE /videos/{id}` | read / update / delete (archived-published guard) |
| `POST /videos/{id}/archive` | soft archive |
| `GET /videos/{id}/assets` · `PUT /videos/{id}/assets/{asset_type}` | asset progress |
| `GET /videos/{id}/export` · `POST /videos/import` | tree export / idempotent bulk import |
| `GET /videos/{id}/snapshot` · `POST /videos/snapshots` | sibling read API (playlists) |
| `GET/POST/PUT/DELETE /todos/…` | studio_core todos (FK: video) |
| `GET /audit/…` | studio_core audit |
| `GET/PUT /settings/…` | studio_core settings |
| `POST /integrations/todoist/{connect,disconnect,sync}` · `GET /integrations/todoist/status` | studio_core todoist |
| `GET /healthz` · `GET /metrics` | studio_core observability |

Snapshot payload (contract with studio-playlists — version carefully):

```json
{ "id": 42, "title": "Why Git Matters", "slug": "why-git-matters",
  "youtube_video_id": "dQw4w9WgXcQ", "duration_seconds": 754, "status": "published" }
```

## Testing

* pytest per route module (sqlite-compatible models or pg test container — prefer pg via
  compose to keep enum parity).
* `docker compose --profile test run --rm integration-tests` — HTTP-level, isolated
  db-test/api-test services (pattern carried from the monorepo).
* CI (GitHub Actions): lint (ruff), tests, openapi.json drift check, image build.

## Kubernetes

The app-owned base is intentionally environment-neutral. `studio-deploy` owns namespaces,
ingress, Postgres, and secret generation, then references this base by immutable release
tag. The base exposes a ClusterIP Service on port 5003, uses `/healthz` readiness and
liveness probes, reads `DATABASE_URL` from `studio-app-secrets/VIDEOS_DATABASE_URL`, and
runs Alembic before starting Flask.

## Configuration (env)

`DATABASE_URL`, `TODOIST_SYNC_ENV`, `TODOIST_TEST_API_TOKEN`, `TODOIST_PROD_API_TOKEN`,
`TODOIST_RECONCILE_ENABLED|DRY_RUN|INTERVAL_SECONDS` — same contract as the monorepo.
