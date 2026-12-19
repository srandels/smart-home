# smart-home

Configuration and tooling for a Home Assistant house that follows daylight, responds
to presence, reacts to media, and proposes its own improvements for a human to approve.

- [Design](docs/superpowers/specs/2026-12-17-smart-home-design.md)
- [Inventory](docs/inventory.md)
- [As built](docs/as-built.md)
- [Build plan](docs/superpowers/plans/2026-12-18-smart-home-build.md)

## Layout

```
homeassistant/packages/   Home Assistant YAML packages, one per feature
homeassistant/aliases.yaml  extra names for voice: devices, scenes, rooms, floors
esphome/                  ESPHome device configs
learning/                 weekly usage review that opens pull requests
docs/                     design, inventory, plans
scripts/                  checks that keep private details out of the repo
tests/                    tests for the scripts, run by CI
```

## Rules for this repo

It is public. Never commit secrets, addresses, coordinates, residents' names,
network details, device serials or usage history. Secrets belong in `secrets.yaml`
on the hub, which is ignored by Git.

After cloning, turn on the commit check once:

```
git config core.hooksPath .githooks
```

It refuses a commit that contains an access token, a private network address, a
device key, a `secrets.yaml` or `.env` file, or any word you list in
`.git/info/private-words` (one per line: names, the network name). That list
stays on your computer. CI runs the same check, the script tests, a YAML parse and
Home Assistant's own configuration check on every pull request.
