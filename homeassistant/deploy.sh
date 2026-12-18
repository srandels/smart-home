#!/bin/sh
# Keeps the hub's copy of this repo up to date. Run by Home Assistant from
# homeassistant/packages/deploy.yaml; it changes files only, and never reloads
# or restarts anything itself.
#
#   deploy.sh pull      fetch main and move to it. Last line of output is one of
#                       CLONED, UPDATED, UP_TO_DATE or SKIPPED_BAD.
#   deploy.sh rollback  go back to the commit before the last pull and remember
#                       the rejected commit so it is not pulled again.
#   deploy.sh changed   list the files the last pull changed.
#   deploy.sh commit    print the short hash of the commit now on the hub.
#
# The whole script is one function so that an update to this file while it is
# running cannot change what the running copy does.

REPO_URL="${REPO_URL:-https://github.com/srandels/smart-home.git}"
REPO_DIR="${REPO_DIR:-/config/repo}"
STATE_DIR="${STATE_DIR:-/config}"
PREV="$STATE_DIR/.repo_prev"
BAD="$STATE_DIR/.repo_bad"

g() { git -c safe.directory='*' -C "$REPO_DIR" "$@"; }

main() {
  case "${1:-}" in
    pull)
      if [ ! -d "$REPO_DIR/.git" ]; then
        git clone --quiet --branch main "$REPO_URL" "$REPO_DIR" || return 1
        rm -f "$PREV"
        echo CLONED
        return 0
      fi
      g fetch --quiet origin main || return 1
      new="$(g rev-parse origin/main)" || return 1
      old="$(g rev-parse HEAD)" || return 1
      if [ "$new" = "$old" ]; then echo UP_TO_DATE; return 0; fi
      if [ -f "$BAD" ] && [ "$new" = "$(cat "$BAD")" ]; then echo SKIPPED_BAD; return 0; fi
      g merge --quiet --ff-only origin/main || return 1
      echo "$old" > "$PREV"
      echo UPDATED
      ;;
    rollback)
      [ -s "$PREV" ] || { echo "nothing to roll back to" >&2; return 1; }
      g rev-parse HEAD > "$BAD" || return 1
      g reset --quiet --hard "$(cat "$PREV")" || return 1
      rm -f "$PREV"
      echo ROLLED_BACK
      ;;
    changed)
      [ -s "$PREV" ] || return 0
      g diff --name-only "$(cat "$PREV")" HEAD
      ;;
    commit)
      g rev-parse --short HEAD
      ;;
    *)
      echo "usage: deploy.sh pull|rollback|changed|commit" >&2
      return 2
      ;;
  esac
}

main "$@"
exit $?
