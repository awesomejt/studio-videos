# studio-videos — TODO

## Phase 0 — Bootstrap
- [ ] Scaffold repo: pyproject (uv), Dockerfile, docker-compose.yaml (api :5003, pg :5435, test profile), ruff, .gitignore, GitHub Actions (lint + test + openapi drift)
- [ ] Wire `studio-core` dependency (git tag pin)
- [ ] App factory with studio_core blueprints: healthz, metrics, JSON logging
- [ ] Alembic init + migration 0001: organizations, videos, video_assets, enums
- [ ] studio_core factories: todos, audit_events, settings, integration_* tables (migration 0002)

## Phase 1 — Core API
- [ ] Organizations: model + seed `default` org + resolution helper
- [ ] Videos CRUD with filters (status, tag, platform, q) + slug generation + org scoping
- [ ] Archive flow (soft archive; deletion guard for published)
- [ ] Asset endpoints (`GET /videos/{id}/assets`, `PUT .../assets/{asset_type}`)
- [ ] Audit events on all mutations; pytest coverage per route
- [ ] Swagger + committed openapi.json

## Phase 2 — Interop
- [ ] Snapshot endpoints (`GET /videos/{id}/snapshot`, `POST /videos/snapshots`) — contract test fixture published for studio-playlists
- [ ] Export (`GET /videos/{id}/export`) and idempotent bulk import (`POST /videos/import`, upsert on org+slug)
- [ ] Todos subsystem mounted (FK: videos) + tests
- [ ] Integration-tests container (HTTP-level, test profile)

## Phase 3 — Todoist
- [ ] Mount studio_core todoist routes + scheduler (env-driven)
- [ ] Mapping: video → Todoist task, video todos → tasks
- [ ] Reconcile loop verified against test account
- [ ] (later) asset states ↔ subtasks

## Phase 4 — Production
- [ ] k8s base + test/prod overlays (probe /healthz), registered in studio-deploy
- [ ] Data migration support: accept `extra.migrated_from_id` on import (see refactor MIGRATION-PLAN.md)
- [ ] YouTube Data API metadata pull (stretch)
