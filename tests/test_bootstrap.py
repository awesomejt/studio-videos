"""Smoke tests for the Phase 0 bootstrap — healthz + basic model creation."""

from __future__ import annotations

from app.models import Organization, Video, VideoAsset, db


def test_healthz_ok(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "ok"


def test_swagger_ui_reachable(client):
    resp = client.get("/")
    # flask-restx serves Swagger UI at the api prefix root
    assert resp.status_code in (200, 301, 302)


def test_org_model_creatable(app):
    with app.app_context():
        org = Organization(key="test-org", display_name="Test Org")
        db.session.add(org)
        db.session.commit()
        fetched = Organization.query.filter_by(key="test-org").first()
        assert fetched is not None
        assert fetched.display_name == "Test Org"


def test_video_model_creatable(app):
    with app.app_context():
        org = Organization(key="org-v", display_name="Org V")
        db.session.add(org)
        db.session.flush()

        video = Video(
            organization_id=org.id,
            title="How Alembic Works",
            slug="how-alembic-works",
        )
        db.session.add(video)
        db.session.commit()

        fetched = Video.query.filter_by(slug="how-alembic-works").first()
        assert fetched is not None
        assert fetched.status == "planning"


def test_video_asset_model_creatable(app):
    with app.app_context():
        org = Organization(key="org-a", display_name="Org A")
        db.session.add(org)
        db.session.flush()

        video = Video(organization_id=org.id, title="Asset Test", slug="asset-test")
        db.session.add(video)
        db.session.flush()

        asset = VideoAsset(video_id=video.id, asset_type="script", state="in_progress")
        db.session.add(asset)
        db.session.commit()

        fetched = VideoAsset.query.filter_by(video_id=video.id).first()
        assert fetched is not None
        assert fetched.asset_type == "script"
        assert fetched.state == "in_progress"
