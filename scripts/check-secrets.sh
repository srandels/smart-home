#!/usr/bin/env bash
# Refuses changes that would put private details into this public repo.
#
#   scripts/check-secrets.sh          check what is staged (used by the commit hook)
#   scripts/check-secrets.sh --all    check every tracked file (used by CI)
#
# It looks for:
#   - Home Assistant long-lived tokens
#   - private network addresses
#   - 32-byte base64 keys, except the placeholder in secrets.example.yaml
#   - files named secrets.yaml or .env
#   - any word listed in .git/info/private-words (one per line; names, the
#     network name and so on). That file never leaves this computer.
#
# A line that genuinely needs an example can end with: check-secrets: allow
# Findings name the file and the rule, never the matched text.
set -u

mode="${1:---staged}"
found=0

report() { echo "check-secrets: $1: $2" >&2; found=1; }

if [ "$mode" = "--all" ]; then
  files="$(git ls-files)"
else
  files="$(git diff --cached --name-only --diff-filter=ACMR)"
fi

words_file="$(git rev-parse --git-common-dir 2>/dev/null)/info/private-words"

# Lines to inspect for one file: everything in --all mode, added lines otherwise.
lines_of() {
  if [ "$mode" = "--all" ]; then
    git show ":$1" 2>/dev/null || cat "$1"
  else
    git diff --cached -U0 --no-color -- "$1" | grep -E '^\+' | grep -vE '^\+\+\+ '
  fi
}

old_ifs="$IFS"; IFS='
'
for f in $files; do
  base="$(basename "$f")"
  case "$base" in
    secrets.yaml|.env|.env.*) report "$f" "this file must never be committed" ;;
  esac

  text="$(lines_of "$f" | grep -vF 'check-secrets: allow' | LC_ALL=C grep -aI '' || true)"
  [ -z "$text" ] && continue

  if printf '%s\n' "$text" | grep -qE 'eyJ[A-Za-z0-9_-]{100,}'; then
    report "$f" "looks like an access token"
  fi
  if printf '%s\n' "$text" | grep -qE '(^|[^0-9.])(10\.[0-9]{1,3}|192\.168|172\.(1[6-9]|2[0-9]|3[01]))\.[0-9]{1,3}\.[0-9]{1,3}([^0-9.]|$)'; then
    report "$f" "contains a private network address"
  fi
  if [ "$base" != "secrets.example.yaml" ] && printf '%s\n' "$text" | grep -qE '(^|[^A-Za-z0-9+/])[A-Za-z0-9+/]{43}=([^A-Za-z0-9+/=]|$)'; then
    report "$f" "looks like a 32-byte key"
  fi
  if [ -s "$words_file" ] && printf '%s\n' "$text" | grep -qiwF -f "$words_file"; then
    report "$f" "contains a word from the private list"
  fi
done
IFS="$old_ifs"

if [ "$found" -ne 0 ]; then
  echo "check-secrets: refused. Remove the detail, or mark a deliberate example with 'check-secrets: allow'." >&2
  exit 1
fi
