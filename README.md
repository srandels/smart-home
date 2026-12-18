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
esphome/                  ESPHome device configs
learning/                 weekly usage review that opens pull requests
docs/                     design, inventory, plans
```

## Rules for this repo

It is public. Never commit secrets, addresses, coordinates, residents' names,
network details, device serials or usage history. Secrets belong in `secrets.yaml`
on the hub, which is ignored by Git.
