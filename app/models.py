"""Domain models for studio-videos.

All tables are created from this module's declarations. studio_core factories
are called in create_app() and registered on the same `db` instance.
"""

from __future__ import annotations

from datetime import UTC, datetime

import sqlalchemy as sa
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# ------------------------------------------------------------------
# Organization (also declared by studio_core.orgs.make_organization_model —
# we declare it here so alembic autogenerate sees it without importing core)
# ------------------------------------------------------------------


class Organization(db.Model):
    __tablename__ = "organizations"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), nullable=False, unique=True)
    display_name = db.Column(db.String(255), nullable=False)
    settings = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(UTC))
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    videos = db.relationship("Video", back_populates="organization", lazy="dynamic")


# ------------------------------------------------------------------
# Video
# ------------------------------------------------------------------

# SA Enum types that mirror the Postgres enums in migration 0001.
# These must match the migration exactly.
_video_status = sa.Enum(
    "planning",
    "scripting",
    "recording",
    "editing",
    "publishing",
    "captioning",
    "published",
    "archived",
    name="video_status",
    create_type=False,  # created by migration
)

_video_type = sa.Enum(
    "presentation",
    "screen",
    "talking_head",
    "short",
    "other",
    name="video_type",
    create_type=False,
)


class Video(db.Model):
    __tablename__ = "videos"

    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(
        db.Integer, db.ForeignKey("organizations.id"), nullable=False, index=True
    )
    title = db.Column(db.String(255), nullable=False)
    short_name = db.Column(db.String(100))
    slug = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    video_type = db.Column(_video_type, nullable=False, default="other")
    status = db.Column(_video_status, nullable=False, default="planning")
    instructors = db.Column(db.JSON, nullable=False, default=list)
    # JSON on the model is SQLite-compatible; migration 0001 creates JSONB in Postgres.
    tags = db.Column(db.JSON, nullable=False, default=list, server_default="[]")
    target_platform = db.Column(db.String(50), nullable=False, default="youtube")
    youtube_video_id = db.Column(db.String(20))
    duration_seconds = db.Column(db.Integer)
    relative_path = db.Column(db.Text)
    published_at = db.Column(db.DateTime(timezone=True))
    extra = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(UTC))
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    organization = db.relationship("Organization", back_populates="videos")
    assets = db.relationship(
        "VideoAsset", back_populates="video", cascade="all, delete-orphan"
    )

    __table_args__ = (
        sa.UniqueConstraint("organization_id", "slug", name="uq_videos_org_slug"),
        sa.Index("idx_videos_org_status", "organization_id", "status"),
    )


# ------------------------------------------------------------------
# VideoAsset
# ------------------------------------------------------------------

_asset_type = sa.Enum(
    "outline",
    "script",
    "audio_recording",
    "audio_editing",
    "video_recording",
    "video_editing",
    "illustrations",
    "titles",
    "captions",
    name="asset_type",
    create_type=False,
)

_asset_state = sa.Enum(
    "not_applicable",
    "not_started",
    "in_progress",
    "blocked",
    "done",
    name="asset_state",
    create_type=False,
)


class VideoAsset(db.Model):
    __tablename__ = "video_assets"

    id = db.Column(db.Integer, primary_key=True)
    video_id = db.Column(
        db.Integer, db.ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    asset_type = db.Column(_asset_type, nullable=False)
    state = db.Column(_asset_state, nullable=False, default="not_started")
    notes = db.Column(db.Text)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    video = db.relationship("Video", back_populates="assets")

    __table_args__ = (
        sa.UniqueConstraint("video_id", "asset_type", name="uq_video_assets_video_type"),
    )
