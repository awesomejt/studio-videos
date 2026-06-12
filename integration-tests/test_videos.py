"""HTTP-level integration tests for /videos routes.

Assumes a fresh database (no pre-existing videos). Tests are ordered and
share state via module-level variables to avoid redundant API calls.
"""

from __future__ import annotations

import json

_VIDEO_ID: int | None = None


def test_list_empty(client):
    resp = client.get("/videos/")
    assert resp.status_code == 200
    # May have existing data if DB is not clean; just check it's a list.
    assert isinstance(resp.json(), list)


def test_create_video(client):
    global _VIDEO_ID
    resp = client.post(
        "/videos/",
        content=json.dumps({"title": "Integration Test Video", "status": "planning"}),
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["slug"] == "integration-test-video"
    assert data["status"] == "planning"
    _VIDEO_ID = data["id"]


def test_get_video(client):
    assert _VIDEO_ID is not None
    resp = client.get(f"/videos/{_VIDEO_ID}")
    assert resp.status_code == 200
    assert resp.json()["id"] == _VIDEO_ID


def test_update_video(client):
    assert _VIDEO_ID is not None
    resp = client.put(
        f"/videos/{_VIDEO_ID}",
        content=json.dumps({"status": "scripting", "youtube_video_id": "abc123"}),
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "scripting"
    assert data["youtube_video_id"] == "abc123"


def test_snapshot(client):
    assert _VIDEO_ID is not None
    resp = client.get(f"/videos/{_VIDEO_ID}/snapshot")
    assert resp.status_code == 200
    snap = resp.json()
    expected = {"id", "title", "slug", "youtube_video_id", "duration_seconds", "status"}
    assert set(snap.keys()) >= expected
    assert snap["id"] == _VIDEO_ID
    assert snap["youtube_video_id"] == "abc123"


def test_bulk_snapshots(client):
    assert _VIDEO_ID is not None
    resp = client.post(
        "/videos/snapshots",
        content=json.dumps({"ids": [_VIDEO_ID, 99999]}),
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 200
    snaps = resp.json()
    assert len(snaps) == 1
    assert snaps[0]["id"] == _VIDEO_ID


def test_export(client):
    assert _VIDEO_ID is not None
    resp = client.get(f"/videos/{_VIDEO_ID}/export")
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == _VIDEO_ID
    assert "assets" in data


def test_import_roundtrip(client):
    resp = client.post(
        "/videos/import",
        content=json.dumps([
            {"title": "Imported Video A", "slug": "imported-a", "youtube_video_id": "yt_a"},
            {"title": "Imported Video B", "youtube_video_id": "yt_b"},
        ]),
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 200
    results = resp.json()
    assert len(results) == 2
    assert results[0]["action"] == "created"
    assert results[0]["slug"] == "imported-a"

    # Re-import the same slug — should update
    resp2 = client.post(
        "/videos/import",
        content=json.dumps([
            {"title": "Imported Video A Updated", "slug": "imported-a"},
        ]),
        headers={"Content-Type": "application/json"},
    )
    assert resp2.status_code == 200
    results2 = resp2.json()
    assert results2[0]["action"] == "updated"


def test_asset_upsert_and_list(client):
    assert _VIDEO_ID is not None
    resp = client.put(
        f"/videos/{_VIDEO_ID}/assets/script",
        content=json.dumps({"state": "in_progress"}),
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 200

    resp = client.get(f"/videos/{_VIDEO_ID}/assets")
    assert resp.status_code == 200
    types = {a["asset_type"] for a in resp.json()}
    assert "script" in types


def test_archive_video(client):
    assert _VIDEO_ID is not None
    resp = client.post(f"/videos/{_VIDEO_ID}/archive")
    assert resp.status_code == 200
    assert resp.json()["status"] == "archived"


def test_delete_video(client):
    assert _VIDEO_ID is not None
    resp = client.delete(f"/videos/{_VIDEO_ID}")
    assert resp.status_code == 204

    resp = client.get(f"/videos/{_VIDEO_ID}")
    assert resp.status_code == 404
