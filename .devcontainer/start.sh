#!/usr/bin/env bash
set -euo pipefail

if curl -fsS http://127.0.0.1:8080/api/status >/dev/null 2>&1; then
  exit 0
fi

mkdir -p .gallery
nohup .venv/bin/python -m gallery --host 0.0.0.0 >.gallery/server.log 2>&1 </dev/null &
