"""poe.ninja data layer for either game: leagues, exchange and unique prices, icons, local price history."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

from .config import HISTORY_KEEP_S, HISTORY_MIN_GAP_S, HTTP_TIMEOUT, ICON_DIR, USER_AGENT
from .games import CURRENCY, Game

LEAGUES_PATH = "/leagues"
EXCHANGE_PATH = "/exchange/current/overview?league={league}&type={type}"
ITEM_PATH = "/stash/current/item/overview?league={league}&type={type}"
IMAGE_HOST = "https://web.poecdn.com"  # currency image paths in the API are relative to this host


@dataclass
class Item:
    game: str           # Game.code
    key: str            # "<Category>:<id>", stable across refreshes, unique within its game
    category: str
    name: str
    sub: str            # secondary text: variant / link count
    group: str          # exchange categories: API category; uniques: base type
    price: float        # in the game's base_currency
    change_7d: float | None
    icon_url: str
    level_required: int = 0   # uniques: character level to use it; 0 when none or unknown

    @property
    def icon_file(self) -> str:
        safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in self.key.replace(":", "_"))
        return os.path.join(ICON_DIR, self.game, safe + ".png")


@dataclass
class Snapshot:
    game: str
    league: str
    divine_rate: float | None = None          # base_currency per divine
    items: dict[str, dict[str, Item]] = field(default_factory=dict)  # category -> key -> Item
    fetched: dict[str, float] = field(default_factory=dict)          # category -> timestamp
    updated_at: float = 0.0

    def get(self, key: str) -> Item | None:
        cat = key.split(":", 1)[0]
        return self.items.get(cat, {}).get(key)

    @property
    def history_scope(self) -> str:
        return f"{self.game}/{self.league}"


class History:
    """Local price history: "<game>/<league>" -> item key -> [[timestamp, price], ...] (oldest first).

    poe.ninja only exposes daily history, so short change windows are computed from the
    prices this app itself observed. The newest point survives restarts, so after a restart
    the change is measured against the last price seen in the previous session.
    """

    def __init__(self, path: str):
        self.path = path
        self.data: dict[str, dict[str, list[list[float]]]] = {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                # files before PoE 2 support are keyed by bare PoE 1 league names (which never contain "/")
                self.data = {k if "/" in k else f"poe1/{k}": v for k, v in raw.items()}
        except (OSError, json.JSONDecodeError):
            pass

    def record(self, scope: str, items: list[Item], ts: float) -> None:
        per_league = self.data.setdefault(scope, {})
        for it in items:
            pts = per_league.setdefault(it.key, [])
            if pts and ts - pts[-1][0] < HISTORY_MIN_GAP_S:
                continue
            pts.append([ts, it.price])
            # drop points older than the retention window, but always keep the newest of them
            # so a change can still be measured after a long pause or a restart
            cutoff = ts - HISTORY_KEEP_S
            while len(pts) > 1 and pts[1][0] < cutoff:
                pts.pop(0)
        self.save()

    def change(self, scope: str, key: str, price_now: float, window_s: int, now: float) -> tuple[float | None, bool]:
        """Return (percent change, approximate) against the stored point closest to `now - window_s`.

        The point recorded in the current refresh is ignored. If the closest point's age differs
        from the window by more than 20 %, `approximate` is True (rendered with a "~").
        """
        pts = self.data.get(scope, {}).get(key)
        if not pts:
            return None, False
        target = now - window_s
        candidates = [pt for pt in pts if pt[0] <= now - HISTORY_MIN_GAP_S]
        if not candidates:
            return None, False
        ref_ts, ref_price = min(candidates, key=lambda pt: abs(pt[0] - target))
        if ref_price <= 0:
            return None, False
        approx = abs((now - ref_ts) - window_s) > 0.2 * window_s
        return (price_now / ref_price - 1.0) * 100.0, approx

    def save(self) -> None:
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, separators=(",", ":"))
            os.replace(tmp, self.path)
        except OSError:
            pass


def http_get_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_leagues(game: Game) -> list[str]:
    data = http_get_json(game.ninja_api + LEAGUES_PATH)
    return [entry["name"] for entry in data if "name" in entry]


def pick_softcore_league(leagues: list[str]) -> str:
    """First league that is neither hardcore nor permanent = current softcore challenge league."""
    for name in leagues:
        if name.lower().startswith(("hardcore", "hc ")) or name in ("Standard", "Hardcore"):  # PoE 2: "HC ..."
            continue
        return name
    return "Standard"


def _core_rates(game: Game, core: dict, category: str) -> tuple[float, float | None]:
    """(factor from poe.ninja's primaryValue to the game's base currency, base currency per divine).

    Responses with a "core" quote primaryValue in a per-game primary currency (chaos for PoE 1,
    divine for PoE 2), with "rates": how many of each other core currency one primary buys.
    """
    primary, rates = core.get("primary"), core.get("rates", {})
    to_base = 1.0 if primary == game.base_currency else rates.get(game.base_currency)
    if not to_base:
        raise ValueError(f"poe.ninja gave no {game.base_currency} rate for {category}")
    divines_per_primary = 1.0 if primary == "divine" else rates.get("divine")
    return to_base, to_base / divines_per_primary if divines_per_primary else None


def fetch_exchange(game: Game, league: str, category: str) -> tuple[dict[str, Item], float | None]:
    """Items of an exchange category and the divine rate, both in the game's base currency."""
    data = http_get_json(game.ninja_api + EXCHANGE_PATH.format(league=urllib.parse.quote(league), type=category))
    meta = {it["id"]: it for it in data.get("items", [])}
    to_base, divine_rate = _core_rates(game, data.get("core", {}), category)

    items: dict[str, Item] = {}
    for raw in data.get("lines", []):
        cid = raw.get("id")
        if not cid:
            continue
        m = meta.get(cid, {})
        change = (raw.get("sparkline") or {}).get("totalChange")
        image = m.get("image", "")
        key = f"{category}:{cid}"
        items[key] = Item(
            game=game.code, key=key, category=category, name=m.get("name", cid), sub="",
            group=m.get("category", "Other"), price=float(raw.get("primaryValue") or 0.0) * to_base,
            change_7d=float(change) if change is not None else None,
            icon_url=(image if image.startswith("http") else IMAGE_HOST + image) if image else "",
        )
    return items, divine_rate


def fetch_currency(game: Game, league: str) -> tuple[dict[str, Item], float | None]:
    items, divine_rate = fetch_exchange(game, league, CURRENCY)
    if divine_rate is None and f"{CURRENCY}:divine" in items:
        divine_rate = items[f"{CURRENCY}:divine"].price
    return items, divine_rate


def fetch_category(game: Game, league: str, category: str) -> dict[str, Item]:
    """Any non-currency category, from whichever endpoint poe.ninja serves it on."""
    if category in game.exchange_categories:
        return fetch_exchange(game, league, category)[0]
    return fetch_uniques(game, league, category)


def fetch_uniques(game: Game, league: str, category: str) -> dict[str, Item]:
    """Stash item overviews. PoE 2's carry a "core" and primaryValue like the exchange; PoE 1's quote
    chaosValue, which is PoE 1's base currency."""
    data = http_get_json(game.ninja_api + ITEM_PATH.format(league=urllib.parse.quote(league), type=category))
    core = data.get("core")
    to_base = _core_rates(game, core, category)[0] if core else None
    items: dict[str, Item] = {}
    for raw in data.get("lines", []):
        did = raw.get("detailsId")
        if not did:
            continue
        bits = []
        if raw.get("variant"):
            bits.append(str(raw["variant"]))
        links = raw.get("links")
        if isinstance(links, int) and links >= 5:
            bits.append(f"{links}L")
        if raw.get("corrupted"):  # PoE 2 lists corrupted copies separately
            bits.append("corrupted")
        change = (raw.get("sparkLine") or {}).get("totalChange")
        price = float(raw.get("primaryValue") or 0.0) * to_base if to_base else float(raw.get("chaosValue") or 0.0)
        key = f"{category}:{did}"
        items[key] = Item(
            game=game.code, key=key, category=category, name=raw.get("name", did), sub=" · ".join(bits),
            group=raw.get("baseType") or "", price=price,
            change_7d=float(change) if change is not None else None, icon_url=raw.get("icon") or "",
            level_required=int(raw.get("levelRequired") or 0),
        )
    return items


def download_icons(items: list[Item]) -> int:
    """Download icons that are not cached yet. Returns how many were fetched. Runs in a worker thread."""
    fetched = 0
    for it in items:
        if not it.icon_url or os.path.exists(it.icon_file):
            continue
        try:
            os.makedirs(os.path.dirname(it.icon_file), exist_ok=True)
            req = urllib.request.Request(it.icon_url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
                data = resp.read()
            tmp = it.icon_file + ".part"
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, it.icon_file)
            fetched += 1
        except (urllib.error.URLError, OSError):
            continue
    return fetched


def describe_error(e: Exception) -> str:
    if isinstance(e, urllib.error.HTTPError):
        return f"HTTP {e.code}"
    if isinstance(e, urllib.error.URLError):
        return f"network: {getattr(e, 'reason', e)}"
    return f"{type(e).__name__}: {e}"
