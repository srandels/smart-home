#!/usr/bin/env bash
# Tests for homeassistant/deploy.sh, using a throwaway "GitHub" and "hub".
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
DEPLOY="$HERE/homeassistant/deploy.sh"
fails=0

T="$(mktemp -d)"
ORIGIN="$T/origin.git"; AUTHOR="$T/author"; HUB="$T/hub"
mkdir -p "$HUB"
git init -q --bare "$ORIGIN"
git -C "$ORIGIN" symbolic-ref HEAD refs/heads/main
git init -q "$AUTHOR"
git -C "$AUTHOR" checkout -q -b main
git -C "$AUTHOR" remote add origin "$ORIGIN"
git -C "$AUTHOR" config user.email t@example.com; git -C "$AUTHOR" config user.name t

publish() { # publish <file> <content>: a new commit appears on "GitHub"
  mkdir -p "$AUTHOR/$(dirname "$1")"; printf '%s\n' "$2" > "$AUTHOR/$1"
  git -C "$AUTHOR" add -A; git -C "$AUTHOR" commit -qm "change $1"; git -C "$AUTHOR" push -q origin main
}
run() { REPO_URL="$ORIGIN" REPO_DIR="$HUB/repo" STATE_DIR="$HUB" sh "$DEPLOY" "$@" 2>/dev/null; }
is() { # is <name> <got> <want>
  if [ "$2" = "$3" ]; then echo "ok   - $1"; else echo "FAIL - $1 (wanted '$3', got '$2')"; fails=$((fails+1)); fi
}
hub_head() { git -C "$HUB/repo" rev-parse --short HEAD; }
origin_head() { git -C "$AUTHOR" rev-parse --short HEAD; }

publish homeassistant/packages/a.yaml "one"
is "first run clones"                 "$(run pull | tail -1)" "CLONED"
is "hub is at the published commit"   "$(hub_head)" "$(origin_head)"
is "commit prints the short hash"     "$(run commit)" "$(origin_head)"
is "nothing new reports up to date"   "$(run pull | tail -1)" "UP_TO_DATE"

publish homeassistant/packages/lighting.yaml "two"
is "a new commit is pulled"           "$(run pull | tail -1)" "UPDATED"
is "hub moved to the new commit"      "$(hub_head)" "$(origin_head)"
is "changed lists the files"          "$(run changed)" "homeassistant/packages/lighting.yaml"

good="$(origin_head)"
publish homeassistant/packages/a.yaml "broken: ["
is "the bad commit is pulled"         "$(run pull | tail -1)" "UPDATED"
is "rollback reports it"              "$(run rollback | tail -1)" "ROLLED_BACK"
is "hub is back on the good commit"   "$(hub_head)" "$good"
is "the bad commit is not retried"    "$(run pull | tail -1)" "SKIPPED_BAD"
is "hub stays on the good commit"     "$(hub_head)" "$good"

publish homeassistant/packages/a.yaml "fixed"
is "a fix on top is pulled"           "$(run pull | tail -1)" "UPDATED"
is "hub is at the fix"                "$(hub_head)" "$(origin_head)"

# A rollback with nothing recorded must not move anything.
rm -f "$HUB/.repo_prev"
before="$(hub_head)"
run rollback >/dev/null; is "rollback without a record fails" "$?" "1"
is "and leaves the hub alone"         "$(hub_head)" "$before"

# GitHub unreachable: fail without touching the hub.
git -C "$HUB/repo" remote set-url origin "$T/nowhere.git"
run pull >/dev/null; is "an unreachable remote fails" "$?" "1"
is "and leaves the hub alone"         "$(hub_head)" "$before"

rm -rf "$T"
[ "$fails" -eq 0 ] && echo "all passed" || { echo "$fails failed"; exit 1; }
