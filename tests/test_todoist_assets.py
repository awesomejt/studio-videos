"""Tests for the feature-flagged video asset ↔ Todoist task mapping.

T4: real engine (stubbed HTTP client) exercises engine→DB→client contract.
"""

from __future__ import annotations

import json
from io import BytesIO
from unittest.mock import MagicMock, patch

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


# ------------------------------------------------------------------
# T4: Real TodoistEngine integration (stubbed HTTP client)
# ------------------------------------------------------------------


def _model_by_table(db, table_name):
    for mapper in db.Model.registry.mappers:
        if mapper.persist_selectable.name == table_name:
            return mapper.class_
    return None


def _make_real_engine_app():
    from studio_core.todoist.engine import TodoistEngine

    Connection = _model_by_table(videos_db, "integration_connections")
    Mapping = _model_by_table(videos_db, "integration_mappings")
    SyncState = _model_by_table(videos_db, "integration_sync_state")

    engine = TodoistEngine(
        videos_db,
        Connection,
        Mapping,
        SyncState,
        todo_source=MagicMock(),
        get_env_token=lambda env: "fake-api-token" if env == "test" else "",
    )

    flask_app = Flask(f"test_real_engine_v_{id(engine)}")
    flask_app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    flask_app.config["TESTING"] = True
    videos_db.init_app(flask_app)

    from flask_restx import Api
    api = Api(flask_app)
    api.add_namespace(make_asset_todoist_ns(engine))

    with flask_app.app_context():
        videos_db.create_all()

    return flask_app, engine, Connection, Mapping


def _seed_for_engine(app, Connection):
    with app.app_context():
        org = Organization(key="v-eng-org", display_name="V Eng Org")
        videos_db.session.add(org)
        videos_db.session.flush()

        video = Video(
            organization_id=org.id, title="Engine Video",
            slug="engine-video", status="planning",
        )
        videos_db.session.add(video)
        videos_db.session.flush()

        for asset_type, state in (
            ("script", "not_started"),
            ("audio_recording", "in_progress"),
            ("captions", "not_applicable"),
        ):
            videos_db.session.add(
                VideoAsset(video_id=video.id, asset_type=asset_type, state=state)
            )

        conn = Connection(organization="v-eng-org", environment="test", is_active=True)
        videos_db.session.add(conn)
        videos_db.session.commit()

        return video.id


class _FakeResp:
    def __init__(self, data): self._raw = json.dumps(data).encode()
    def getcode(self): return 200
    def read(self): return self._raw
    def __enter__(self): return self
    def __exit__(self, *a): pass


def test_real_engine_map_video_tasks_dry_run():
    """Real engine returns 'would_create' for unmapped video."""
    app, _engine, Connection, Mapping = _make_real_engine_app()
    video_id = _seed_for_engine(app, Connection)

    resp = app.test_client().post(
        "/integrations/todoist/map-video-tasks",
        json={"project_id": "proj-v-123", "organization": "v-eng-org", "dry_run": True},
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["dry_run"] is True
    assert body["created"] == 1
    assert body["details"][0]["action"] == "would_create"
    assert body["video_count"] == 1


def test_real_engine_map_video_tasks_skips_already_mapped():
    """Real engine skips video with existing task Mapping."""
    app, _engine, Connection, Mapping = _make_real_engine_app()
    video_id = _seed_for_engine(app, Connection)

    with app.app_context():
        conn = Connection.query.filter_by(organization="v-eng-org").first()
        videos_db.session.add(Mapping(
            organization="v-eng-org", provider="todoist", connection_id=conn.id,
            local_entity_type="video", local_entity_id=video_id,
            remote_entity_type="task", remote_entity_id="task-existing",
        ))
        videos_db.session.commit()

    resp = app.test_client().post(
        "/integrations/todoist/map-video-tasks",
        json={"project_id": "proj-v-123", "organization": "v-eng-org", "dry_run": True},
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["skipped"] == 1
    assert body["created"] == 0


def test_real_engine_map_video_tasks_non_dry_run_creates_mapping():
    """Real engine calls client and persists a Mapping row when dry_run=False."""
    app, _engine, Connection, Mapping = _make_real_engine_app()
    video_id = _seed_for_engine(app, Connection)

    call_log = []

    def _fake_urlopen(req, **kwargs):
        call_log.append(req.full_url)
        return _FakeResp({"id": f"remote-task-{len(call_log)}"})

    with patch("studio_core.todoist.client.request.urlopen", side_effect=_fake_urlopen):
        resp = app.test_client().post(
            "/integrations/todoist/map-video-tasks",
            json={"project_id": "proj-v-123", "organization": "v-eng-org", "dry_run": False},
        )

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["created"] == 1
    assert len(call_log) >= 1

    with app.app_context():
        conn = Connection.query.filter_by(organization="v-eng-org").first()
        task_map = Mapping.query.filter_by(
            connection_id=conn.id, local_entity_type="video", remote_entity_type="task",
        ).first()
        assert task_map is not None
        assert task_map.remote_entity_id.startswith("remote-task-")
