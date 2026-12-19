#!/usr/bin/env bash
# Tests scripts/worktree.sh and the main-checkout commit guard in a scratch repo.
set -u
here="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
fail=0
check() { if eval "$2"; then echo "ok   $1"; else echo "FAIL $1"; fail=1; fi; }

git init --quiet -b main "$tmp/repo"
cd "$tmp/repo" || exit 1
git config user.email t@example.com; git config user.name t
mkdir -p scripts .githooks esphome
cp "$here/scripts/worktree.sh" "$here/scripts/check-secrets.sh" scripts/
cp "$here/.githooks/pre-commit" "$here/.githooks/post-checkout" .githooks/
printf '.claude/\n.env\nesphome/secrets.yaml\n' > .gitignore
git add -A && git commit --quiet -m init
git config core.hooksPath .githooks
echo x > .env; echo y > esphome/secrets.yaml

dir="$(scripts/worktree.sh topic)"
check "prints the worktree path" '[ "$dir" = "$(pwd -P)/.claude/worktrees/topic" ] || [ "$dir" = "$PWD/.claude/worktrees/topic" ]'
check "worktree is on its branch" '[ "$(git -C "$dir" branch --show-current)" = topic ]'
check "main checkout still on main" '[ "$(git branch --show-current)" = main ]'
check "secrets are linked" '[ -L "$dir/.env" ] && [ -L "$dir/esphome/secrets.yaml" ]'
check "running again is harmless" '[ "$(scripts/worktree.sh topic)" = "$dir" ]'

echo a > a.txt; git add a.txt
check "commit in the main checkout is refused" '! git commit --quiet -m no 2>/dev/null'
git reset --quiet; rm a.txt
echo b > "$dir/b.txt"; git -C "$dir" add b.txt
check "commit in a worktree is allowed" 'git -C "$dir" commit --quiet -m yes'

git -C "$dir" reset --quiet --hard HEAD~1
scripts/worktree.sh --done topic >/dev/null
check "--done removes the worktree and branch" '[ ! -d "$dir" ] && ! git show-ref --verify --quiet refs/heads/topic'
exit $fail
