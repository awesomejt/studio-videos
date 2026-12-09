"""Route tests for /videos + /videos/{id}/assets."""

from __future__ import annotations

import json

HEADERS = {"X-Organization": "default", "Content-Type": "application/json"}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def post_video(client, payload: dict) -> dict:
    resp = client.post("/videos/", data=json.dumps(payload), headers=HEADERS)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()


# ---------------------------------------------------------------------------
# Video list
# ---------------------------------------------------------------------------


def test_list_empty(client, default_org):
    resp = client.get("/videos/", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_list_org_scoped(client, app, default_org):
    """Videos from another org should not appear in the list."""
    from app.models import Organization, Video, db

    with app.app_context():
        other = Organization(key="other", display_name="Other")
        db.session.add(other)
        db.session.flush()
        db.session.add(Video(organization_id=other.id, title="Other Video", slug="other-video"))
        db.session.commit()

    resp = client.get("/videos/", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_list_filter_status(client, default_org):
    post_video(client, {"title": "Alpha", "status": "planning"})
    post_video(client, {"title": "Beta", "status": "scripting"})

    resp = client.get("/videos/?status=planning", headers=HEADERS)
    assert resp.status_code == 200
    data = resp.get_json()
    assert len(data) == 1
    assert data[0]["title"] == "Alpha"


def test_list_filter_platform(client, default_org):
    post_video(client, {"title": "YT", "target_platform": "youtube"})
    post_video(client, {"title": "Nebula", "target_platform": "nebula"})

    resp = client.get("/videos/?platform=nebula", headers=HEADERS)
    data = resp.get_json()
    assert len(data) == 1
    assert data[0]["title"] == "Nebula"


def test_list_search(client, default_org):
    post_video(client, {"title": "Python Basics"})
    post_video(client, {"title": "Go Routines"})

    resp = client.get("/videos/?q=python", headers=HEADERS)
    data = resp.get_json()
    assert len(data) == 1
    assert "Python" in data[0]["title"]


def test_list_invalid_status(client, default_org):
    resp = client.get("/videos/?status=bogus", headers=HEADERS)
    assert resp.status_code == 400


def test_list_filter_tag(client, default_org):
    post_video(client, {"title": "Tagged", "tags": ["python", "docker"]})
    post_video(client, {"title": "Untagged"})
    post_video(client, {"title": "Other Tag", "tags": ["golang"]})

    resp = client.get("/videos/?tag=python", headers=HEADERS)
    assert resp.status_code == 200
    data = resp.get_json()
    assert len(data) == 1
    assert data[0]["title"] == "Tagged"


# ---------------------------------------------------------------------------
# Video create
# ---------------------------------------------------------------------------


def test_create_basic(client, default_org):
    v = post_video(client, {"title": "My First Video"})
    assert v["title"] == "My First Video"
    assert v["slug"] == "my-first-video"
    assert v["id"] > 0


def test_create_slug_collision(client, default_org):
    v1 = post_video(client, {"title": "Hello World"})
    v2 = post_video(client, {"title": "Hello World"})
    assert v1["slug"] == "hello-world"
    assert v2["slug"] == "hello-world-1"


def test_create_missing_title(client, default_org):
    resp = client.post("/videos/", data=json.dumps({}), headers=HEADERS)
    assert resp.status_code == 400


def test_create_invalid_status(client, default_org):
    resp = client.post(
        "/videos/", data=json.dumps({"title": "X", "status": "bogus"}), headers=HEADERS
    )
    assert resp.status_code == 400


def test_create_invalid_video_type(client, default_org):
    resp = client.post(
        "/videos/", data=json.dumps({"title": "X", "video_type": "vlog"}), headers=HEADERS
    )
    assert resp.status_code == 400


def test_update_invalid_video_type(client, default_org):
    v = post_video(client, {"title": "Valid Video"})
    resp = client.put(
        f"/videos/{v['id']}", data=json.dumps({"video_type": "vlog"}), headers=HEADERS
    )
    assert resp.status_code == 400


def test_create_unknown_org(client):
    resp = client.post(
        "/videos/",
        data=json.dumps({"title": "X"}),
        headers={"X-Organization": "nonexistent", "Content-Type": "application/json"},
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Video detail
# ---------------------------------------------------------------------------


def test_get_video(client, default_org):
    created = post_video(client, {"title": "Detail Test"})
    resp = client.get(f"/videos/{created['id']}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.get_json()["id"] == created["id"]


def test_get_video_not_found(client, default_org):
    resp = client.get("/videos/9999", headers=HEADERS)
    assert resp.status_code == 404


def test_update_video(client, default_org):
    created = post_video(client, {"title": "Original"})
    resp = client.put(
        f"/videos/{created['id']}",
        data=json.dumps({"title": "Updated", "status": "scripting"}),
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["title"] == "Updated"
    assert data["slug"] == "updated"
    assert data["status"] == "scripting"


def test_update_title_slug_collision(client, default_org):
    """Renaming to an existing title should get a unique slug."""
    post_video(client, {"title": "Existing"})
    v2 = post_video(client, {"title": "Other"})

    resp = client.put(
        f"/videos/{v2['id']}",
        data=json.dumps({"title": "Existing"}),
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.get_json()["slug"] == "existing-1"


def test_update_invalid_status(client, default_org):
    created = post_video(client, {"title": "Stat Test"})
    resp = client.put(
        f"/videos/{created['id']}",
        data=json.dumps({"status": "bogus"}),
        headers=HEADERS,
    )
    assert resp.status_code == 400


def test_delete_video(client, default_org):
    created = post_video(client, {"title": "To Delete"})
    resp = client.delete(f"/videos/{created['id']}", headers=HEADERS)
    assert resp.status_code == 204

    resp = client.get(f"/videos/{created['id']}", headers=HEADERS)
    assert resp.status_code == 404


def test_delete_published_guard(client, default_org):
    created = post_video(client, {"title": "Published Video"})
    client.put(
        f"/videos/{created['id']}",
        data=json.dumps({"status": "published"}),
        headers=HEADERS,
    )
    resp = client.delete(f"/videos/{created['id']}", headers=HEADERS)
    assert resp.status_code == 409


# ---------------------------------------------------------------------------
# Archive
# ---------------------------------------------------------------------------


def test_archive_video(client, default_org):
    created = post_video(client, {"title": "Archive Me"})
    resp = client.post(f"/videos/{created['id']}/archive", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "archived"


def test_archive_not_found(client, default_org):
    resp = client.post("/videos/9999/archive", headers=HEADERS)
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Asset state
# ---------------------------------------------------------------------------


def test_asset_list_empty(client, default_org):
    v = post_video(client, {"title": "Asset Test"})
    resp = client.get(f"/videos/{v['id']}/assets", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_asset_upsert_create(client, default_org):
    v = post_video(client, {"title": "Asset Create"})
    resp = client.put(
        f"/videos/{v['id']}/assets/script",
        data=json.dumps({"state": "in_progress", "notes": "draft one"}),
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["asset_type"] == "script"
    assert data["state"] == "in_progress"
    assert data["notes"] == "draft one"


def test_asset_upsert_update(client, default_org):
    v = post_video(client, {"title": "Asset Update"})
    client.put(
        f"/videos/{v['id']}/assets/titles",
        data=json.dumps({"state": "not_started"}),
        headers=HEADERS,
    )
    resp = client.put(
        f"/videos/{v['id']}/assets/titles",
        data=json.dumps({"state": "done"}),
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.get_json()["state"] == "done"


def test_asset_notes_only_update(client, default_org):
    """PUT /videos/{id}/assets/{type} allows updating notes without supplying state."""
    v = post_video(client, {"title": "Asset Notes Only"})
    client.put(
        f"/videos/{v['id']}/assets/script",
        data=json.dumps({"state": "in_progress", "notes": "v1"}),
        headers=HEADERS,
    )
    resp = client.put(
        f"/videos/{v['id']}/assets/script",
        data=json.dumps({"notes": "v2 notes"}),
        headers=HEADERS,
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["state"] == "in_progress"
    assert body["notes"] == "v2 notes"

    # Empty body with neither state nor notes is rejected
    bad = client.put(
        f"/videos/{v['id']}/assets/script",
        data=json.dumps({}),
        headers=HEADERS,
    )
    assert bad.status_code == 400


def test_asset_list_populated(client, default_org):
    v = post_video(client, {"title": "Asset List"})
    for asset_type in ("script", "titles"):
        client.put(
            f"/videos/{v['id']}/assets/{asset_type}",
            data=json.dumps({"state": "not_started"}),
            headers=HEADERS,
        )
    resp = client.get(f"/videos/{v['id']}/assets", headers=HEADERS)
    assert resp.status_code == 200
    types = {a["asset_type"] for a in resp.get_json()}
    assert types == {"script", "titles"}


def test_asset_invalid_type(client, default_org):
    v = post_video(client, {"title": "Asset Invalid"})
    resp = client.put(
        f"/videos/{v['id']}/assets/bogus",
        data=json.dumps({"state": "done"}),
        headers=HEADERS,
    )
    assert resp.status_code == 400


def test_asset_invalid_state(client, default_org):
    v = post_video(client, {"title": "State Invalid"})
    resp = client.put(
        f"/videos/{v['id']}/assets/script",
        data=json.dumps({"state": "bogus_state"}),
        headers=HEADERS,
    )
    assert resp.status_code == 400


def test_asset_video_not_found(client, default_org):
    resp = client.get("/videos/9999/assets", headers=HEADERS)
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Snapshot
# ---------------------------------------------------------------------------


def test_snapshot_detail(client, default_org):
    v = post_video(client, {"title": "Snap Me", "youtube_video_id": "abc"})
    resp = client.get(f"/videos/{v['id']}/snapshot", headers=HEADERS)
    assert resp.status_code == 200
    snap = resp.get_json()
    assert snap["id"] == v["id"]
    assert snap["slug"] == "snap-me"
    assert snap["youtube_video_id"] == "abc"
    expected = {"id", "title", "slug", "youtube_video_id", "duration_seconds", "status"}
    assert set(snap.keys()) == expected


def test_snapshot_not_found(client, default_org):
    resp = client.get("/videos/9999/snapshot", headers=HEADERS)
    assert resp.status_code == 404


def test_bulk_snapshots(client, default_org):
    v1 = post_video(client, {"title": "Bulk A"})
    v2 = post_video(client, {"title": "Bulk B"})
    import json as _json
    resp = client.post(
        "/videos/snapshots",
        data=_json.dumps({"ids": [v1["id"], v2["id"], 99999]}),
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert len(data) == 2
    ids = {s["id"] for s in data}
    assert ids == {v1["id"], v2["id"]}


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------


def test_export_video(client, default_org):
    v = post_video(client, {"title": "Export Me"})
    client.put(
        f"/videos/{v['id']}/assets/script",
        data=json.dumps({"state": "in_progress"}),
        headers=HEADERS,
    )
    resp = client.get(f"/videos/{v['id']}/export", headers=HEADERS)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["id"] == v["id"]
    assert data["title"] == "Export Me"
    assert isinstance(data["assets"], list)
    assert data["assets"][0]["asset_type"] == "script"


def test_export_not_found(client, default_org):
    resp = client.get("/videos/9999/export", headers=HEADERS)
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Import
# ---------------------------------------------------------------------------


def test_import_creates(client, default_org):
    import json as _json
    resp = client.post(
        "/videos/import",
        data=_json.dumps([
            {"title": "Imported A", "slug": "imported-a"},
            {"title": "Imported B"},
        ]),
        headers=HEADERS,
    )
    assert resp.status_code == 200
    results = resp.get_json()
    assert len(results) == 2
    assert results[0]["action"] == "created"
    assert results[0]["slug"] == "imported-a"
    assert results[1]["action"] == "created"


def test_import_updates(client, default_org):
    import json as _json
    client.post(
        "/videos/import",
        data=_json.dumps([{"title": "Upsertable", "slug": "upsertable", "status": "planning"}]),
        headers=HEADERS,
    )
    resp = client.post(
        "/videos/import",
        data=_json.dumps([
            {"title": "Upsertable Updated", "slug": "upsertable", "status": "scripting"},
        ]),
        headers=HEADERS,
    )
    assert resp.status_code == 200
    results = resp.get_json()
    assert results[0]["action"] == "updated"

    # Verify the update took effect
    vid_id = results[0]["id"]
    get_resp = client.get(f"/videos/{vid_id}", headers=HEADERS)
    assert get_resp.get_json()["status"] == "scripting"


def test_import_preserves_migrated_from_id(client, default_org):
    import json as _json

    resp = client.post(
        "/videos/import",
        data=_json.dumps([
            {
                "title": "Migrated Video",
                "slug": "migrated-video",
                "extra": {"migrated_from_id": 1234},
            }
        ]),
        headers=HEADERS,
    )

    assert resp.status_code == 200
    vid_id = resp.get_json()[0]["id"]
    get_resp = client.get(f"/videos/{vid_id}", headers=HEADERS)
    assert get_resp.get_json()["extra"]["migrated_from_id"] == 1234


def test_import_not_array(client, default_org):
    import json as _json
    resp = client.post(
        "/videos/import",
        data=_json.dumps({"title": "Not an array"}),
        headers=HEADERS,
    )
    assert resp.status_code == 400


def test_import_missing_title(client, default_org):
    import json as _json
    resp = client.post(
        "/videos/import",
        data=_json.dumps([{"slug": "no-title"}]),
        headers=HEADERS,
    )
    assert resp.status_code == 400
