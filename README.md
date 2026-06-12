# studio-videos

API and database for managing **standalone videos** (YouTube-first): identity, production
lifecycle, asset progress, file-path scaffolding metadata, todos, and Todoist sync.

Part of the Creator Studio family. **This service is the system of record for video
facts** — studio-playlists references videos by ID and caches display snapshots; nothing
else stores video truth.

| | |
|---|---|
| Status | planned — first app to build (proves the per-app template) |
| Stack | Python 3.14, Flask + flask-restx, SQLAlchemy, Alembic, UV, pytest, Postgres 18 |
| API port | 5003 (dev) |
| Depends on | [studio-shared](../studio-shared/) → `studio-core` Python package |
| Consumed by | studio-cli, studio-web, studio-playlists (read API) |

## Documents

* [REQUIREMENTS.md](REQUIREMENTS.md) — what it must do
* [TECH-SPEC.md](TECH-SPEC.md) — schema, API surface, layout, testing
* [AGENTS.md](AGENTS.md) — workflow instructions for coding agents
* [TODO.md](TODO.md) — phased backlog
* [MEMORY.md](MEMORY.md) — seeded decisions and context
* [project.yaml](project.yaml) — machine-readable project metadata

## Deployment

`k8s/base` contains the app-owned Kubernetes base consumed by `studio-deploy`. The base
expects deploy-owned secrets named `studio-app-secrets` with `VIDEOS_DATABASE_URL`,
`VIDEOS_TODOIST_TEST_API_TOKEN`, and `VIDEOS_TODOIST_PROD_API_TOKEN`.

Validate the base with:

```bash
kubectl kustomize k8s/base
```

## Origin

Extracted from the `course-management` monorepo. The old system modeled videos as
`content_items` rows with `content_type='video'`; this app replaces that with a typed
schema (see TECH-SPEC). Reused subsystems (todos, audit, settings, Todoist, observability)
come from `studio-core`, not from copied monorepo files.
