"""Flask-restx model definitions for studio-videos."""

from __future__ import annotations

from flask_restx import fields


def register_models(ns):
    """Register API models on a Namespace and return them keyed by short name."""

    video_asset_model = ns.model(
        "VideoAsset",
        {
            "id": fields.Integer(readonly=True),
            "video_id": fields.Integer(readonly=True),
            "asset_type": fields.String,
            "state": fields.String,
            "notes": fields.String,
            "updated_at": fields.DateTime(readonly=True),
        },
    )

    video_model = ns.model(
        "Video",
        {
            "id": fields.Integer(readonly=True),
            "organization_id": fields.Integer(readonly=True),
            "title": fields.String(required=True),
            "short_name": fields.String,
            "slug": fields.String(readonly=True),
            "description": fields.String,
            "video_type": fields.String,
            "status": fields.String,
            "instructors": fields.Raw,
            "tags": fields.Raw,
            "target_platform": fields.String,
            "youtube_video_id": fields.String,
            "duration_seconds": fields.Integer,
            "relative_path": fields.String,
            "published_at": fields.DateTime,
            "extra": fields.Raw,
            "assets": fields.List(fields.Nested(video_asset_model), readonly=True),
            "created_at": fields.DateTime(readonly=True),
            "updated_at": fields.DateTime(readonly=True),
        },
    )

    video_create_model = ns.model(
        "VideoCreate",
        {
            "title": fields.String(required=True),
            "short_name": fields.String,
            "description": fields.String,
            "video_type": fields.String,
            "instructors": fields.Raw,
            "tags": fields.Raw,
            "target_platform": fields.String,
            "youtube_video_id": fields.String,
            "duration_seconds": fields.Integer,
            "relative_path": fields.String,
            "extra": fields.Raw,
        },
    )

    video_update_model = ns.model(
        "VideoUpdate",
        {
            "title": fields.String,
            "short_name": fields.String,
            "description": fields.String,
            "video_type": fields.String,
            "status": fields.String,
            "instructors": fields.Raw,
            "tags": fields.Raw,
            "target_platform": fields.String,
            "youtube_video_id": fields.String,
            "duration_seconds": fields.Integer,
            "relative_path": fields.String,
            "published_at": fields.DateTime,
            "extra": fields.Raw,
        },
    )

    asset_update_model = ns.model(
        "AssetUpdate",
        {
            "state": fields.String(required=True),
            "notes": fields.String,
        },
    )

    snapshot_model = ns.model(
        "VideoSnapshot",
        {
            "id": fields.Integer(readonly=True),
            "title": fields.String,
            "slug": fields.String,
            "youtube_video_id": fields.String,
            "duration_seconds": fields.Integer,
            "status": fields.String,
        },
    )

    video_import_model = ns.model(
        "VideoImport",
        {
            "title": fields.String(required=True),
            "slug": fields.String,
            "short_name": fields.String,
            "description": fields.String,
            "video_type": fields.String,
            "status": fields.String,
            "instructors": fields.Raw,
            "tags": fields.Raw,
            "target_platform": fields.String,
            "youtube_video_id": fields.String,
            "duration_seconds": fields.Integer,
            "relative_path": fields.String,
            "published_at": fields.DateTime,
            "extra": fields.Raw,
        },
    )

    return {
        "video": video_model,
        "video_create": video_create_model,
        "video_update": video_update_model,
        "video_asset": video_asset_model,
        "asset_update": asset_update_model,
        "snapshot": snapshot_model,
        "video_import": video_import_model,
    }
