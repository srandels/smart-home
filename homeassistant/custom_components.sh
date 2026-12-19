#!/bin/sh
# Installs the community integrations listed in custom_components.txt into
# /config/custom_components. Run by Home Assistant from
# homeassistant/packages/deploy.yaml after a deploy; it changes files only.
#
# Each download must match the pinned sha256 or nothing is changed. An
# integration already at its pinned tag is left alone. Output has one line per
# integration: INSTALLED <domain> <tag>, CURRENT <domain> <tag> or
# FAILED <domain> <reason>. Exits 1 if any failed.
#
# Home Assistant only loads new or changed integration code when it restarts,
# so an INSTALLED line means a restart is needed.

LIST="${LIST:-$(dirname "$0")/custom_components.txt}"
DEST="${DEST:-/config/custom_components}"

main() {
  status=0
  mkdir -p "$DEST" || return 1
  while read -r domain tag url sha; do
    case "$domain" in ''|'#'*) continue ;; esac
    case "$domain" in *[!a-z0-9_]*) echo "FAILED $domain bad name"; status=1; continue ;; esac
    if [ "$(cat "$DEST/$domain/.pinned_tag" 2>/dev/null)" = "$tag" ]; then
      echo "CURRENT $domain $tag"; continue
    fi
    if install_one "$domain" "$tag" "$url" "$sha"; then
      echo "INSTALLED $domain $tag"
    else
      status=1
    fi
  done < "$LIST"
  return $status
}

install_one() { # install_one <domain> <tag> <url> <sha256>
  work="$(mktemp -d)" || { echo "FAILED $1 no temp dir"; return 1; }
  if ! curl -fsSL --max-time 120 -o "$work/src.tar.gz" "$3"; then
    echo "FAILED $1 download"; rm -rf "$work"; return 1
  fi
  got="$(sha256sum "$work/src.tar.gz" | cut -d' ' -f1)"
  if [ "$got" != "$4" ]; then
    echo "FAILED $1 checksum $got"; rm -rf "$work"; return 1
  fi
  mkdir "$work/x" && tar -xzf "$work/src.tar.gz" -C "$work/x" || {
    echo "FAILED $1 unpack"; rm -rf "$work"; return 1; }
  src="$(find "$work/x" -type d -path "*/custom_components/$1" | head -1)"
  if [ -z "$src" ] || [ ! -f "$src/manifest.json" ]; then
    echo "FAILED $1 not in archive"; rm -rf "$work"; return 1
  fi
  echo "$2" > "$src/.pinned_tag"
  # Copy beside the old one, then swap, so a failure never leaves half a copy.
  rm -rf "$DEST/.$1.new" "$DEST/.$1.old"
  cp -R "$src" "$DEST/.$1.new" || { echo "FAILED $1 copy"; rm -rf "$work" "$DEST/.$1.new"; return 1; }
  [ -e "$DEST/$1" ] && mv "$DEST/$1" "$DEST/.$1.old"
  mv "$DEST/.$1.new" "$DEST/$1" || { echo "FAILED $1 swap"; rm -rf "$work"; return 1; }
  rm -rf "$DEST/.$1.old" "$work"
  return 0
}

main "$@"
exit $?
