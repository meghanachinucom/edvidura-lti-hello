# EdVidura — Container image (FastAPI backend + built React SPA)
FROM node:22-bookworm-slim AS frontend
WORKDIR /fe
RUN corepack enable && corepack prepare pnpm@10.15.1 --activate
COPY frontend-react/package.json frontend-react/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY frontend-react/ ./
# Fail closed: never bake seed/demo KPI fallbacks or enterprise chrome into the image.
ENV VITE_SEED_FALLBACKS=false \
    VITE_ENTERPRISE_CHROME=false
RUN pnpm run build

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    ENVIRONMENT=production

WORKDIR /app

RUN apt-get update -qq \
    && apt-get install -y -qq --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY app ./app
COPY db ./db
COPY scripts ./scripts
COPY templates ./templates
COPY api ./api
COPY --from=frontend /fe/dist ./frontend-react/dist

RUN mkdir -p keys app/static/uploads \
    && printf '' > keys/.gitkeep \
    && printf '' > app/static/uploads/.gitkeep \
    && sed -i 's/\r$//' scripts/docker_entrypoint.sh \
    && chmod +x scripts/docker_entrypoint.sh

# Run as an unprivileged user (a code-exec bug must not mean root in the container).
# keys/ and app/static/uploads stay writable for the entrypoint and teacher uploads.
RUN useradd --system --uid 10001 --create-home --home-dir /home/app app \
    && chown -R app:app /app
USER app

EXPOSE 8000

ENTRYPOINT ["/bin/sh", "/app/scripts/docker_entrypoint.sh"]
