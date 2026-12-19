#!/usr/bin/env bash
# Tests for homeassistant/custom_components.sh, with local archives and a
# throwaway custom_components folder.
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
SCRIPT="$HERE/homeassistant/custom_components.sh"
fails=0

T="$(mktemp -d)"
DEST="$T/hub/custom_components"

make_release() { # make_release <name> <marker>: a GitHub-style tarball
  rm -rf "$T/src"; mkdir -p "$T/src/repo-1/custom_components/demo"
  echo '{"domain": "demo"}' > "$T/src/repo-1/custom_components/demo/manifest.json"
  echo "$2" > "$T/src/repo-1/custom_components/demo/code.py"
  tar -czf "$T/$1.tar.gz" -C "$T/src" repo-1
}
sha() { sha256sum "$1" | cut -d' ' -f1; }
pin() { # pin <tag> <archive> [sha]
  printf '# comment\n\ndemo %s file://%s %s\n' "$1" "$2" "${3:-$(sha "$2")}" > "$T/list.txt"
}
run() { LIST="$T/list.txt" DEST="$DEST" sh "$SCRIPT" 2>/dev/null; }
is() { # is <name> <got> <want>
  if [ "$2" = "$3" ]; then echo "ok   - $1"; else echo "FAIL - $1 (wanted '$3', got '$2')"; fails=$((fails+1)); fi
}

make_release one "version one"
pin v1 "$T/one.tar.gz"
is "first run installs"               "$(run)" "INSTALLED demo v1"
is "the code is in place"             "$(cat "$DEST/demo/code.py")" "version one"
is "a second run leaves it alone"     "$(run)" "CURRENT demo v1"

make_release two "version two"
pin v2 "$T/two.tar.gz" "0000000000000000000000000000000000000000000000000000000000000000"
out="$(run)"; code=$?
is "a wrong checksum is refused"      "${out%% *} $code" "FAILED 1"
is "the old code is untouched"        "$(cat "$DEST/demo/code.py")" "version one"

pin v2 "$T/two.tar.gz"
is "a new pin upgrades"               "$(run)" "INSTALLED demo v2"
is "the new code is in place"         "$(cat "$DEST/demo/code.py")" "version two"
is "no temporary copies are left"     "$(ls -A "$DEST")" "demo"

pin v3 "$T/missing.tar.gz" "$(sha "$T/two.tar.gz")"
is "a failed download is reported"    "$(run)" "FAILED demo download"
is "the installed code is untouched"  "$(cat "$DEST/demo/code.py")" "version two"

is "the real list parses" "$(grep -vcE '^(#|$)' "$HERE/homeassistant/custom_components.txt" | tr -d ' ')" \
   "$(awk '!/^(#|$)/ && NF==4 && length($4)==64' "$HERE/homeassistant/custom_components.txt" | wc -l | tr -d ' ')"

rm -rf "$T"
[ "$fails" -eq 0 ] && echo "all passed" || { echo "$fails failed"; exit 1; }
