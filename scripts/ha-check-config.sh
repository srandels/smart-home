#!/usr/bin/env bash
# Runs Home Assistant's own configuration check against the packages in this
# repo, inside the official Home Assistant image. Used by CI.
#
#   scripts/ha-check-config.sh [packages-dir]
#
# Unlike the check the hub runs before a reload, this one also fails on
# warnings: a wrong option inside one integration's section, an unknown
# integration, a package that cannot be merged. Those would otherwise go live
# without a rollback.
#
# HA_VERSION should match the hub (docs/as-built.md). Custom integrations the
# packages need are fetched at the versions installed on the hub.
set -u

HA_VERSION="${HA_VERSION:-2026.12.2}"
ADAPTIVE_LIGHTING_VERSION="${ADAPTIVE_LIGHTING_VERSION:-v1.35.1}"
PACKAGES="${1:-homeassistant/packages}"

work="$(mktemp -d)"
trap 'rm -rf "$work" 2>/dev/null || true' EXIT
mkdir -p "$work/config/custom_components"
cp -R "$PACKAGES" "$work/config/packages"
cat > "$work/config/configuration.yaml" <<'YAML'
default_config:

homeassistant:
  packages: !include_dir_named packages
YAML

git clone --quiet --depth 1 --branch "$ADAPTIVE_LIGHTING_VERSION" \
  https://github.com/basnijholt/adaptive-lighting.git "$work/al" || exit 2
cp -R "$work/al/custom_components/adaptive_lighting" "$work/config/custom_components/"

out="$(docker run --rm -v "$work/config:/config" \
  "ghcr.io/home-assistant/home-assistant:$HA_VERSION" \
  python -m homeassistant --script check_config --config /config 2>&1)"
code=$?
printf '%s\n' "$out"

if [ "$code" -ne 0 ]; then
  echo "ha-check-config: Home Assistant reported errors (exit $code)" >&2
  exit 1
fi
if printf '%s\n' "$out" | grep -qiE 'failed config|incorrect config|invalid config|integration error|platform error|setup of package|not found|cannot be merged'; then
  echo "ha-check-config: Home Assistant reported warnings" >&2
  exit 1
fi
echo "ha-check-config: ok"
