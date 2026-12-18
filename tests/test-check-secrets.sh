#!/usr/bin/env bash
# Tests for scripts/check-secrets.sh. Builds a throwaway Git repo for each case.
# The risky strings are assembled at run time so this file passes the check.
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
CHECK="$HERE/scripts/check-secrets.sh"
fails=0

ip="192.168"; ip="$ip.0.10"
ip10="10.0"; ip10="$ip10.0.5"
token="eyJ$(printf 'a%.0s' $(seq 1 120))"
key="$(printf 'Q%.0s' $(seq 1 43))="

new_repo() {
  d="$(mktemp -d)"
  git -C "$d" init -q
  git -C "$d" config user.email t@example.com
  git -C "$d" config user.name t
  echo "$d"
}

# expect <pass|fail> <name> <repo> [check args...]
expect() {
  want="$1"; name="$2"; repo="$3"; shift 3
  if (cd "$repo" && bash "$CHECK" "$@" >/dev/null 2>&1); then got=pass; else got=fail; fi
  if [ "$got" = "$want" ]; then echo "ok   - $name"; else echo "FAIL - $name (wanted $want, got $got)"; fails=$((fails+1)); fi
}

stage() { repo="$1"; file="$2"; content="$3"; mkdir -p "$repo/$(dirname "$file")"; printf '%s\n' "$content" > "$repo/$file"; git -C "$repo" add -f "$file"; }

r=$(new_repo); stage "$r" notes.md "nothing to see"
expect pass "clean file passes" "$r"

r=$(new_repo); stage "$r" notes.md "the hub is at $ip"
expect fail "private 192.168 address is refused" "$r"

r=$(new_repo); stage "$r" notes.md "the hub is at $ip10"
expect fail "private 10.x address is refused" "$r"

r=$(new_repo); stage "$r" notes.md "version 2026.12.2 and 8.8.8.8 are fine"
expect pass "version numbers and public addresses pass" "$r"

r=$(new_repo); stage "$r" notes.md "token: $token"
expect fail "long-lived token shape is refused" "$r"

r=$(new_repo); stage "$r" esphome/dial.yaml "key: \"$key\""
expect fail "32-byte base64 key is refused" "$r"

r=$(new_repo); stage "$r" esphome/secrets.example.yaml "api_encryption_key: \"$key\""
expect pass "placeholder key in secrets.example.yaml passes" "$r"

r=$(new_repo); stage "$r" esphome/secrets.yaml "wifi_ssid: x"
expect fail "a file named secrets.yaml is refused" "$r"

r=$(new_repo); stage "$r" .env "A=1"
expect fail "a file named .env is refused" "$r"

r=$(new_repo); stage "$r" notes.md "example $ip  # check-secrets: allow"
expect pass "a line marked allow passes" "$r"

# Only added lines count: an old line that is already committed is not re-checked.
r=$(new_repo); stage "$r" notes.md "fine"; git -C "$r" commit -qm one
printf 'fine\nstill fine\n' > "$r/notes.md"; git -C "$r" add notes.md
expect pass "an unrelated edit passes" "$r"

# Local list of private words (names, network name), kept outside the repo's files.
r=$(new_repo); mkdir -p "$r/.git/info"; echo "Zaphod" > "$r/.git/info/private-words"
stage "$r" notes.md "ask zaphod about it"
expect fail "a word from the private list is refused, any case" "$r"

# --all scans every tracked file, for CI.
r=$(new_repo); stage "$r" notes.md "the hub is at $ip"; git -C "$r" commit -qm one --no-verify
expect fail "--all finds a committed address" "$r" --all
r=$(new_repo); stage "$r" notes.md "fine"; git -C "$r" commit -qm one
expect pass "--all passes a clean repo" "$r" --all

[ "$fails" -eq 0 ] && echo "all passed" || { echo "$fails failed"; exit 1; }
