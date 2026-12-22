#!/usr/bin/env bash
# Checks the laundry reminder rules (homeassistant/packages/laundry.yaml).
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
"${PYTHON:-python3}" "$HERE/tests/laundry-logic.py"
