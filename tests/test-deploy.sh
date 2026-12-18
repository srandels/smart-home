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
run confirm >/dev/null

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

# Until a pull is confirmed it stays pending, so an interrupted run is re-checked.
is "an unconfirmed pull is offered again" "$(run pull | tail -1)" "UPDATED"
is "confirm reports it"               "$(run confirm | tail -1)" "CONFIRMED"
is "after confirm nothing is pending" "$(run pull | tail -1)" "UP_TO_DATE"

# Two pulls with no check in between: rollback must reach the last confirmed commit.
confirmed="$(hub_head)"
publish homeassistant/packages/b.yaml "unchecked"
run pull >/dev/null
publish homeassistant/packages/b.yaml "broken: ["
run pull >/dev/null
run rollback >/dev/null
is "rollback skips an unchecked commit" "$(hub_head)" "$confirmed"
publish homeassistant/packages/b.yaml "fixed"
run pull >/dev/null; run confirm >/dev/null

# History rewritten on GitHub: the hub follows it instead of getting stuck.
git -C "$AUTHOR" reset -q --hard HEAD~1
printf 'rewritten\n' > "$AUTHOR/homeassistant/packages/b.yaml"
git -C "$AUTHOR" add -A; git -C "$AUTHOR" commit -qm rewritten; git -C "$AUTHOR" push -q --force origin main
is "a rewritten history is followed"  "$(run pull | tail -1)" "UPDATED"
is "hub is at the rewritten commit"   "$(hub_head)" "$(origin_head)"
run confirm >/dev/null

# A stray edit on the hub's copy does not block updates.
echo "stray" >> "$HUB/repo/homeassistant/packages/a.yaml"
publish homeassistant/packages/a.yaml "newer"
is "a stray local edit is overwritten" "$(run pull | tail -1)" "UPDATED"
is "hub is at the new commit"         "$(hub_head)" "$(origin_head)"
is "and the tree is clean"            "$(git -C "$HUB/repo" status --porcelain)" ""
run confirm >/dev/null

# Following a test branch: a bad change can be tried on the hub without touching main.
main_head="$(hub_head)"
git -C "$AUTHOR" checkout -q -b trial
printf 'broken: [\n' > "$AUTHOR/homeassistant/packages/a.yaml"
git -C "$AUTHOR" add -A; git -C "$AUTHOR" commit -qm trial; git -C "$AUTHOR" push -q origin trial
trial_head="$(git -C "$AUTHOR" rev-parse --short HEAD)"
git -C "$AUTHOR" checkout -q main
is "branch switches to a test branch" "$(run branch trial | tail -1)" "BRANCH trial"
is "branch with no name prints it"    "$(run branch)" "trial"
is "the test branch is pulled"        "$(run pull | tail -1)" "UPDATED"
is "hub is at the test branch"        "$(hub_head)" "$trial_head"
run rollback >/dev/null
is "rollback returns to main's commit" "$(hub_head)" "$main_head"
is "the rejected commit is skipped"   "$(run pull | tail -1)" "SKIPPED_BAD"
is "branch main switches back"        "$(run branch main | tail -1)" "BRANCH main"
is "main is up to date again"         "$(run pull | tail -1)" "UP_TO_DATE"
run branch 'bad name; rm -rf x' >/dev/null; is "an unsafe branch name is refused" "$?" "2"
is "and the branch is unchanged"      "$(run branch)" "main"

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
