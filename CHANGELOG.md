# Changelog

## Unreleased

- R8: all `db.DateTime` columns converted to `db.DateTime(timezone=True)`; migration 0004 converts to `TIMESTAMPTZ` on Postgres.
- R9: gunicorn `-w 1` made explicit in Dockerfile with a comment about the scheduler worker constraint.
- R6: added unique constraint on `integration_mappings` (org, provider, connection, entity); migration 0003.
- R4: `videos_client` (`studio-playlists`) now raises `VideosServiceError` on transport errors; routes return 502.
- S3: `/healthz` no longer leaks DB exception strings; Todoist 502 responses return generic messages.
- Q4: replaced local `_is_truthy` with shared `studio_core.config.to_bool`.

## v0.1.0

- Added Docker Compose dev stack and isolated integration-test profile.
- Added HTTP-level integration smoke tests for health, video CRUD, tags, assets, export, snapshots, and import.
- Fixed Postgres migration 0001: enum types now use `postgresql.ENUM` correctly; `tags` column changed from `TEXT[]` to `JSONB`.
- Replaced `flask run` dev server with `gunicorn`; added `alembic upgrade head` on container boot.
- Implemented `GET /videos/?tag=` filter (was documented but not coded).
- Added release workflow to build and push `ghcr.io/awesomejt/studio-videos` on tag.
