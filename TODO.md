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
