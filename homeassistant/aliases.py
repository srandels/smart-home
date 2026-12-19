#!/usr/bin/env python3
"""Make the hub's voice aliases match homeassistant/aliases.yaml.

Run by Home Assistant from homeassistant/packages/deploy.yaml after a deploy.
It talks to the hub's own websocket API, because aliases live in the entity,
area and floor registries, which no YAML option can set.

Output has one line per item it touched or checked:
  SET <kind> <id>         aliases changed to match the file
  CURRENT <kind> <id>     already matched
  CLEARED <kind> <id>     no longer in the file; the aliases it was given are gone
  MISSING <kind> <id>     in the file but not on the hub (a typo?)
  WAITING <kind> <id>     not on the hub, and listed under not_yet in the file
  FAILED <kind> <id|-> <reason>
Exits 1 if anything is MISSING or FAILED.

Sign-in: on the hub it uses the long-lived access token named "Voice aliases"
(made once in the owner's profile). It never reads or stores that token. It
reads the token's signing key from Home Assistant's auth storage and signs a
five-minute access token from it, which is how Home Assistant itself turns a
long-lived token into an access token. Off the hub, set HA_TOKEN and
ALIASES_URL (ws://host/api/websocket) instead.

Which items were set from the file is kept in /config/.aliases_managed.json,
so an item taken out of the file can be cleared without touching aliases that
were only ever set on the hub.
"""

import base64
import hashlib
import hmac
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ALIASES_FILE = os.environ.get("ALIASES_FILE", os.path.join(HERE, "aliases.yaml"))
STATE_FILE = os.environ.get("ALIASES_STATE_FILE", "/config/.aliases_managed.json")
AUTH_FILE = os.environ.get("ALIASES_AUTH_FILE", "/config/.storage/auth")
TOKEN_NAME = "Voice aliases"
URLS = os.environ.get(
    "ALIASES_URL", "ws://127.0.0.1:8123/api/websocket ws://127.0.0.1:80/api/websocket"
).split()

# kind -> (registry, id field). Entities keep None at the front of their alias
# list: it stands for the entity's own name.
KINDS = {
    "entities": ("entity_registry", "entity_id"),
    "areas": ("area_registry", "area_id"),
    "floors": ("floor_registry", "floor_id"),
}


class BadFile(Exception):
    pass


def validate(data):
    """Check the parsed aliases file. Returns {kind: {id: [alias, ...]}}."""
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise BadFile("the file must be a mapping of entities, areas and floors")
    unknown = set(data) - set(KINDS) - {"not_yet"}
    if unknown:
        raise BadFile(f"unknown section {sorted(unknown)[0]!r}")
    out = {}
    seen = {}
    for kind in KINDS:
        items = data.get(kind) or {}
        if not isinstance(items, dict):
            raise BadFile(f"{kind} must be a mapping of IDs to lists of names")
        out[kind] = {}
        for key, names in items.items():
            if not isinstance(key, str) or not key:
                raise BadFile(f"{kind}: bad ID {key!r}")
            if kind == "entities" and "." not in key:
                raise BadFile(f"entities: {key!r} is not an entity ID")
            if not isinstance(names, list) or not names:
                raise BadFile(f"{kind}.{key}: give a list of one or more names")
            clean = []
            for name in names:
                if not isinstance(name, str) or not name.strip():
                    raise BadFile(f"{kind}.{key}: every alias must be text")
                name = name.strip()
                folded = (kind, name.casefold())
                if folded in seen:
                    raise BadFile(f"{name!r} is given to both {seen[folded]} and {key}")
                seen[folded] = key
                clean.append(name)
            out[kind][key] = clean
    not_yet = data.get("not_yet") or []
    if not isinstance(not_yet, list) or not all(isinstance(i, str) for i in not_yet):
        raise BadFile("not_yet must be a list of IDs")
    listed = {key for kind in KINDS for key in out[kind]}
    for key in not_yet:
        if key not in listed:
            raise BadFile(f"not_yet: {key!r} has no aliases in this file")
    out["not_yet"] = list(not_yet)
    return out


def wanted(kind, names):
    """The alias list the registry should hold for these names."""
    if kind == "entities":
        return [None] + list(names)
    return list(names)


def same(kind, have, want):
    if kind == "entities":
        return list(have) == list(want)
    return sorted(have) == sorted(want)  # areas and floors are unordered sets


def plan(desired, current, managed):
    """Work out what to change.

    desired: {kind: {id: [names]}} from the file.
    current: {kind: {id: aliases}} on the hub; an ID that is not on the hub is
             absent.
    managed: {kind: [ids]} set from the file on an earlier run.
    Returns a list of (action, kind, id, aliases), action one of SET, CURRENT,
    CLEARED, MISSING, WAITING. aliases is None except for SET and CLEARED.
    """
    steps = []
    not_yet = set(desired.get("not_yet", []))
    for kind in KINDS:
        have = current.get(kind, {})
        for key, names in desired.get(kind, {}).items():
            if key not in have:
                steps.append(("WAITING" if key in not_yet else "MISSING", kind, key, None))
                continue
            want = wanted(kind, names)
            if same(kind, have[key], want):
                steps.append(("CURRENT", kind, key, None))
            else:
                steps.append(("SET", kind, key, want))
        for key in managed.get(kind, []):
            if key in desired.get(kind, {}) or key not in have:
                continue
            empty = wanted(kind, [])
            if not same(kind, have[key], empty):
                steps.append(("CLEARED", kind, key, empty))
    return steps


def b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def sign_token(auth, name=TOKEN_NAME, now=None):
    """A short-lived access token from the named long-lived token's key.

    auth is Home Assistant's parsed .storage/auth.
    """
    now = int(time.time() if now is None else now)
    data = auth.get("data", {})
    users = {u["id"]: u for u in data.get("users", [])}
    for rt in data.get("refresh_tokens", []):
        if rt.get("token_type") != "long_lived_access_token" or rt.get("client_name") != name:
            continue
        user = users.get(rt.get("user_id"), {})
        if not user.get("is_active", False):
            continue
        header = b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
        body = b64(json.dumps({"iss": rt["id"], "iat": now, "exp": now + 300}, separators=(",", ":")).encode())
        signing = f"{header}.{body}".encode()
        sig = hmac.new(rt["jwt_key"].encode(), signing, hashlib.sha256).digest()
        return f"{header}.{body}.{b64(sig)}"
    return None


def load_managed():
    try:
        with open(STATE_FILE) as f:
            data = json.load(f)
        return {k: list(v) for k, v in data.items() if k in KINDS}
    except (OSError, ValueError):
        return {}


def save_managed(managed):
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(managed, f, indent=1, sort_keys=True)
    os.replace(tmp, STATE_FILE)


async def run(desired):
    import asyncio

    import aiohttp  # in Home Assistant's own Python

    token = os.environ.get("HA_TOKEN")
    if not token:
        try:
            with open(AUTH_FILE) as f:
                token = sign_token(json.load(f))
        except (OSError, ValueError, KeyError) as err:
            print(f"FAILED auth - cannot read the hub's auth storage: {err}")
            return 1
    if not token:
        print(f'FAILED auth - no active long-lived token named "{TOKEN_NAME}" on the hub')
        return 1

    async with aiohttp.ClientSession() as http:
        ws = None
        for url in URLS:
            try:
                ws = await asyncio.wait_for(http.ws_connect(url), 10)
                break
            except (aiohttp.ClientError, OSError, asyncio.TimeoutError):
                continue
        if ws is None:
            print("FAILED connect - the hub's websocket API did not answer")
            return 1

        msg_id = 0

        async def call(payload):
            nonlocal msg_id
            msg_id += 1
            await ws.send_json({"id": msg_id, **payload})
            while True:
                reply = await ws.receive_json(timeout=30)
                if reply.get("id") == msg_id and reply.get("type") == "result":
                    return reply

        await ws.receive_json(timeout=10)  # auth_required
        await ws.send_json({"type": "auth", "access_token": token})
        if (await ws.receive_json(timeout=10)).get("type") != "auth_ok":
            print("FAILED auth - the hub refused the token")
            return 1

        current = {"entities": {}}
        managed = load_managed()
        wanted_entities = set(desired["entities"]) | set(managed.get("entities", []))
        for entity_id in sorted(wanted_entities):
            reply = await call({"type": "config/entity_registry/get", "entity_id": entity_id})
            if reply.get("success"):
                current["entities"][entity_id] = reply["result"].get("aliases") or []
        for kind in ("areas", "floors"):
            registry, field = KINDS[kind]
            reply = await call({"type": f"config/{registry}/list"})
            if not reply.get("success"):
                print(f"FAILED {kind} - - could not list them")
                return 1
            current[kind] = {r[field]: r.get("aliases") or [] for r in reply["result"]}

        status = 0
        still = {k: [] for k in KINDS}
        for action, kind, key, aliases in plan(desired, current, managed):
            registry, field = KINDS[kind]
            if action in ("SET", "CLEARED"):
                reply = await call(
                    {"type": f"config/{registry}/update", field: key, "aliases": aliases}
                )
                if not reply.get("success"):
                    err = reply.get("error", {}).get("message", "update refused")
                    print(f"FAILED {kind} {key} {err}")
                    status = 1
                    still[kind].append(key)  # try again next time
                    continue
            elif action == "MISSING":
                status = 1
            print(f"{action} {kind} {key}")
            if action != "CLEARED":
                still[kind].append(key)
        await ws.close()

    save_managed({k: sorted(set(v)) for k, v in still.items()})
    return status


def main():
    import asyncio

    import yaml

    try:
        with open(ALIASES_FILE) as f:
            desired = validate(yaml.safe_load(f))
    except (OSError, yaml.YAMLError, BadFile) as err:
        print(f"FAILED file - {err}")
        return 1
    return asyncio.run(run(desired))


if __name__ == "__main__":
    sys.exit(main())
