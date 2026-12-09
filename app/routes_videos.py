"""Videos CRUD + asset state routes."""

from __future__ import annotations

from flask import request
from flask_restx import Namespace, Resource
from studio_core.enums import AssetState, AssetType
from studio_core.orgs import request_organization, slugify, unique_slug

from .contracts import register_models
from .models import Organization, Video, VideoAsset, db

_ASSET_TYPES = frozenset(e.value for e in AssetType)
_ASSET_STATES = frozenset(e.value for e in AssetState)

_VIDEO_STATUSES = (
    "planning", "scripting", "recording", "editing",
    "publishing", "captioning", "published", "archived",
)
_VIDEO_TYPES = ("presentation", "screen", "talking_head", "short", "other")


def _slugify(text: str) -> str:
    return slugify(text)


def _unique_slug(title: str, org_id: int, exclude_id: int | None = None) -> str:
    return unique_slug(
        Video, title, scope_filters={"organization_id": org_id}, exclude_id=exclude_id
    )


def _get_org_or_abort(ns: Namespace, org_key: str):
    org = Organization.query.filter_by(key=org_key).first()
    if not org:
        ns.abort(404, f"Organization '{org_key}' not found")
    return org


def _snap(video: Video) -> dict:
    """Minimal snapshot for cross-service contracts (studio-playlists)."""
    return {
        "id": video.id,
        "title": video.title,
        "slug": video.slug,
        "youtube_video_id": video.youtube_video_id,
        "duration_seconds": video.duration_seconds,
        "status": video.status,
    }


def _snapshot(video: Video) -> dict:
    return {
        "id": video.id,
        "title": video.title,
        "short_name": video.short_name,
        "slug": video.slug,
        "status": video.status,
        "video_type": video.video_type,
        "instructors": video.instructors,
        "tags": video.tags,
        "target_platform": video.target_platform,
        "youtube_video_id": video.youtube_video_id,
        "duration_seconds": video.duration_seconds,
        "relative_path": video.relative_path,
        "published_at": video.published_at.isoformat() if video.published_at else None,
    }


def make_namespace(record, *, path: str = "/videos") -> Namespace:
    ns = Namespace(path.strip("/"), description="Video management")

    models = register_models(ns)
    video_model = models["video"]
    video_create = models["video_create"]
    video_update = models["video_update"]

    @ns.route("/")
    class VideoList(Resource):
        @ns.marshal_list_with(video_model)
        @ns.doc(params={
            "status": "Filter by status",
            "tag": "Filter by tag (exact match)",
            "platform": "Filter by target_platform",
            "q": "Full-text search on title",
        })
        def get(self):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)

            q = Video.query.filter_by(organization_id=org.id)

            status = request.args.get("status")
            if status:
                if status not in _VIDEO_STATUSES:
                    ns.abort(400, f"Invalid status '{status}'")
                q = q.filter(Video.status == status)

            platform = request.args.get("platform")
            if platform:
                q = q.filter(Video.target_platform == platform)

            search = request.args.get("q", "").strip()
            if search:
                q = q.filter(Video.title.ilike(f"%{search}%"))

            videos = q.order_by(Video.created_at.desc()).all()

            # tags is a JSON list; filter in Python so the same code works on
            # SQLite (tests) and Postgres. Switch to a JSONB @> query if the
            # video count ever makes this a bottleneck.
            tag = (request.args.get("tag") or "").strip()
            if tag:
                videos = [v for v in videos if tag in (v.tags or [])]

            return videos

        @ns.expect(video_create)
        @ns.marshal_with(video_model, code=201)
        def post(self):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)

            data = request.get_json() or {}
            title = (data.get("title") or "").strip()
            if not title:
                ns.abort(400, "title is required")

            status = data.get("status", "planning")
            if status not in _VIDEO_STATUSES:
                ns.abort(400, f"Invalid status '{status}'")
            video_type = data.get("video_type", "other")
            if video_type not in _VIDEO_TYPES:
                ns.abort(400, f"Invalid video_type '{video_type}'")

            slug = _unique_slug(title, org.id)

            video = Video(
                organization_id=org.id,
                title=title,
                short_name=data.get("short_name"),
                slug=slug,
                description=data.get("description"),
                video_type=video_type,
                status=status,
                instructors=data.get("instructors", []),
                tags=data.get("tags", []),
                target_platform=data.get("target_platform", "youtube"),
                youtube_video_id=data.get("youtube_video_id"),
                duration_seconds=data.get("duration_seconds"),
                relative_path=data.get("relative_path"),
                extra=data.get("extra", {}),
            )
            db.session.add(video)
            db.session.flush()

            record(
                organization=org_key,
                entity_type="video",
                entity_id=str(video.id),
                action="created",
                after=_snapshot(video),
            )
            db.session.commit()
            return video, 201

    @ns.route("/<int:video_id>")
    @ns.response(404, "Video not found")
    class VideoDetail(Resource):
        @ns.marshal_with(video_model)
        def get(self, video_id: int):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            video = db.session.get(Video, video_id)
            if not video or video.organization_id != org.id:
                ns.abort(404, "Video not found")
            return video

        @ns.expect(video_update)
        @ns.marshal_with(video_model)
        def put(self, video_id: int):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            video = db.session.get(Video, video_id)
            if not video or video.organization_id != org.id:
                ns.abort(404, "Video not found")

            data = request.get_json() or {}
            before = _snapshot(video)

            status = data.get("status")
            if status and status not in _VIDEO_STATUSES:
                ns.abort(400, f"Invalid status '{status}'")
            video_type = data.get("video_type")
            if video_type and video_type not in _VIDEO_TYPES:
                ns.abort(400, f"Invalid video_type '{video_type}'")

            updatable = (
                "title", "short_name", "description", "video_type", "status",
                "instructors", "tags", "target_platform", "youtube_video_id",
                "duration_seconds", "relative_path", "published_at", "extra",
            )
            for key in updatable:
                if key in data:
                    setattr(video, key, data[key])

            if "title" in data and data["title"] != before["title"]:
                video.slug = _unique_slug(data["title"], org.id, exclude_id=video_id)

            record(
                organization=org_key,
                entity_type="video",
                entity_id=str(video_id),
                action="updated",
                before=before,
                after=_snapshot(video),
            )
            db.session.commit()
            return video

        @ns.response(204, "Deleted")
        def delete(self, video_id: int):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            video = db.session.get(Video, video_id)
            if not video or video.organization_id != org.id:
                ns.abort(404, "Video not found")
            if video.status == "published":
                ns.abort(409, "Cannot delete a published video; archive it first")

            before = _snapshot(video)
            db.session.delete(video)
            record(
                organization=org_key,
                entity_type="video",
                entity_id=str(video_id),
                action="deleted",
                before=before,
            )
            db.session.commit()
            return "", 204

    @ns.route("/<int:video_id>/archive")
    @ns.response(404, "Video not found")
    class VideoArchive(Resource):
        @ns.marshal_with(video_model)
        def post(self, video_id: int):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            video = db.session.get(Video, video_id)
            if not video or video.organization_id != org.id:
                ns.abort(404, "Video not found")

            before = _snapshot(video)
            video.status = "archived"
            record(
                organization=org_key,
                entity_type="video",
                entity_id=str(video_id),
                action="archived",
                before=before,
                after=_snapshot(video),
            )
            db.session.commit()
            return video

    # ------------------------------------------------------------------
    # Snapshot routes — minimal contract for studio-playlists
    # ------------------------------------------------------------------

    snapshot_model = models["snapshot"]

    @ns.route("/<int:video_id>/snapshot")
    @ns.response(404, "Video not found")
    class VideoSnapshotDetail(Resource):
        @ns.marshal_with(snapshot_model)
        def get(self, video_id: int):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            video = db.session.get(Video, video_id)
            if not video or video.organization_id != org.id:
                ns.abort(404, "Video not found")
            return _snap(video)

    @ns.route("/snapshots")
    class VideoSnapshotBulk(Resource):
        def post(self):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            data = request.get_json() or {}
            ids = data.get("ids") or []
            if not isinstance(ids, list):
                ns.abort(400, "'ids' must be a list")
            videos = Video.query.filter(
                Video.organization_id == org.id,
                Video.id.in_(ids),
            ).all()
            return [_snap(v) for v in videos]

    # ------------------------------------------------------------------
    # Export / Import — backup and migration support
    # ------------------------------------------------------------------

    video_import_model = models["video_import"]

    @ns.route("/<int:video_id>/export")
    @ns.response(404, "Video not found")
    class VideoExport(Resource):
        def get(self, video_id: int):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            video = db.session.get(Video, video_id)
            if not video or video.organization_id != org.id:
                ns.abort(404, "Video not found")
            return {
                **_snapshot(video),
                "assets": [
                    {"asset_type": a.asset_type, "state": a.state, "notes": a.notes}
                    for a in video.assets
                ],
            }

    @ns.route("/import")
    class VideoImport(Resource):
        @ns.expect([video_import_model])
        def post(self):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            items = request.get_json() or []
            if not isinstance(items, list):
                ns.abort(400, "Body must be a JSON array")

            results = []
            for item in items:
                title = (item.get("title") or "").strip()
                if not title:
                    ns.abort(400, "Each item must have a non-empty title")

                status = item.get("status")
                if status and status not in _VIDEO_STATUSES:
                    ns.abort(400, f"Invalid status '{status}' for '{title}'")
                video_type = item.get("video_type")
                if video_type and video_type not in _VIDEO_TYPES:
                    ns.abort(400, f"Invalid video_type '{video_type}' for '{title}'")

                slug = item.get("slug") or _unique_slug(title, org.id)
                video = Video.query.filter_by(organization_id=org.id, slug=slug).first()

                if video:
                    updatable = (
                        "title", "short_name", "description", "video_type", "status",
                        "instructors", "tags", "target_platform", "youtube_video_id",
                        "duration_seconds", "relative_path", "published_at", "extra",
                    )
                    for key in updatable:
                        if key in item:
                            setattr(video, key, item[key])
                    results.append({"slug": slug, "action": "updated", "id": video.id})
                else:
                    video = Video(
                        organization_id=org.id,
                        title=title,
                        short_name=item.get("short_name"),
                        slug=slug,
                        description=item.get("description"),
                        video_type=item.get("video_type", "other"),
                        status=item.get("status", "planning"),
                        instructors=item.get("instructors", []),
                        tags=item.get("tags", []),
                        target_platform=item.get("target_platform", "youtube"),
                        youtube_video_id=item.get("youtube_video_id"),
                        duration_seconds=item.get("duration_seconds"),
                        relative_path=item.get("relative_path"),
                        extra=item.get("extra", {}),
                    )
                    db.session.add(video)
                    db.session.flush()
                    results.append({"slug": slug, "action": "created", "id": video.id})

            db.session.commit()
            return results, 200

    # ------------------------------------------------------------------
    # Asset state routes (nested under /videos/<id>/assets)
    # ------------------------------------------------------------------

    asset_model = models["video_asset"]
    asset_update = models["asset_update"]

    @ns.route("/<int:video_id>/assets")
    @ns.response(404, "Video not found")
    class AssetList(Resource):
        @ns.marshal_list_with(asset_model)
        def get(self, video_id: int):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            video = db.session.get(Video, video_id)
            if not video or video.organization_id != org.id:
                ns.abort(404, "Video not found")
            return VideoAsset.query.filter_by(video_id=video_id).all()

    @ns.route("/<int:video_id>/assets/<string:asset_type>")
    @ns.response(404, "Video not found")
    class AssetDetail(Resource):
        @ns.expect(asset_update)
        @ns.marshal_with(asset_model)
        def put(self, video_id: int, asset_type: str):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            video = db.session.get(Video, video_id)
            if not video or video.organization_id != org.id:
                ns.abort(404, "Video not found")
            if asset_type not in _ASSET_TYPES:
                ns.abort(400, f"Invalid asset_type '{asset_type}'")

            data = request.get_json() or {}
            raw_state = data.get("state")
            state = raw_state.strip() if isinstance(raw_state, str) else ""
            if "state" in data and state not in _ASSET_STATES:
                ns.abort(400, f"Invalid state '{state}'")
            if "state" not in data and "notes" not in data:
                ns.abort(400, "Must provide 'state' and/or 'notes'")

            asset = VideoAsset.query.filter_by(
                video_id=video_id, asset_type=asset_type
            ).first()
            before_state = asset.state if asset else None
            resolved_state = state if "state" in data else (asset.state if asset else "not_started")

            if not asset:
                asset = VideoAsset(
                    video_id=video_id, asset_type=asset_type, state=resolved_state
                )
                db.session.add(asset)
            elif "state" in data:
                asset.state = resolved_state
            if "notes" in data:
                asset.notes = data["notes"]

            record(
                organization=org_key,
                entity_type="video_asset",
                entity_id=f"{video_id}/{asset_type}",
                action="updated",
                before={"state": before_state},
                after={"state": resolved_state},
            )
            db.session.commit()
            return asset

    return ns
