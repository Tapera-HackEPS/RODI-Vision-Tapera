#!/bin/sh
# Print an AUTH_HASH line for infra/.env. '$' is doubled so docker compose keeps it literal.
# Usage: infra/make-password.sh 'my password'
set -eu
pw=${1:?usage: infra/make-password.sh 'password'}
hash=$(docker run --rm caddy:2-alpine caddy hash-password --plaintext "$pw")
printf 'AUTH_HASH=%s\n' "$(printf '%s' "$hash" | sed 's/\$/$$/g')"
