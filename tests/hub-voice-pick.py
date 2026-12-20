#!/usr/bin/env python3
"""Checks script.voice_music_pick on the live hub (not run in CI).

    set -a && . ./.env && set +a && python3 tests/hub-voice-pick.py

Deploy the branch to the hub first (shell_command.config_branch). The script
only searches, so nothing is played. The answers come from Spotify's search
and the library on the hub, so a case can drift when those change.
"""
import json
import os
import sys
import urllib.request

HUB = os.environ.get("HA_URL", "http://homeassistant.local")
PLAYER = "media_player.kef_music_assistant"

# (phrase, expected type, words the label must contain). "spotify" is a
# playlist made by Spotify itself, "stranger" one made by anybody else.
CASES = [
    # Misheard or misspelt titles: the song by the artist most results agree on,
    # not a stranger's playlist that happens to have the misspelt name.
    ("Gangsters Paradise", "track", "Gangsta's Paradise by Coolio"),
    ("gangsta paradise", "track", "Gangsta's Paradise by Coolio"),
    # A stranger's playlist of exactly the spoken name loses to songs and to
    # Spotify's own playlists, unless a playlist was asked for.
    ("workout", "spotify", "Workout"),
    ("Gangsters Paradise remixes", "track", ""),
    ("the playlist Gangsters Paradise remixes", "stranger", "Gangsters paradise remixes"),
    ("Gangsters Paradise remixes playlist", "stranger", "Gangsters paradise remixes"),
    # "my ..." and "our ..." mean the library only when a playlist there is
    # called that; otherwise the words are part of a title.
    ("my way", "track", "My Way by Frank Sinatra"),
    ("my girl", "track", "My Girl"),
    ("our house", "", "Our House"),
    ("my heart will go on", "track", "My Heart Will Go On by C"),
    ("my liked songs", "playlist", "Liked Songs"),
    ("my favorites", "playlist", "Liked Songs"),
    ("my Discover Weekly", "playlist", "Discover Weekly"),
    # Unchanged by those rules
    ("gangstas paradise", "track", "Gangsta's Paradise by Coolio"),
    ("Miles Davis", "artist", "Miles Davis"),
    ("Kind of Blue", "album", "Kind of Blue by Miles Davis"),
    ("So What by Miles Davis", "track", "So What"),
    ("Bohemian Rhapsody", "track", "Bohemian Rhapsody by Queen"),
    ("Hey Jude", "track", "by The Beatles"),
    # A name that is both a song and an album by the artist meant: the song,
    # unless the album is asked for. An exact album beats a near song.
    ("Thriller", "track", "Thriller by Michael Jackson"),
    ("the album Thriller", "album", "Thriller by Michael Jackson"),
    ("Thriller album", "album", "Thriller by Michael Jackson"),
    ("Rumours", "album", "Rumours by Fleetwood Mac"),
    ("the album Rumours by Fleetwood Mac", "album", "Rumours by Fleetwood Mac"),
    ("Rumours by Fleetwood Mac", "album", "Rumours by Fleetwood Mac"),
    ("Thriller by Michael Jackson", "track", "Thriller by Michael Jackson"),
    ("Beatles songs", "artist", "The Beatles"),
    ("the album Rumours", "album", "Rumours by Fleetwood Mac"),
    ("jazz", "spotify", "Jazz"),
    ("some jazz", "playlist", "Jazz"),
    ("classical music", "playlist", "Classical"),
    ("something like Miles Davis", "artist", "Miles Davis radio"),
    ("Discover Weekly", "playlist", "Discover Weekly"),
]


def pick(phrase):
    req = urllib.request.Request(
        f"{HUB}/api/services/script/voice_music_pick?return_response",
        data=json.dumps({"phrase": phrase, "shuffle": False, "player": PLAYER}).encode(),
        headers={"Authorization": f"Bearer {os.environ['HA_TOKEN']}",
                 "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)["service_response"]


def main() -> int:
    bad = 0
    for phrase, kind, words in CASES:
        try:
            got = pick(phrase)
        except Exception as err:  # noqa: BLE001 - report and count
            got = {"label": f"error: {err}"}
        made = "/playlist/37i9dQZF" in got.get("uri", "")
        is_kind = {"": True, "spotify": got.get("type") == "playlist" and made,
                   "stranger": got.get("type") == "playlist" and not made}.get(
                       kind, got.get("type") == kind)
        ok = is_kind and words.lower() in got.get("label", "").lower()
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {phrase!r} -> {got.get('type')}: {got.get('label')!r}"
              f" (want {kind or 'any'}: ...{words}...)")
    print(f"{len(CASES)} cases, {bad} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
