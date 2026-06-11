# AGENTS.md — studio-videos

Instructions for coding agents working in this repository.

## What this repo is

Flask API + Postgres schema for standalone video management. **System of record for video
facts.** Part of the Creator Studio family — see `MEMORY.md` for sibling repos and
decisions, `TECH-SPEC.md` for schema/API, `TODO.md` for the backlog.

## Boundaries (do not violate)

- No playlist or course concepts in this repo. Playlist membership lives in
  studio-playlists; lessons live in studio-courses.
- No generic `content_type`/`parent_id` patterns — that is the monolith design this repo
  replaced. New entities get their own typed tables and FKs.
- The snapshot endpoints (`/videos/{id}/snapshot`, `/videos/snapshots`) are a published
  contract consumed by studio-playlists. Breaking changes require a version bump and a
  note in MEMORY.md.
- Todos, audit, settings, Todoist, health/metrics come from `studio-core` — never
  reimplement them here. If the library is missing something, change studio-shared first.

## Commands (container-first — host needs only Docker)

```bash
docker compose up --build                                   # api :5003, db :5435
docker compose exec -T api uv run pytest -q                 # unit/route tests
docker compose --profile test run --rm integration-tests    # HTTP-level tests
docker compose exec -T api uv run alembic upgrade head      # apply migrations
docker compose exec -T api uv run alembic revision --autogenerate -m "<msg>"
docker compose exec -T api uv run ruff check .
```

## Hard rules

1. **Every schema change is an Alembic migration.** Never edit applied migrations; never
   reintroduce an `init.sql`.
2. **Every route is org-scoped** (`X-Organization` / `?organization=`). A route without
   scoping is a bug, not a TODO.
3. **Every mutation records an audit event** via `studio_core.audit`.
4. Status/asset vocabulary comes from `studio_core.enums` — no locally defined literals.
5. Store relative paths only. Root-path resolution belongs to the CLI.
6. Regenerate `openapi.json` whenever routes/contracts change (CI fails on drift).
7. New/changed routes ship with pytest coverage in the same PR.

## Session workflow

- Start: read `MEMORY.md` and `TODO.md`.
- End: tick off TODO items you completed; append durable decisions to `MEMORY.md`
  (decision + why, dated). Keep both files truthful — they are the cross-session state.
- Commits: imperative subject, body explains why. Update `CHANGELOG.md` for user-visible
  changes.

## Definition of done

Code + migration + tests green in compose + openapi.json regenerated + TODO/MEMORY/CHANGELOG
updated.
