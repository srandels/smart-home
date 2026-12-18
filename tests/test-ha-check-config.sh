#!/usr/bin/env bash
# Proves the Home Assistant config check catches what the hub's own check lets
# through. Needs Docker, so it is skipped where Docker is missing.
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
CHECK="$HERE/scripts/ha-check-config.sh"
command -v docker >/dev/null 2>&1 || { echo "skipped: no docker"; exit 0; }
fails=0

# expect <pass|fail> <name> <packages-dir>
expect() {
  if bash "$CHECK" "$3" > "$T/out.log" 2>&1; then got=pass; else got=fail; fi
  if [ "$got" = "$1" ]; then echo "ok   - $2"; else echo "FAIL - $2 (wanted $1, got $got)"; tail -30 "$T/out.log"; fails=$((fails+1)); fi
}

T="$(mktemp -d)"

expect pass "the repo's packages pass" "$HERE/homeassistant/packages"

cp -R "$HERE/homeassistant/packages" "$T/wrong-option"
printf 'input_boolean:\n  check_probe:\n    name: Probe\n    no_such_option: true\n' > "$T/wrong-option/zz_probe.yaml"
expect fail "a wrong option in one integration is caught" "$T/wrong-option"

cp -R "$HERE/homeassistant/packages" "$T/unknown-integration"
printf 'no_such_integration_xyz:\n  thing: 1\n' > "$T/unknown-integration/zz_probe.yaml"
expect fail "an unknown integration is caught" "$T/unknown-integration"

cp -R "$HERE/homeassistant/packages" "$T/broken-yaml"
printf 'broken: [\n' > "$T/broken-yaml/zz_probe.yaml"
expect fail "broken YAML is caught" "$T/broken-yaml"

rm -rf "$T"
[ "$fails" -eq 0 ] && echo "all passed" || { echo "$fails failed"; exit 1; }
