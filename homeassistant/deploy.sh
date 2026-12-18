#!/bin/sh
# Keeps the hub's copy of this repo up to date. Run by Home Assistant from
# homeassistant/packages/deploy.yaml; it changes files only, and never reloads
# or restarts anything itself.
#
#   deploy.sh pull      fetch main and move to it. Last line of output is one of
#                       CLONED, UPDATED, UP_TO_DATE or SKIPPED_BAD. UPDATED is
#                       also printed when an earlier pull was never confirmed,
#                       so a run that was interrupted gets checked again.
#   deploy.sh confirm   the pulled config was checked and loaded; stop treating
#                       it as pending.
#   deploy.sh rollback  go back to the last confirmed commit and remember the
#                       rejected commit so it is not pulled again.
#   deploy.sh changed   list the files changed since the last confirmed commit.
#   deploy.sh commit    print the short hash of the commit now on the hub.
#   deploy.sh branch [name]
#                       follow another branch instead of main, to try a change
#                       on the hub before it is merged. "branch main" goes
#                       back. With no name, print the branch being followed.
#
# .repo_branch holds the branch being followed when it is not main.
# .repo_prev holds the last confirmed commit while a pull is pending. It is
# written before the files move and is never overwritten by a later pull, so a
# rollback always lands on a commit that was checked.
#
# The hub's copy is never edited by hand, so pull uses a hard reset: a rewritten
# history or a stray local edit cannot block updates.
#
# The whole script is one function so that an update to this file while it is
# running cannot change what the running copy does.

REPO_URL="${REPO_URL:-https://github.com/srandels/smart-home.git}"
REPO_DIR="${REPO_DIR:-/config/repo}"
STATE_DIR="${STATE_DIR:-/config}"
PREV="$STATE_DIR/.repo_prev"
BAD="$STATE_DIR/.repo_bad"
BRANCH_FILE="$STATE_DIR/.repo_branch"
BRANCH="main"
[ -s "$BRANCH_FILE" ] && BRANCH="$(cat "$BRANCH_FILE")"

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
      g fetch --quiet origin "$BRANCH" || return 1
      new="$(g rev-parse FETCH_HEAD)" || return 1
      old="$(g rev-parse HEAD)" || return 1
      if [ "$new" = "$old" ]; then
        if [ -s "$PREV" ]; then echo UPDATED; else echo UP_TO_DATE; fi
        return 0
      fi
      if [ -f "$BAD" ] && [ "$new" = "$(cat "$BAD")" ]; then echo SKIPPED_BAD; return 0; fi
      [ -s "$PREV" ] || echo "$old" > "$PREV" || return 1
      g reset --quiet --hard "$new" || return 1
      echo UPDATED
      ;;
    confirm)
      rm -f "$PREV"
      echo CONFIRMED
      ;;
    rollback)
      [ -s "$PREV" ] || { echo "nothing to roll back to" >&2; return 1; }
      g rev-parse HEAD > "$BAD.tmp" && mv "$BAD.tmp" "$BAD" || return 1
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
    branch)
      if [ -z "${2:-}" ]; then echo "$BRANCH"; return 0; fi
      case "$2" in
        *[!A-Za-z0-9._/-]*|-*) echo "not a usable branch name" >&2; return 2 ;;
      esac
      if [ "$2" = "main" ]; then rm -f "$BRANCH_FILE"; else echo "$2" > "$BRANCH_FILE" || return 1; fi
      echo "BRANCH $2"
      ;;
    *)
      echo "usage: deploy.sh pull|confirm|rollback|changed|commit|branch [name]" >&2
      return 2
      ;;
  esac
}

main "$@"
exit $?
