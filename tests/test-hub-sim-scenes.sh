#!/usr/bin/env bash
# Runs tests/hub-sim-scenes.py: the light scene engine in a real Home Assistant
# core with made-up bulbs. Uses HA_PYTHON (a Python that has the homeassistant
# package) if set, else the official image, else is skipped.
set -eu
cd "$(dirname "$0")/.."

if [ -n "${HA_PYTHON:-}" ]; then
  "$HA_PYTHON" tests/hub-sim-scenes.py "$@"
elif command -v docker >/dev/null; then
  # The same version as scripts/ha-check-config.sh.
  version="$(sed -n 's/^HA_VERSION="${HA_VERSION:-\(.*\)}"$/\1/p' scripts/ha-check-config.sh)"
  docker run --rm -v "$PWD:/repo:ro" -e PYTHONDONTWRITEBYTECODE=1 --entrypoint python3 \
    "ghcr.io/home-assistant/home-assistant:$version" /repo/tests/hub-sim-scenes.py "$@"
else
  echo "skip - no HA_PYTHON and no docker"
fi
