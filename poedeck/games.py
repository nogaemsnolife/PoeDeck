"""What differs between Path of Exile 1 and 2: poe.ninja endpoints and categories, price units, trade site paths,
the game data item descriptions come from."""
from __future__ import annotations

import re
from dataclasses import dataclass

CURRENCY = "Currency"   # the poe.ninja exchange type both games have; it also carries the divine rate


@dataclass(frozen=True)
class Game:
    code: str
    label: str
    ninja_api: str                               # poe.ninja economy API base
    categories: tuple[tuple[str, str], ...]      # (poe.ninja type, label); order of the settings dropdown
    exchange_categories: frozenset[str]          # served by the exchange endpoint, the rest by stash item overviews
    default_selected: tuple[str, ...]
    base_currency: str                           # poe.ninja currency id every price is converted to
    unit: str                                    # suffix of prices in base_currency
    base_items_url: str                          # RePoE game data export: item descriptions
    # trade site paths on TRADE_ORIGIN; {league} is url-quoted
    live_path: str
    fetch_path: str
    search_page_path: str
    whisper_path: str
    search_url_re: re.Pattern

    @property
    def category_label(self) -> dict[str, str]:
        return dict(self.categories)


POE1 = Game(
    code="poe1", label="PoE 1",
    ninja_api="https://poe.ninja/poe1/api/economy",
    categories=(
        (CURRENCY, "Currency"),
        ("Tattoo", "Tattoos"),
        ("Runegraft", "Runegrafts"),
        ("UniqueWeapon", "Unique Weapons"),
        ("UniqueArmour", "Unique Armours"),
        ("UniqueAccessory", "Unique Accessories"),
        ("UniqueFlask", "Unique Flasks"),
        ("UniqueJewel", "Unique Jewels"),
        ("UniqueMap", "Unique Maps"),
        ("UniqueRelic", "Unique Relics"),
        ("UniqueTincture", "Unique Tinctures"),
    ),
    exchange_categories=frozenset({CURRENCY, "Tattoo", "Runegraft", "Fragment"}),
    default_selected=tuple(f"{CURRENCY}:{c}" for c in ("divine", "exalted", "mirror", "ancient-orb", "annul",
                                                       "fracturing-orb", "sacred-orb")),
    base_currency="chaos", unit="c",
    base_items_url="https://repoe-fork.github.io/base_items.json",
    live_path="/api/trade/live/{league}/{search_id}",
    fetch_path="/api/trade/fetch/{what}?query={search_id}",
    search_page_path="/trade/search/{league}/{search_id}",
    whisper_path="/api/trade/whisper",
    search_url_re=re.compile(r"pathofexile\.com/trade/search/(?P<league>[^/?#]+)/(?P<id>[^/?#]+)"),
)

_POE2_CATEGORIES = (
    (CURRENCY, "Currency"),
    ("Fragments", "Fragments"),
    ("Runes", "Runes"),
    ("Essences", "Essences"),
    ("SoulCores", "Soul Cores"),
    ("Idols", "Idols"),
    ("Abyss", "Abyss"),
    ("Breach", "Breach"),
    ("Delirium", "Delirium"),
    ("Ritual", "Ritual"),
    ("Expedition", "Expedition"),
    ("Verisium", "Verisium"),
    ("UncutGems", "Uncut Gems"),
    ("LineageSupportGems", "Lineage Support Gems"),
)
# stash item overviews; PoE 2 type names are plural, unlike PoE 1's
_POE2_UNIQUES = (
    ("UniqueWeapons", "Unique Weapons"),
    ("UniqueArmours", "Unique Armours"),
    ("UniqueAccessories", "Unique Accessories"),
    ("UniqueFlasks", "Unique Flasks"),
    ("UniqueCharms", "Unique Charms"),
    ("UniqueJewels", "Unique Jewels"),
    ("UniqueSanctumRelics", "Unique Relics"),
    ("UniqueTablets", "Unique Tablets"),
)

POE2 = Game(
    code="poe2", label="PoE 2",
    ninja_api="https://poe.ninja/poe2/api/economy",
    categories=_POE2_CATEGORIES + _POE2_UNIQUES,
    exchange_categories=frozenset(t for t, _ in _POE2_CATEGORIES),
    default_selected=tuple(f"{CURRENCY}:{c}" for c in ("divine", "chaos", "annul", "mirror", "fracturing-orb",
                                                       "perfect-exalted-orb")),
    base_currency="exalted", unit="ex",
    base_items_url="https://repoe-fork.github.io/poe2/base_items.json",
    live_path="/api/trade2/live/poe2/{league}/{search_id}",
    fetch_path="/api/trade2/fetch/{what}?query={search_id}",
    search_page_path="/trade2/search/poe2/{league}/{search_id}",
    whisper_path="/api/trade2/whisper",
    search_url_re=re.compile(r"pathofexile\.com/trade2/search/poe2/(?P<league>[^/?#]+)/(?P<id>[^/?#]+)"),
)

GAMES: dict[str, Game] = {g.code: g for g in (POE1, POE2)}
