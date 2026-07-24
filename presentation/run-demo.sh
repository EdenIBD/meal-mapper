#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${FOODGRAPH_PRESENTATION_PORT:-4174}"
URL="http://127.0.0.1:${PORT}/foodgraph-live-presentation.html"

if [[ ! -f "${SCRIPT_DIR}/dist/index.html" ]]; then
  printf 'Prebuilt presentation is missing. Run: npm --prefix "%s" install && npm --prefix "%s" run build\n' "${SCRIPT_DIR}" "${SCRIPT_DIR}" >&2
  exit 1
fi

python3 -m http.server "${PORT}" --bind 127.0.0.1 --directory "${SCRIPT_DIR}" >/tmp/foodgraph-presentation-server.log 2>&1 &
SERVER_PID=$!
trap 'kill "${SERVER_PID}" 2>/dev/null || true' EXIT INT TERM

for _ in {1..30}; do
  if curl --silent --fail "${URL}" >/dev/null; then
    break
  fi
  sleep 0.1
done

if [[ "${1:-}" != "--no-open" ]]; then
  open "${URL}"
fi

printf 'FoodGraph presentation: %s\nPress Ctrl+C to stop.\n' "${URL}"
wait "${SERVER_PID}"
