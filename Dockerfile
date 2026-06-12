# Build context: studio/ (parent of studio-videos/) — run from studio-videos/:
#   docker compose up --build
#
# The layout mirrors the host repo structure so local path pins work identically
# inside the container as on the host.

FROM python:3.14-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /workspace

# studio-core first for layer caching (changes less often than app code)
COPY studio-shared/python/studio-core/ ./studio-shared/python/studio-core/

# Dependency manifest
COPY studio-videos/pyproject.toml studio-videos/uv.lock ./studio-videos/

WORKDIR /workspace/studio-videos
RUN uv sync --frozen --no-dev

# App source
COPY studio-videos/app/ ./app/
COPY studio-videos/migrations/ ./migrations/
COPY studio-videos/alembic.ini ./

EXPOSE 5003
CMD ["sh", "-c", "uv run --no-sync alembic upgrade head && uv run --no-sync gunicorn -b 0.0.0.0:5003 'app:create_app()'"]
