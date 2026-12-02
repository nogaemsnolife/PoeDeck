"""Farming overviews shown as extra pages of the main window (PoE 1 only, so prices are chaos).

NM boss rush: Nightmare Map price against the uber fragments each Nightmare map area can drop.
Area -> fragment table from https://www.poewiki.net/wiki/Nightmare_Map (3.28+: each boss drops
only the fragments of the pinnacle bosses in its quadrant).

Maven invitations: what a guardian chain costs against the fragments it drops.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from .ninja import Item, Snapshot

MAP_CATEGORY = "Map"             # poe.ninja stash overview type holding the Nightmare and guardian maps
FRAGMENT_CATEGORY = "Fragment"   # poe.ninja exchange type holding all the fragments priced here
CATEGORIES = (MAP_CATEGORY, FRAGMENT_CATEGORY)  # every farm page prices from these two


def items_by_name(snap: Snapshot, category: str) -> dict[str, Item]:
    return {it.name: it for it in snap.items.get(category, {}).values()}


# -- NM boss rush ---------------------------------------------------------------------------------
NM_MAP_NAME = "Nightmare Map"

# fragments dropped per map: 1-3, each count equally likely (wiki: 1-3 at ordinary quantity; item
# quantity is gone in the Covens league, so its higher breakpoints are not modelled)
NM_FRAGMENTS_MIN, NM_FRAGMENTS_MAX = 1, 3


def nm_fragments_avg() -> float:
    return (NM_FRAGMENTS_MIN + NM_FRAGMENTS_MAX) / 2


# (area, [(fragment, pinnacle boss it opens)])
NM_AREAS: list[tuple[str, list[tuple[str, str]]]] = [
    ("Abomination", [("Awakening Fragment", "Sirus"), ("Reality Fragment", "Maven")]),
    ("Citadel", [("Cosmic Fragment", "Shaper"), ("Synthesising Fragment", "Venarius")]),
    ("Fortress", [("Decaying Fragment", "Uber Elder"), ("Synthesising Fragment", "Venarius")]),
    ("Sanctuary", [("Lonely Fragment", "Neglect"), ("Traumatic Fragment", "Fear"),
                   ("Reverent Fragment", "Dread")]),
    ("Ziggurat", [("Blazing Fragment", "Exarch"), ("Devouring Fragment", "Eater")]),
]


def nightmare_map(snap: Snapshot) -> Item | None:
    return items_by_name(snap, MAP_CATEGORY).get(NM_MAP_NAME)


def nm_items(snap: Snapshot) -> list[Item]:
    frags = items_by_name(snap, FRAGMENT_CATEGORY)
    items = [nightmare_map(snap)] + [frags.get(f) for _, fr in NM_AREAS for f, _ in fr]
    return [it for it in items if it is not None]


def area_value(prices: list[float]) -> float:
    """Expected fragment value of one map, assuming each of the area's fragments is equally likely."""
    return sum(prices) / len(prices) * nm_fragments_avg() if prices else 0.0


# -- Maven invitations ----------------------------------------------------------------------------
@dataclass(frozen=True)
class Stake:
    """An item spent or dropped per run, with its expected count."""
    name: str
    category: str
    count: float


@dataclass(frozen=True)
class Run:
    label: str
    costs: tuple[Stake, ...]
    gains: tuple[Stake, ...]


GUARDIANS_PER_INVITATION = 4
INVITATION_EXTRA_FRAGMENTS = 1   # the invitation fight drops one more fragment, of a random guardian
SHAPER_GUARDIAN_MAP = "Shaper Guardian Map"  # one map item for all four Shaper guardians


def _guardian_run(label: str, maps: tuple[str, ...], fragments: tuple[str, ...]) -> Run:
    """Each guardian drops its own fragment; the invitation adds one of them at random."""
    per_fragment = 1 + INVITATION_EXTRA_FRAGMENTS / len(fragments)
    return Run(label,
               tuple(Stake(m, MAP_CATEGORY, n) for m, n in Counter(maps).items()),
               tuple(Stake(f, FRAGMENT_CATEGORY, per_fragment) for f in fragments))


def _igon_run(kind: str) -> Run:
    """One Memory opens the chain; only the Echo of the chain's boss counts as its drop."""
    return Run(f"Igon: {kind}", (Stake(f"Memory of {kind}", FRAGMENT_CATEGORY, 1),),
               (Stake(f"Echo of {kind}", FRAGMENT_CATEGORY, 1),))


MAVEN_RUNS: list[Run] = [
    _guardian_run("Sirus", ("Baran Map (Tier 16)", "Veritania Map (Tier 16)", "Drox Map (Tier 16)",
                            "Al-Hezmin Map (Tier 16)"),
                  ("Baran's Crest", "Veritania's Crest", "Drox's Crest", "Al-Hezmin's Crest")),
    _guardian_run("Shaper", (SHAPER_GUARDIAN_MAP,) * GUARDIANS_PER_INVITATION,
                  ("Fragment of the Hydra", "Fragment of the Phoenix", "Fragment of the Minotaur",
                   "Fragment of the Chimera")),
    _guardian_run("Elder", ("The Enslaver Map (Tier 16)", "The Eradicator Map (Tier 16)",
                            "The Constrictor Map (Tier 16)", "The Purifier Map (Tier 16)"),
                  ("Fragment of Enslavement", "Fragment of Eradication", "Fragment of Constriction",
                   "Fragment of Purification")),
    _igon_run("Reverence"),
    _igon_run("Loneliness"),
    _igon_run("Trauma"),
]


def stake_item(snap: Snapshot, stake: Stake) -> Item | None:
    return items_by_name(snap, stake.category).get(stake.name)


def stakes_value(snap: Snapshot, stakes: tuple[Stake, ...]) -> float | None:
    """Total chaos value, or None when any of the items has no price."""
    items = [stake_item(snap, s) for s in stakes]
    if any(it is None for it in items):
        return None
    return sum(it.price * s.count for it, s in zip(items, stakes))


def maven_items(snap: Snapshot) -> list[Item]:
    items = [stake_item(snap, s) for run in MAVEN_RUNS for s in run.costs + run.gains]
    return [it for it in items if it is not None]
