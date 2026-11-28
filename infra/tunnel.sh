#!/bin/sh
# HTTPS for the phone while the stack runs on this laptop: a Cloudflare quick tunnel
# (no account). It prints an https://*.trycloudflare.com URL; open it on the phone.
set -eu
command -v cloudflared >/dev/null || { echo "install cloudflared first: brew install cloudflared" >&2; exit 1; }
exec cloudflared tunnel --url "http://localhost:${PORT:-80}"
