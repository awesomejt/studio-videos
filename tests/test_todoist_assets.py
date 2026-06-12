"""Tests for the feature-flagged video asset ↔ Todoist task mapping."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.models import Organization, Video, VideoAsset
from app.models import db as videos_db
from app.routes_todoist_assets import make_asset_todoist_ns
from flask import Flask
from flask_restx import Api

# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------


def _make_app(engine=None):
    if engine is None:
        engine = MagicMock()
        engine.get_task_id.return_value = None
        engine.map_tasks.return_value = {"created": 0, "skipped": 0, "details": [], "dry_run": True}

    flask_app = Flask(f"test_assets_{id(engine)}")
    flask_app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    flask_app.config["TESTING"] = True
    videos_db.init_app(flask_app)

    api = Api(flask_app)
    api.add_namespace(make_asset_todoist_ns(engine))

    with flask_app.app_context():
        videos_db.create_all()

    return flask_app


def _seed(app):
    with app.app_context():
        org = Organization(key="my-org", display_name="My Org")
        videos_db.session.add(org)
        videos_db.session.flush()

        video = Video(
            organization_id=org.id,
            title="My Video",
            slug="my-video",
            status="planning",
        )
        videos_db.session.add(video)
        videos_db.session.flush()

        # 2 applicable + 1 not_applicable
        for asset_type, state in (
            ("script", "not_started"),
            ("audio_recording", "in_progress"),
            ("captions", "not_applicable"),
        ):
            videos_db.session.add(
                VideoAsset(video_id=video.id, asset_type=asset_type, state=state)
            )
        videos_db.session.commit()
        return org.id, video.id


# ------------------------------------------------------------------
# Flag off (uses conftest session app)
# ------------------------------------------------------------------


def test_map_video_tasks_not_registered_when_flag_off(client):
    resp = client.post(
        "/integrations/todoist/map-video-tasks",
        json={"project_id": "p1", "organization": "default"},
    )
    assert resp.status_code == 404


def test_map_asset_subtasks_not_registered_when_flag_off(client):
    resp = client.post(
        "/integrations/todoist/map-asset-subtasks",
        json={"organization": "default"},
    )
    assert resp.status_code == 404


# ------------------------------------------------------------------
# map-video-tasks validation
# ------------------------------------------------------------------


def test_map_video_tasks_requires_project_id():
    app = _make_app()
    resp = app.test_client().post(
        "/integrations/todoist/map-video-tasks", json={"organization": "o"}
    )
    assert resp.status_code == 400


def test_map_video_tasks_unknown_org_404():
    engine = MagicMock()
    engine.map_tasks.return_value = {
        "created": 0, "skipped": 0, "details": [], "dry_run": True, "project_id": "p",
    }

    app = _make_app(engine=engine)
    _seed(app)

    resp = app.test_client().post(
        "/integrations/todoist/map-video-tasks",
        json={"project_id": "p1", "organization": "no-such-org"},
    )
    assert resp.status_code == 404


def test_map_video_tasks_dry_run():
    def _map_tasks(org, env, *, project_id, entities, dry_run):
        return {
            "organization": org, "environment": env, "dry_run": dry_run,
            "project_id": project_id,
            "created": len(entities), "skipped": 0, "details": [],
        }

    engine = MagicMock()
    engine.map_tasks.side_effect = _map_tasks

    app = _make_app(engine=engine)
    _, video_id = _seed(app)

    resp = app.test_client().post(
        "/integrations/todoist/map-video-tasks",
        json={"project_id": "proj-1", "organization": "my-org", "dry_run": True},
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["dry_run"] is True
    assert body["created"] == 1  # one video
    assert body["video_count"] == 1


# ------------------------------------------------------------------
# map-asset-subtasks
# ------------------------------------------------------------------


def test_map_asset_subtasks_skips_video_without_task_mapping():
    engine = MagicMock()
    engine.get_task_id.return_value = None  # no task mapped

    app = _make_app(engine=engine)
    _, video_id = _seed(app)

    resp = app.test_client().post(
        "/integrations/todoist/map-asset-subtasks",
        json={"organization": "my-org", "dry_run": True},
    )
    assert resp.status_code == 200
    body = resp.get_json()
    vid_entry = body["videos"][str(video_id)]
    assert vid_entry["skipped"] is True
    assert "map-video-tasks" in vid_entry["reason"]


def test_map_asset_subtasks_maps_applicable_assets_only():
    def _map_tasks(org, env, *, project_id, entities, dry_run):
        return {
            "organization": org, "environment": env, "dry_run": dry_run,
            "project_id": project_id,
            "created": len(entities), "skipped": 0, "details": [],
        }

    engine = MagicMock()
    engine.get_task_id.return_value = "task-123"
    engine.map_tasks.side_effect = _map_tasks
    engine.Connection.query.filter_by.return_value.first.return_value = None

    app = _make_app(engine=engine)
    _, video_id = _seed(app)

    resp = app.test_client().post(
        "/integrations/todoist/map-asset-subtasks",
        json={"organization": "my-org", "dry_run": True},
    )
    assert resp.status_code == 200
    body = resp.get_json()
    vid_entry = body["videos"][str(video_id)]
    assert "result" in vid_entry
    # 2 applicable assets (script + audio_recording); captions is not_applicable
    assert vid_entry["result"]["created"] == 2
