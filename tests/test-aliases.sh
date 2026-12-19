#!/usr/bin/env bash
# Tests for homeassistant/aliases.py: reading the file, working out changes,
# and signing a token. Nothing here talks to a hub.
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
exec python3 - "$HERE" <<'PY'
import base64, hashlib, hmac, json, sys
sys.path.insert(0, sys.argv[1] + "/homeassistant")
import aliases as a

fails = 0
def is_(name, got, want):
    global fails
    if got == want:
        print(f"ok   - {name}")
    else:
        print(f"FAIL - {name} (wanted {want!r}, got {got!r})")
        fails += 1

def bad(name, data):
    try:
        a.validate(data)
    except a.BadFile:
        is_(name, True, True)
    else:
        is_(name, "accepted", "refused")

# Reading the file
is_("empty file is fine", a.validate(None), {"entities": {}, "areas": {}, "floors": {}, "not_yet": []})
bad("not_yet must name something in the file", {"not_yet": ["light.x"]})
is_("names are trimmed", a.validate({"areas": {"kitchen": [" cookhouse "]}})["areas"],
    {"kitchen": ["cookhouse"]})
bad("unknown section refused", {"rooms": {"kitchen": ["x"]}})
bad("entity without a domain refused", {"entities": {"trees": ["x"]}})
bad("empty list refused", {"areas": {"kitchen": []}})
bad("a name given twice refused", {"entities": {"switch.a": ["Tree"], "light.b": ["tree"]}})
bad("blank name refused", {"areas": {"kitchen": [""]}})
try:
    import yaml
except ImportError:
    print("skip - repo aliases.yaml (no PyYAML here)")
else:
    with open(sys.argv[1] + "/homeassistant/aliases.yaml") as f:
        real = a.validate(yaml.safe_load(f))
    is_("the repo's aliases.yaml is valid", "switch.christmas_trees_show" in real["entities"], True)

# Working out changes
desired = {"entities": {"switch.trees": ["Trees"]}, "areas": {"patio": ["yard"]}, "floors": {}}
current = {"entities": {"switch.trees": [None]}, "areas": {"patio": []}, "floors": {}}
is_("new aliases are set, with the entity's own name kept first",
    a.plan(desired, current, {}),
    [("SET", "entities", "switch.trees", [None, "Trees"]), ("SET", "areas", "patio", ["yard"])])
current = {"entities": {"switch.trees": [None, "Trees"]}, "areas": {"patio": ["yard"]}, "floors": {}}
is_("matching aliases are left alone", [s[0] for s in a.plan(desired, current, {})],
    ["CURRENT", "CURRENT"])
is_("area alias order does not matter",
    a.plan({"areas": {"p": ["a", "b"]}}, {"areas": {"p": ["b", "a"]}}, {}),
    [("CURRENT", "areas", "p", None)])
is_("an item not on the hub is reported",
    a.plan({"entities": {"switch.gone": ["x"]}}, {"entities": {}}, {}),
    [("MISSING", "entities", "switch.gone", None)])
is_("an item listed as not_yet is waited for, not reported",
    a.plan({"entities": {"light.soon": ["x"]}, "not_yet": ["light.soon"]}, {"entities": {}}, {}),
    [("WAITING", "entities", "light.soon", None)])
is_("a not_yet item that has appeared gets its aliases",
    a.plan({"entities": {"light.soon": ["x"]}, "not_yet": ["light.soon"]}, {"entities": {"light.soon": [None]}}, {}),
    [("SET", "entities", "light.soon", [None, "x"])])
is_("an item taken out of the file is cleared",
    a.plan({"entities": {}}, {"entities": {"switch.old": [None, "Old"]}, "areas": {"p": ["x"]}},
           {"entities": ["switch.old"], "areas": ["p"]}),
    [("CLEARED", "entities", "switch.old", [None]), ("CLEARED", "areas", "p", [])])
is_("aliases never set from the file are left alone",
    a.plan({}, {"areas": {"p": ["set by hand"]}}, {}), [])

# Signing a token
auth = {"data": {
    "users": [{"id": "u1", "is_active": True}, {"id": "u2", "is_active": False}],
    "refresh_tokens": [
        {"id": "r0", "user_id": "u1", "token_type": "normal", "client_name": "Voice aliases", "jwt_key": "k0"},
        {"id": "r2", "user_id": "u2", "token_type": "long_lived_access_token", "client_name": "Voice aliases", "jwt_key": "k2"},
        {"id": "r1", "user_id": "u1", "token_type": "long_lived_access_token", "client_name": "Voice aliases", "jwt_key": "k1"},
    ]}}
tok = a.sign_token(auth, now=1000)
head, body, sig = tok.split(".")
pad = lambda s: s + "=" * (-len(s) % 4)
is_("token names the long-lived token of an active user",
    json.loads(base64.urlsafe_b64decode(pad(body))), {"iss": "r1", "iat": 1000, "exp": 1300})
want = base64.urlsafe_b64encode(hmac.new(b"k1", f"{head}.{body}".encode(), hashlib.sha256).digest()).rstrip(b"=").decode()
is_("token is signed with that token's key", sig, want)
is_("no token without a matching long-lived token", a.sign_token({"data": {}}), None)
try:
    import jwt
except ImportError:
    print("skip - PyJWT check (not installed here)")
else:
    is_("PyJWT, as Home Assistant uses it, accepts the token",
        jwt.decode(a.sign_token(auth), "k1", algorithms=["HS256"])["iss"], "r1")

sys.exit(1 if fails else 0)
PY
