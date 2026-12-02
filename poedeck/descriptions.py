"""Item descriptions ("Desecrates a Rare Amulet, Ring or Belt") from RePoE's export of the game data.

base_items.json (~8 MB per game) carries each base item's tooltip description in
properties.description. Only name -> description is kept, in a small per-game cache file that is
refreshed once it is older than DESCRIPTIONS_MAX_AGE_S. Items whose effect is a set of modifiers
(tattoos, runegrafts, lineage gems, many runes) have no description there.
"""
from __future__ import annotations

import json
import os
import time

from .config import DESCRIPTIONS_MAX_AGE_S, DESCRIPTIONS_PATH
from .format import plain_text
from .games import Game
from .ninja import http_get_json


def _path(game: Game) -> str:
    return DESCRIPTIONS_PATH.format(game=game.code)


def load_cached(game: Game) -> tuple[dict[str, str], bool]:
    """(name -> description, fresh); an empty dict and False when there is no usable cache."""
    try:
        with open(_path(game), "r", encoding="utf-8") as f:
            data = json.load(f)
        items = data["items"]
        return items, time.time() - float(data["fetched"]) < DESCRIPTIONS_MAX_AGE_S
    except (OSError, ValueError, KeyError, TypeError):
        return {}, False


def fetch(game: Game) -> dict[str, str]:
    """Download the game data, cache name -> description and return it. Runs in a worker thread; raises on errors."""
    items: dict[str, str] = {}
    # several base items can share a name (e.g. unreleased copies); a released one wins
    for base in sorted(http_get_json(game.base_items_url).values(), key=lambda b: b.get("release_state") != "released"):
        name = base.get("name")
        # the game breaks lines for its own tooltip width; the app wraps to its own
        text = " ".join(plain_text((base.get("properties") or {}).get("description") or "").split())
        if name and text and name not in items:
            items[name] = text
    tmp = _path(game) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"fetched": time.time(), "items": items}, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, _path(game))
    return items
