#!/bin/sh
# The light layout file on the hub: where every bulb physically is. It is a
# floor plan of the house, so it lives next to secrets.yaml and never in the
# repo. Run by Home Assistant from homeassistant/packages/light_layout.yaml.
# Format and tools: scripts/light-layout.py.
#
#   light_layout.sh read            print the layout. Fails if there is none.
#   light_layout.sh write <base64>  replace the layout with the decoded text.
#                                   It must be YAML with rooms and fixtures;
#                                   anything else is refused and the layout is
#                                   left as it was. The layout it replaces is
#                                   kept as light_layout.yaml.bak. Last line of
#                                   output is SAVED or REFUSED.

FILE="${LAYOUT_FILE:-/config/light_layout.yaml}"

main() {
  case "${1:-}" in
    read)
      [ -f "$FILE" ] || { echo "NONE"; return 1; }
      cat "$FILE"
      ;;
    write)
      new="$FILE.new"
      if ! printf '%s' "${2:-}" | base64 -d > "$new" 2>/dev/null; then
        rm -f "$new"; echo "not base64"; echo "REFUSED"; return 1
      fi
      if ! python3 - "$new" <<'PY'
import sys
import yaml
try:
    layout = yaml.safe_load(open(sys.argv[1]))
except Exception as error:  # not YAML
    sys.exit(f"does not parse: {error}")
if not isinstance(layout, dict):
    sys.exit("not a layout")
for key in ("rooms", "fixtures"):
    if not isinstance(layout.get(key), dict) or not layout[key]:
        sys.exit(f"no {key}")
PY
      then
        rm -f "$new"; echo "REFUSED"; return 1
      fi
      [ -f "$FILE" ] && cp "$FILE" "$FILE.bak"
      mv "$new" "$FILE" && echo "SAVED"
      ;;
    *)
      echo "usage: light_layout.sh read | write <base64>" >&2
      return 2
      ;;
  esac
}

main "$@"
