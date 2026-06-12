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
