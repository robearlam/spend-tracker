# Spend Tracker image (ADR-007): multi-stage, non-root, data on /data.

# Base image: currently pinned by tag only. To pin by digest, run
#   docker buildx imagetools inspect python:3.12-slim
# copy the top-level "Digest:" (the multi-arch index) and change BOTH FROM lines together to
#   python:3.12-slim@sha256:<digest>
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv
WORKDIR /app
# The version comes from git tags, and the build context has no git history, so the release
# workflow passes it in. A local build is 0.0.0.
ARG APP_VERSION=0.0.0
ENV SETUPTOOLS_SCM_PRETEND_VERSION=$APP_VERSION
COPY pyproject.toml uv.lock README.md .python-version package.json package-lock.json ./
COPY src ./src
COPY frontend ./frontend
COPY scripts ./scripts
# Build the git-ignored CSS and vendored JS first (needs the dev group for Node), so the
# wheel installed below contains them.
RUN uv sync --locked \
    && uv run python scripts/build_assets.py
RUN uv sync --locked --no-dev --no-editable
# Fail the build if the assets did not make it into the installed package.
RUN SITE="$(/app/.venv/bin/python -c 'import sysconfig; print(sysconfig.get_path("purelib"))')" \
    && test -f "$SITE/spend_tracker/web/static/css/app.css" \
    && test -f "$SITE/spend_tracker/web/static/vendor/htmx.min.js" \
    && test -f "$SITE/spend_tracker/web/static/vendor/chart.umd.min.js" \
    && test -f "$SITE/spend_tracker/web/static/icons/favicon.svg" \
    && test -f "$SITE/spend_tracker/web/static/icons/favicon.ico" \
    && test -f "$SITE/spend_tracker/web/static/icons/apple-touch-icon.png"

FROM python:3.12-slim AS runtime
RUN useradd --uid 10001 --user-group --no-create-home app \
    && mkdir /data \
    && chown app:app /data
COPY --from=builder /app/.venv /app/.venv
ENV PATH=/app/.venv/bin:$PATH \
    SPEND_TRACKER_DATA_DIR=/data \
    PYTHONUNBUFFERED=1
VOLUME /data
EXPOSE 7736
USER app
WORKDIR /data
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:7736/healthz', timeout=3).status == 200 else 1)"
CMD ["spend-tracker", "serve", "--host", "0.0.0.0", "--port", "7736"]
