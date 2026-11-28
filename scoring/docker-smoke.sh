#!/usr/bin/env bash
# Build the rodi-score image and run level 1 on the CLI fixtures, offline.
# Run from anywhere on a machine with Docker (VPS or Docker Desktop).
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/in" "$work/out"
cp "$root"/scoring/tests/fixtures/cli/* "$work/in/"
chmod 777 "$work/out"

docker build -f "$root/scoring/Dockerfile" -t rodi-score "$root"
docker run --rm --network none -v "$work/in:/in:ro" -v "$work/out:/out" \
  rodi-score l1 --in /in --out /out --today 2026-11-28

n="$(find "$work/out" -name '*.json' | wc -l | tr -d ' ')"
echo "wrote $n JSON file(s)"
[ "$n" -ge 1 ] || { echo "no output produced" >&2; exit 1; }
docker run --rm --network none rodi-score --help >/dev/null
echo "docker smoke test OK"
