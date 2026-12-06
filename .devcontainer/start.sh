#!/usr/bin/env bash
set -euo pipefail

if curl -fsS http://127.0.0.1:8080/api/status >/dev/null 2>&1; then
  exit 0
fi

mkdir -p .gallery
nohup setsid .venv/bin/python -m gallery --host 0.0.0.0 >.gallery/server.log 2>&1 </dev/null &
server_pid=$!

for attempt in {1..80}; do
  if curl -fsS http://127.0.0.1:8080/api/status >/dev/null 2>&1; then
    exit 0
  fi
  if ! kill -0 "$server_pid" 2>/dev/null; then
    break
  fi
  sleep 0.25
done

echo "gallery-index-rag did not start. See .gallery/server.log." >&2
exit 1
