# studio-videos — Requirements

## Purpose

Manage standalone videos (YouTube-first) from planning through publishing: one place that
knows every video's identity, production state, asset progress, and where its working
files live.

## Functional requirements

### Video management
- CRUD videos with typed metadata: title, short name, slug, description, video type
  (presentation, screen, talking-head, short), instructors, tags, target platform
  (default YouTube), YouTube video ID, duration, publish date.
- List/filter by organization, status, tag, platform; search by title.
- Production lifecycle per video: `planning → scripting → recording → editing →
  publishing → captioning → published`, plus `archived`. Not all stages are mandatory.
- Asset progress per video using the shared vocabulary (outline, script, audio
  recording/editing, video recording/editing, illustrations, titles, captions), each
  `not_applicable | not_started | in_progress | blocked | done`.
- Soft archive instead of hard delete for published videos (hard delete allowed while
  unpublished).

### Organization scoping
- Every video belongs to exactly one organization; all reads/writes are org-scoped.
- Organizations are first-class (key, display name, default settings).

### Paths
- Store a relative working path per video (e.g. `videos/why-git-matters`); never absolute
  paths. The CLI resolves against a local root.

### Todos
- Simple todo list per video (title + done), via the shared todo subsystem.

### Audit
- Every mutation produces an org-scoped audit event with before/after snapshots and
  optional actor.

### Import / export
- Tree export of one or all videos as JSON (API) → YAML/CSV shaping done by the CLI.
- Bulk import endpoint accepting a list of videos, idempotent on `(organization, slug)`.

### Todoist integration
- Per the existing local-first model: video ↔ Todoist project or task (config),
  video todos ↔ tasks, asset progress ↔ subtasks (later phase).
- Push on change + scheduled pull reconciliation; no inbound webhook required for v1.

### Read API for siblings
- Lightweight lookup endpoints used by studio-playlists:
  `GET /videos/{id}/snapshot` and batch `POST /videos/snapshots` returning
  `{id, title, youtube_video_id, duration_seconds, status}`.

## Non-functional
- `/healthz`, `/metrics` (Prometheus), JSON stdout logs (12-factor).
- Alembic migrations from the first table.
- Unit tests (pytest) per route; HTTP-level integration tests in a compose `test` profile.
- Swagger UI + committed `openapi.json`.

## Out of scope
- Storing video files (paths only — unchanged from the monorepo policy).
- Playlist membership (owned by studio-playlists).
- Course lesson videos (owned by studio-courses; see RECOMMENDATIONS.md §3 in the
  refactor root — a "promote lesson to standalone video" workflow may arrive later).
- YouTube Data API sync (future phase; schema reserves the fields).
