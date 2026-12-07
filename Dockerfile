# syntax=docker/dockerfile:1

# The site renders the catalog that `livebench export-catalog` writes from the
# validated result files, so a result that fails validation fails the build.
# uv follows .python-version and uv.lock; its version matches the CI workflow.
FROM python:3.13.16-slim-bookworm AS catalog
COPY --from=ghcr.io/astral-sh/uv:0.13.4 /uv /bin/uv
WORKDIR /app
ENV UV_LINK_MODE=copy
COPY pyproject.toml uv.lock .python-version README.md ./
COPY src ./src
RUN uv sync --locked --no-dev
COPY results ./results
RUN uv run --locked --no-dev livebench export-catalog --out /catalog/catalog.json

# Keep the Node version in step with .node-version.
FROM node:22.23.4-bookworm-slim AS build
WORKDIR /app/web
ENV ASTRO_TELEMETRY_DISABLED=1
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web ./
COPY --from=catalog /catalog/catalog.json ./src/generated/catalog.json

# The public origin is embedded in the static pages (canonical links), so it is
# a build argument. Cloud Build supplies it; a runtime variable cannot change
# pages that are already built.
ARG SITE_URL
RUN test -n "${SITE_URL}" || { echo "SITE_URL build argument is required" >&2; exit 1; }
ENV SITE_URL=${SITE_URL}

RUN npm run build

# Static files only. The image runs nginx as the non-root `nginx` user and
# renders the template with Cloud Run's PORT at start.
FROM nginxinc/nginx-unprivileged:1.30-alpine AS runtime
ENV PORT=8080

COPY deploy/nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/web/dist /srv/site

EXPOSE 8080
