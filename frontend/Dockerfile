# Web image: builds the SPA, serves it with Caddy and proxies /api. From the repo root.
FROM node:22-bookworm-slim AS build
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json frontend/.npmrc ./
RUN npm ci
COPY frontend/ ./
# CarDiagram imports the SVG from core (same file the HTML report uses).
COPY core/rodi_core/report/templates/car_diagram.svg /app/core/rodi_core/report/templates/car_diagram.svg
# Public SPA settings (not secrets): Auth0 tenant, SPA client id and API audience. Empty = no login.
ARG VITE_AUTH0_DOMAIN=""
ARG VITE_AUTH0_CLIENT_ID=""
ARG VITE_AUTH0_AUDIENCE=""
ENV VITE_AUTH0_DOMAIN=$VITE_AUTH0_DOMAIN VITE_AUTH0_CLIENT_ID=$VITE_AUTH0_CLIENT_ID VITE_AUTH0_AUDIENCE=$VITE_AUTH0_AUDIENCE
RUN npm run build

FROM caddy:2-alpine
COPY infra/Caddyfile /etc/caddy/Caddyfile
COPY --from=build /app/frontend/dist /srv
