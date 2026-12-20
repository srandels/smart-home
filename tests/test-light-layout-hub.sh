#!/usr/bin/env bash
# homeassistant/light_layout.sh: reads and replaces the layout file, refuses
# anything that is not a layout, and keeps the one it replaces.
set -eu
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
export LAYOUT_FILE="$tmp/light_layout.yaml"
run() { sh homeassistant/light_layout.sh "$@"; }
b64() { base64 < "$1" | tr -d '\n'; }
fail() { echo "FAIL: $1"; exit 1; }

# No layout yet.
out="$(run read)" && fail "read with no layout should fail"
[ "$out" = "NONE" ] || fail "read with no layout said: $out"

# Writing the example, then reading it back.
example=homeassistant/light_layout.example.yaml
[ "$(run write "$(b64 "$example")" | tail -1)" = "SAVED" ] || fail "write"
run read | cmp -s - "$example" || fail "read back differs"
[ ! -e "$LAYOUT_FILE.bak" ] || fail "a first write has nothing to keep"

# Things that are not a layout are refused and change nothing.
printf 'just: a mapping\n' > "$tmp/other.yaml"
printf 'rooms: {a: 1}\nfixtures: [\n' > "$tmp/broken.yaml"
for bad in "$(b64 "$tmp/other.yaml")" "$(b64 "$tmp/broken.yaml")" "not base64 !!" ""; do
  out="$(run write "$bad" 2>/dev/null)" && fail "accepted: $bad"
  [ "$(echo "$out" | tail -1)" = "REFUSED" ] || fail "no REFUSED for: $bad"
  run read | cmp -s - "$example" || fail "a refused write changed the layout"
  [ ! -e "$LAYOUT_FILE.new" ] || fail "left a .new file behind"
done

# A second write keeps the first as .bak.
printf 'rooms: {den: {}}\nfixtures: {lamp: {}}\n' > "$tmp/second.yaml"
[ "$(run write "$(b64 "$tmp/second.yaml")" | tail -1)" = "SAVED" ] || fail "second write"
cmp -s "$LAYOUT_FILE" "$tmp/second.yaml" || fail "second write not stored"
cmp -s "$LAYOUT_FILE.bak" "$example" || fail "previous layout not kept"
echo ok
