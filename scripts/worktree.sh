#!/usr/bin/env bash
# One worktree per task, so sessions working at the same time never switch
# each other's branch. See CLAUDE.md.
#
#   scripts/worktree.sh <branch>          make .claude/worktrees/<branch> on a new
#                                         branch from the latest origin/main (or
#                                         on the branch, if it already exists)
#   scripts/worktree.sh --done <branch>   remove the worktree and delete the
#                                         branch if it has been merged
#
# Run from anywhere inside the repo or one of its worktrees. Prints the path.
set -eu

main="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")"

if [ "${1:-}" = "--done" ]; then
  branch="${2:?usage: worktree.sh --done <branch>}"
  git -C "$main" worktree remove "$main/.claude/worktrees/$branch"
  git -C "$main" branch -d "$branch" 2>/dev/null \
    || echo "kept branch $branch (not merged into main here)"
  exit 0
fi

branch="${1:?usage: worktree.sh <branch>}"
dir="$main/.claude/worktrees/$branch"
if [ ! -d "$dir" ]; then
  git -C "$main" fetch --quiet origin main 2>/dev/null || true
  if git -C "$main" show-ref --verify --quiet "refs/heads/$branch"; then
    git -C "$main" worktree add --quiet "$dir" "$branch"
  else
    base=origin/main
    git -C "$main" rev-parse --verify --quiet "$base" >/dev/null || base=main
    git -C "$main" worktree add --quiet -b "$branch" "$dir" "$base"
  fi
fi
# Local secrets are not in Git; link them so the worktree can reach the hub.
for f in .env esphome/secrets.yaml; do
  if [ -e "$main/$f" ] && [ ! -e "$dir/$f" ]; then
    mkdir -p "$(dirname "$dir/$f")"
    ln -s "$main/$f" "$dir/$f"
  fi
done
echo "$dir"
