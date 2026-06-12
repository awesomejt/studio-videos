# MEMORY — studio-videos

Durable context for agents and future sessions. Append decisions with dates; never rewrite
history. Read at session start (per AGENTS.md).

## Identity

- System of record for standalone video facts in the Creator Studio family.
- Siblings: studio-playlists (references our videos by ID + cached snapshot),
  studio-courses (independent — lessons are NOT video records here), studio-cli /
  studio-web (clients), studio-shared (`studio-core` lib), studio-deploy (homelab umbrella).
- Born 2026-06-11 from the `course-management` monorepo refactor; blueprint docs live in
  that repo's `refactor/` folder.

## Decisions

- **2026-06-11 — Typed schema over generic content table.** The monorepo's single
  `content_items` table (content_type discriminator + self-FK) pushed all integrity rules
  into app code. This repo uses real tables/FKs/enums; that decision is not revisited
  without a written reason here.
- **2026-06-11 — `video_assets` rows instead of `asset_progress` JSONB.** Queryable,
  typed, and maps 1:1 to future Todoist subtasks.
- **2026-06-11 — Snapshot endpoint is a versioned contract.** studio-playlists depends on
  `{id, title, slug, youtube_video_id, duration_seconds, status}`. Additive changes fine;
  removals/renames need coordination.
- **2026-06-11 — Shared behavior comes from studio-core, never copied in.** Todos, audit,
  settings, Todoist engine, observability.
- **2026-06-11 — Lessons are not videos.** A course lesson's production tracking lives in
  studio-courses. A future explicit "promote lesson to standalone video" workflow may
  create records here; until then no course coupling.

- **2026-06-12 — Full-suite review fixes (see ../REPORT.md).** Three blockers found and
  fixed: (1) migration 0001 used `sa.Enum(name=…, create_type=False)` which emits an
  empty `CREATE TYPE` on current SQLAlchemy — fresh Postgres migrations failed; now uses
  `postgresql.ENUM(values…, create_type=False)` like the sibling repos. (2) `tags` was
  `TEXT[]` in the migration but `db.JSON` on the model — every insert failed on Postgres;
  column is now JSONB (GIN index retained). (3) Dockerfile/compose/k8s ran the Flask dev
  server; all now run `alembic upgrade head && gunicorn` (gunicorn added to deps). Also:
  status/video_type now validated on create/update/import (400 instead of DB-level 500),
  the documented-but-missing `tag` filter on `GET /videos/` was implemented (in-Python
  over the JSON list), and the dead project_id lookup in routes_todoist_assets.py was
  removed. Verified live against postgres:18: fresh migrate + full endpoint smoke.

## Operator context

- Solo developer (Jason): Flask advanced, Python advanced, Go comfortable, React novice.
  Prefer boring Flask patterns over clever abstractions; container-first validation
  (host has Docker, not necessarily Python).
- Homelab k3s deployment; Todoist is the primary external integration (local-first
  push + scheduled pull, no public webhook).

## Implementation state

- **2026-06-11 — Phase 0 complete.** Scaffold, app factory (healthz/metrics/JSON logging),
  Alembic migrations 0001 (organizations/videos/video_assets + Postgres enums) and 0002
  (studio_core tables: todos/audit_events/settings/integration). 5 bootstrap tests pass.
  studio-core pinned by local path (`../studio-shared/python/studio-core`); switch to
  git tag when repos are pushed.
  `tags` column uses JSON in the ORM model (SQLite-compatible); migration uses TEXT[].
  studio_core factory functions register tables on a module-level `db` — `create_app()`
  must only be called once per process; test suite uses session-scoped app fixture.

- **2026-06-12 — Phase 1 complete.** Videos CRUD (`GET/POST /videos/`, `GET/PUT/DELETE
  /videos/{id}`, `POST /videos/{id}/archive`), asset state routes (`GET /videos/{id}/assets`,
  `PUT /videos/{id}/assets/{asset_type}`), audit events on all mutations.
  31 tests pass. Key notes: flask-restx models registered on Namespace via `ns.model()`
  (not on the outer Api); `status` must be passed explicitly in POST (model default="planning"
  but route also defaults to "planning"); `AssetType`/`AssetState` values from
  `studio_core.enums` used as frozensets for validation. Swagger openapi.json not yet committed.

- **2026-06-12 — Review cleanup.** Replaced the placeholder `openapi.json` with the
  generated Flask-RESTX Swagger document and added a drift test. Added import coverage
  proving `extra.migrated_from_id` is preserved for migration support. Offline suite:
  42 tests pass; ruff clean.
- **2026-06-12 — Todoist live check passed.** Using the test token from the parent
  `.env` (legacy `TODO_API_DEV_TOKEN` fallback), verified `/integrations/todoist/status`,
  `/connect`, dry-run `/sync`, live `/sync`, dry-run `/reconcile`, and remote task
  cleanup against Todoist API v1.
- **2026-06-12 — App-owned Kubernetes base added.** `k8s/base` now defines the
  `studio-videos` Deployment and ClusterIP Service for studio-deploy to compose by
  release tag. The Deployment keeps one replica because it runs Alembic before Flask on
  startup, uses `/healthz` readiness/liveness probes on port 5003, reads
  `VIDEOS_DATABASE_URL` and Todoist tokens from deploy-owned `studio-app-secrets`, and
  uses the future image location `ghcr.io/awesomejt/studio-videos:0.1.0`. Deploy overlay
  registration remains pending until a release tag exists to pin.
- **2026-06-12 — GitHub Actions CI added.** `.github/workflows/ci.yaml` checks out
  `studio-videos` and sibling `awesomejt/studio-shared` so the current local path pin
  (`../studio-shared/python/studio-core`) resolves in CI. The job installs UV, runs
  `uv sync --frozen`, `uv run ruff check .`, and `uv run pytest -q`; pytest includes
  the committed `openapi.json` drift test. Regenerated `openapi.json` to include the
  current shared Todoist `map-projects` route exposed by `studio-core`. A separate image
  publish workflow is still needed before release-tag deploy refs can consume
  `ghcr.io/awesomejt/studio-videos`.

## Gotchas / open questions

- Old data import: status `completed` maps to `published` here — confirm per row during
  migration (see refactor MIGRATION-PLAN.md).
- Postgres enums require explicit ALTER TYPE in migrations when vocabulary grows — keep
  in lockstep with `studio_core.enums` versions.
- The k8s base is buildable on its own, but deploy overlays should not reference it from
  a floating branch. Add the remote kustomize ref only after `studio-videos-v...` is
  tagged and pushed.
