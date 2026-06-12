"""Initial schema: organizations, videos, video_assets, Postgres enums.

Revision ID: 0001
Revises:
Create Date: 2026-06-11
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ------------------------------------------------------------------
    # Postgres enum types
    # ------------------------------------------------------------------
    op.execute("""
        CREATE TYPE video_status AS ENUM (
            'planning','scripting','recording','editing',
            'publishing','captioning','published','archived'
        )
    """)
    op.execute("""
        CREATE TYPE video_type AS ENUM (
            'presentation','screen','talking_head','short','other'
        )
    """)
    op.execute("""
        CREATE TYPE asset_type AS ENUM (
            'outline','script','audio_recording','audio_editing',
            'video_recording','video_editing','illustrations','titles','captions'
        )
    """)
    op.execute("""
        CREATE TYPE asset_state AS ENUM (
            'not_applicable','not_started','in_progress','blocked','done'
        )
    """)

    # ------------------------------------------------------------------
    # organizations
    # ------------------------------------------------------------------
    op.create_table(
        "organizations",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("key", sa.String(100), nullable=False, unique=True),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("settings", sa.JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )

    # ------------------------------------------------------------------
    # videos
    # ------------------------------------------------------------------
    op.create_table(
        "videos",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "organization_id",
            sa.Integer,
            sa.ForeignKey("organizations.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("short_name", sa.String(100)),
        sa.Column("slug", sa.String(255), nullable=False),
        sa.Column("description", sa.Text),
        sa.Column(
            "video_type",
            postgresql.ENUM(
                "presentation", "screen", "talking_head", "short", "other",
                name="video_type", create_type=False,
            ),
            nullable=False,
            server_default="other",
        ),
        sa.Column(
            "status",
            postgresql.ENUM(
                "planning", "scripting", "recording", "editing",
                "publishing", "captioning", "published", "archived",
                name="video_status", create_type=False,
            ),
            nullable=False,
            server_default="planning",
        ),
        sa.Column("instructors", sa.JSON, nullable=False, server_default="[]"),
        # JSONB (not TEXT[]) so the column accepts the model's db.JSON binds;
        # GIN works on jsonb for future containment (@>) queries.
        sa.Column(
            "tags",
            postgresql.JSONB,
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("target_platform", sa.String(50), nullable=False, server_default="youtube"),
        sa.Column("youtube_video_id", sa.String(20)),
        sa.Column("duration_seconds", sa.Integer),
        sa.Column("relative_path", sa.Text),
        sa.Column("published_at", sa.DateTime),
        sa.Column("extra", sa.JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("organization_id", "slug", name="uq_videos_org_slug"),
    )
    op.create_index("idx_videos_org_status", "videos", ["organization_id", "status"])
    op.create_index(
        "idx_videos_tags",
        "videos",
        ["tags"],
        postgresql_using="gin",
    )

    # ------------------------------------------------------------------
    # video_assets
    # ------------------------------------------------------------------
    op.create_table(
        "video_assets",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "video_id",
            sa.Integer,
            sa.ForeignKey("videos.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "asset_type",
            postgresql.ENUM(
                "outline", "script", "audio_recording", "audio_editing",
                "video_recording", "video_editing", "illustrations", "titles", "captions",
                name="asset_type", create_type=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "state",
            postgresql.ENUM(
                "not_applicable", "not_started", "in_progress", "blocked", "done",
                name="asset_state", create_type=False,
            ),
            nullable=False,
            server_default="not_started",
        ),
        sa.Column("notes", sa.Text),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("video_id", "asset_type", name="uq_video_assets_video_type"),
    )

    # Seed default org
    op.execute("""
        INSERT INTO organizations (key, display_name)
        VALUES ('default', 'Default Organization')
        ON CONFLICT (key) DO NOTHING
    """)


def downgrade() -> None:
    op.drop_table("video_assets")
    op.drop_table("videos")
    op.drop_table("organizations")
    op.execute("DROP TYPE IF EXISTS asset_state")
    op.execute("DROP TYPE IF EXISTS asset_type")
    op.execute("DROP TYPE IF EXISTS video_type")
    op.execute("DROP TYPE IF EXISTS video_status")
