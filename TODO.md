# studio-videos — TODO

## Phase 0 — Bootstrap
- [x] Scaffold repo: pyproject (uv), Dockerfile, compose.yaml (api :5003, pg :5435, test profile), ruff, .gitignore
- [x] Wire `studio-core` dependency (local path pin; git tag pin when repos pushed)
- [x] App factory with studio_core blueprints: healthz, metrics, JSON logging
- [x] Alembic init + migration 0001: organizations, videos, video_assets, Postgres enums
- [x] studio_core factories: todos, audit_events, settings, integration_* tables (migration 0002)
- [x] GitHub Actions CI (lint + test + openapi drift)

## Phase 1 — Core API
- [x] Organizations: model + seed `default` org + resolution helper
- [x] Videos CRUD with filters (status, tag, platform, q) + slug generation + org scoping
- [x] Archive flow (soft archive; deletion guard for published)
- [x] Asset endpoints (`GET /videos/{id}/assets`, `PUT .../assets/{asset_type}`)
- [x] Audit events on all mutations; pytest coverage per route
- [x] Swagger + committed openapi.json + drift test

## Phase 2 — Interop
- [x] Snapshot endpoints (`GET /videos/{id}/snapshot`, `POST /videos/snapshots`) — contract test fixture published for studio-playlists
- [x] Export (`GET /videos/{id}/export`) and idempotent bulk import (`POST /videos/import`, upsert on org+slug)
- [x] Todos subsystem mounted (FK: videos) + tests
- [x] Integration-tests container (HTTP-level, test profile)

## Phase 3 — Todoist
- [x] Mount studio_core todoist routes + scheduler (env-driven)
- [x] Mapping: video → Todoist task, video todos → tasks (via TodoSource/TodoProxy bridge)
- [x] Manual connect/sync/reconcile verified against test account
- [x] Asset states ↔ Todoist subtasks: feature-flagged (TODOIST_ASSET_TASKS=true); POST /integrations/todoist/map-video-tasks maps videos→tasks; POST /integrations/todoist/map-asset-subtasks maps applicable assets→subtasks; 7 tests

## Phase 4 — Production
- [x] App-owned k8s base (Deployment + Service, `/healthz` probes, deploy-owned secrets)
- [x] Register k8s base in studio-deploy test/prod overlays — vendored at studio-videos-v0.1.0 (see studio-deploy k8s/apps/)
- [x] Image build/publish workflow: .github/workflows/release.yaml; triggers on studio-videos-v* tags; pushes ghcr.io/awesomejt/studio-videos:{version}
- [x] Data migration support: accept `extra.migrated_from_id` on import (see refactor MIGRATION-PLAN.md)
- [ ] YouTube Data API metadata pull (stretch)

## Review follow-ups (2026-06-12, see ../REPORT.md)
- [x] Fix migration 0001: postgresql.ENUM with values (fresh-PG migrate was broken)
- [x] Fix tags column: JSONB (was TEXT[] vs db.JSON model — all PG inserts failed)
- [x] Serve via gunicorn + migrate-on-boot in Dockerfile/compose/k8s (was flask dev server)
- [x] Validate status/video_type on create/update/import (was DB-level 500)
- [x] Implement documented `tag` filter on GET /videos/
- [x] migration 0003: unique constraint on integration_mappings (2026-06-12)
- [ ] Allow notes-only updates on PUT /videos/{id}/assets/{type} (state currently required)
- [ ] Run integration-tests profile (PG-backed) in CI — would have caught the migration bugs

## Review follow-ups (2026-07-12, see ../REPORT.md)
- [ ] Lint: F401 (BytesIO) + F841 ×2 (video_id) in tests/test_todoist_assets.py — `ruff check` currently fails; all auto-fixable
- [ ] Pagination on GET /videos/ (limit/offset + X-Total-Count) — web list pages will need it
- [ ] Adopt shared unique_slug helper from studio-core once it exists (Q2; drop local _slugify/_unique_slug)
- [ ] YouTube Data API metadata pull (promoted from stretch — see REPORT.md §3.1): auto-fill duration_seconds/published_at/visibility from youtube_video_id; public metadata needs API key only
- [ ] Consider `target_publish_at` column + readiness check endpoint (REPORT.md §3.2–3.3) — coordinate shape with playlists/courses
