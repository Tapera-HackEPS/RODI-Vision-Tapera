#!/bin/sh
# Copy the repo to the VPS and (re)start the same compose stack there.
# Usage: infra/deploy.sh user@host [/remote/dir]
# The VPS needs Docker and its own infra/.env (never copied from here).
set -eu
host=${1:?usage: infra/deploy.sh user@host [/remote/dir]}
dir=${2:-rodi}
rsync -az --delete \
  --exclude .git --exclude .venv --exclude .uv-cache --exclude .uv-python --exclude .npm-cache \
  --exclude node_modules --exclude dist --exclude data --exclude media --exclude videos-360 \
  --exclude .superpowers --exclude '.env' --exclude '.env.local' --exclude .cert --exclude '*.pdf' --exclude '*.pptx' --exclude 'calibration*.json' \
  ./ "$host:$dir/"
ssh "$host" "cd $dir && test -f infra/.env && docker compose -f infra/docker-compose.yml up -d --build"
