"""Feature-flagged asset state ↔ Todoist task mapping for studio-videos.

Activated when TODOIST_ASSET_TASKS=true (default: false).

Mapping shape:
    Video       → Todoist Task     (within a project; via map-video-tasks endpoint)
    VideoAsset  → Todoist Subtask  (child of the video's task; applicable assets only)
"""

from __future__ import annotations

from flask import request
from flask_restx import Namespace, Resource

from .models import Organization, Video


def make_asset_todoist_ns(engine, *, path: str = "/integrations/todoist") -> Namespace:
    ns = Namespace(
        path.strip("/") + "-assets",
        description="Video asset state ↔ Todoist task mapping",
        path=path,
    )

    @ns.route("/map-video-tasks")
    class _MapVideoTasks(Resource):
        def post(self):
            """Map videos → Todoist Tasks within a project.

            Body:
                project_id   str       required — Todoist project ID to create tasks in
                organization str       org key (falls back to header/default)
                environment  str       "test" or "prod" (default: "test")
                dry_run      bool      default true
                video_ids    list[int] specific video IDs (default: all org videos)
            """
            data = request.get_json() or {}
            project_id = (data.get("project_id") or "").strip()
            if not project_id:
                ns.abort(400, "project_id is required")

            org_key = (data.get("organization") or "").strip()
            if not org_key:
                from studio_core.orgs import request_organization
                org_key = request_organization() or ""
            if not org_key:
                ns.abort(400, "organization is required")

            environment = (data.get("environment") or "test").strip()
            dry_run = bool(data.get("dry_run", True))
            video_ids = data.get("video_ids")

            org = Organization.query.filter_by(key=org_key).first()
            if not org:
                ns.abort(404, f"Organization '{org_key}' not found")

            q = Video.query.filter_by(organization_id=org.id)
            if video_ids:
                q = q.filter(Video.id.in_([int(v) for v in video_ids]))
            videos = q.order_by(Video.id).all()

            entities = [
                {
                    "entity_type": "video",
                    "entity_id": v.id,
                    "name": v.title,
                    "section_id": None,
                    "parent_id": None,
                }
                for v in videos
            ]
            report = engine.map_tasks(
                org_key,
                environment,
                project_id=project_id,
                entities=entities,
                dry_run=dry_run,
            )
            report["video_count"] = len(videos)
            return report, 200

    @ns.route("/map-asset-subtasks")
    class _MapAssetSubtasks(Resource):
        def post(self):
            """Map applicable video assets → Todoist subtasks of their video's task.

            Body:
                organization str       required — org key
                environment  str       "test" or "prod" (default: "test")
                dry_run      bool      default true
                video_ids    list[int] specific video IDs (default: all org videos)
            """
            data = request.get_json() or {}
            org_key = (data.get("organization") or "").strip()
            if not org_key:
                from studio_core.orgs import request_organization
                org_key = request_organization() or ""
            if not org_key:
                ns.abort(400, "organization is required")

            environment = (data.get("environment") or "test").strip()
            dry_run = bool(data.get("dry_run", True))
            video_ids = data.get("video_ids")

            org = Organization.query.filter_by(key=org_key).first()
            if not org:
                ns.abort(404, f"Organization '{org_key}' not found")

            q = Video.query.filter_by(organization_id=org.id)
            if video_ids:
                q = q.filter(Video.id.in_([int(v) for v in video_ids]))
            videos = q.order_by(Video.id).all()

            report: dict = {
                "organization": org_key,
                "environment": environment,
                "dry_run": dry_run,
                "videos": {},
            }

            for video in videos:
                video_task_id = engine.get_task_id(org_key, environment, "video", video.id)
                if not video_task_id:
                    report["videos"][str(video.id)] = {
                        "skipped": True,
                        "reason": "video has no Todoist task mapping — run map-video-tasks first",
                    }
                    continue

                applicable_assets = [a for a in video.assets if a.state != "not_applicable"]
                entities = [
                    {
                        "entity_type": "video_asset",
                        "entity_id": a.id,
                        "name": a.asset_type.replace("_", " ").title(),
                        "section_id": None,
                        "parent_id": video_task_id,
                    }
                    for a in applicable_assets
                ]

                if not entities:
                    report["videos"][str(video.id)] = {
                        "skipped": True,
                        "reason": "no applicable assets",
                    }
                    continue

                # Empty project_id: create_task omits it, and Todoist places the
                # subtask in the parent task's project via parent_id.
                result = engine.map_tasks(
                    org_key,
                    environment,
                    project_id="",
                    entities=entities,
                    dry_run=dry_run,
                )
                report["videos"][str(video.id)] = {
                    "video_title": video.title,
                    "parent_task_id": video_task_id,
                    "result": result,
                }

            return report, 200

    return ns
