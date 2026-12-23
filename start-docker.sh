#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ -f shifrlab-amd64.tar ]; then
    docker load -i shifrlab-amd64.tar
    docker compose up --no-build --pull never --wait
else
    docker compose up --build --wait
fi
echo "Open http://127.0.0.1:8080/"
if command -v xdg-open >/dev/null && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    xdg-open http://127.0.0.1:8080/ >/dev/null 2>&1 || true
fi
