"""Paths, constants and the persisted user configuration."""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field

from . import __version__
from .games import CURRENCY, GAMES, POE1

SOURCE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _nuitka_info():
    """Nuitka defines __compiled__ in the main module (and compiled modules); None when running from source."""
    main = sys.modules.get("__main__")
    return getattr(main, "__compiled__", None) or globals().get("__compiled__")


def is_frozen() -> bool:
    """True when running as a packaged executable (PyInstaller sets sys.frozen, Nuitka defines __compiled__)."""
    return bool(getattr(sys, "frozen", False)) or _nuitka_info() is not None


def executable_dir() -> str | None:
    """Directory of the packaged executable, or None from source.

    Nuitka: sys.executable is the bundled python.exe (in %TEMP% for onefile) and
    __compiled__.containing_dir is the *parent* of the dist folder in standalone mode, so the
    reliable answer is __compiled__.original_argv0, the path the user launched (measured on
    Nuitka 4.2 in both modes). PyInstaller onefile: sys.executable is the bundle itself.
    """
    info = _nuitka_info()
    if info is not None:
        exe = getattr(info, "original_argv0", None) or (sys.argv[0] if sys.argv else "") or sys.executable
        return os.path.dirname(os.path.abspath(exe))
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return None


def _writable(path: str) -> bool:
    try:
        probe = os.path.join(path, ".poedeck-write-test")
        with open(probe, "w") as f:
            f.write("")
        os.remove(probe)
        return True
    except OSError:
        return False


def _resolve_app_dir() -> str:
    """Where user data lives: next to the executable (portable), or %LOCALAPPDATA%/PoeDeck if that is read-only.

    Keeping data beside the exe means unpacking a new version over the old one preserves
    config.json, history.json, icons/ and the log.
    """
    base = executable_dir() or SOURCE_ROOT
    if _writable(base):
        return base
    fallback = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "PoeDeck")
    os.makedirs(fallback, exist_ok=True)
    return fallback


def resource_path(*parts: str) -> str:
    """Path of a read-only file bundled with the app (PyInstaller unpacks to sys._MEIPASS,
    Nuitka onefile keeps package files next to this module's extracted copy)."""
    base = getattr(sys, "_MEIPASS", None) or SOURCE_ROOT
    return os.path.join(base, *parts)


APP_DIR = _resolve_app_dir()


def debug_paths() -> dict:
    """Everything that went into choosing APP_DIR; written to $POEDECK_PATHS_FILE at startup when set."""
    info = _nuitka_info()
    return {
        "is_frozen": is_frozen(),
        "executable_dir": executable_dir(),
        "app_dir": APP_DIR,
        "source_root": SOURCE_ROOT,
        "sys_executable": sys.executable,
        "sys_argv0": sys.argv[0] if sys.argv else "",
        "config_file": __file__,
        "sys_frozen": getattr(sys, "frozen", None),
        "nuitka": repr(info) if info is not None else None,
        "nuitka_env": {k: v for k, v in os.environ.items() if k.startswith("NUITKA_")},
        "localappdata": os.environ.get("LOCALAPPDATA"),
        "cwd": os.getcwd(),
    }


CONFIG_PATH = os.path.join(APP_DIR, "config.json")
ICON_DIR = os.path.join(APP_DIR, "icons")
HISTORY_PATH = os.path.join(APP_DIR, "history.json")
LOG_PATH = os.path.join(APP_DIR, "poedeck.log")
DESCRIPTIONS_PATH = os.path.join(APP_DIR, "descriptions-{game}.json")
APP_ICON = resource_path("assets", "poedeck.ico")

USER_AGENT = f"PoeDeck/{__version__} (github.com/nogaemsnolife/PoeDeck)"
HTTP_TIMEOUT = 30

AUTO_LEAGUE = "auto"  # sentinel: pick the current softcore challenge league

# Price-change windows. "7d" is poe.ninja's own weekly figure; the others come from
# the local price history this app records on every refresh.
CHANGE_WINDOWS: list[tuple[str, str, int | None]] = [
    ("7d", "7d (poe.ninja)", None),
    ("24h", "24h", 24 * 3600),
    ("6h", "6h", 6 * 3600),
    ("1h", "1h", 3600),
]
CHANGE_LABEL = {code: label for code, label, _ in CHANGE_WINDOWS}
CHANGE_SECONDS = {code: secs for code, _, secs in CHANGE_WINDOWS}
HISTORY_KEEP_S = 3 * 24 * 3600   # retention of local price points
HISTORY_MIN_GAP_S = 4 * 60       # do not store points closer than this (manual refreshes)
DESCRIPTIONS_MAX_AGE_S = 3 * 24 * 3600  # refetch item descriptions after this; game data changes with patches

MAX_LIST_ROWS = 200      # settings list cap; uniques categories have ~900 entries
MAX_LIVE_SEARCHES = 5    # simultaneous trade live searches (GGG limits these per account)
LIVE_MAX_HITS = 8        # listings kept in the live panel
LIVE_HIT_TTL_S = 10 * 60 # listings disappear from the panel after this long
LIVE_POPUP_SECONDS = 8


@dataclass
class Config:
    game: str = POE1.code        # the only game whose prices and live searches are fetched
    leagues: dict[str, str] = field(default_factory=dict)            # game -> league name or AUTO_LEAGUE
    selections: dict[str, list[str]] = field(default_factory=dict)   # game -> ["<Category>:<id>"], screen order
    notes: dict[str, dict[str, dict]] = field(default_factory=dict)  # game -> item key -> notes.ItemNote dict
    collapsed: dict[str, list[str]] = field(default_factory=dict)    # game -> prices page groups shown folded
    interval_min: int = 10
    font_size: int = 14
    geometry: str = "460x360+100+100"
    always_on_top: bool = False
    show_icons: bool = True
    change_window: str = "24h"   # one of CHANGE_WINDOWS codes
    list_sort: str = "price"     # settings item list: "price" (most expensive first) or "name"
    page: str = "prices"         # main window page: one of the PAGES codes in ui.py
    # official trade site live search
    poesessid: str = ""          # session cookie, provided by the user, stored only in this file
    live_searches: list[dict] = field(default_factory=list)  # {"game", "league", "id", "label", "enabled"}
    alert_sound: bool = True     # live search hits and price alerts
    live_popup: bool = True

    @property
    def league(self) -> str:
        return self.leagues.get(self.game, AUTO_LEAGUE)

    @league.setter
    def league(self, value: str) -> None:
        self.leagues[self.game] = value

    @property
    def selected(self) -> list[str]:
        """The current game's selection; the list is shared, so changes to it persist."""
        return self.selections.setdefault(self.game, list(GAMES[self.game].default_selected))

    @property
    def collapsed_groups(self) -> list[str]:
        """The current game's folded categories; the list is shared, so changes to it persist."""
        return self.collapsed.setdefault(self.game, [])

    @property
    def item_notes(self) -> dict[str, dict]:
        """The current game's notes; the dict is shared, so changes to it persist."""
        return self.notes.setdefault(self.game, {})

    @classmethod
    def load(cls) -> "Config":
        cfg = cls()
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            # configs before PoE 2 support kept one league and selection, both for PoE 1
            if isinstance(data.get("league"), str):
                data.setdefault("leagues", {POE1.code: data["league"]})
            if isinstance(data.get("selected"), list):
                # v0.1 stored bare currency ids
                data.setdefault("selections", {POE1.code: [k if ":" in k else f"{CURRENCY}:{k}"
                                                           for k in data["selected"]]})
            if "live_sound" in data:  # renamed once the sound also served price alerts
                data.setdefault("alert_sound", data["live_sound"])
            for k, v in data.items():
                if k in cls.__dataclass_fields__:
                    setattr(cfg, k, v)
        except (OSError, json.JSONDecodeError):
            pass
        if cfg.game not in GAMES:
            cfg.game = POE1.code
        cfg.interval_min = max(1, int(cfg.interval_min))
        if cfg.change_window not in CHANGE_SECONDS:
            cfg.change_window = "24h"
        if cfg.list_sort not in ("price", "name"):
            cfg.list_sort = "price"
        cfg.live_searches = [s for s in cfg.live_searches if isinstance(s, dict) and s.get("id") and s.get("league")]
        for s in cfg.live_searches:
            s.setdefault("game", POE1.code)
        return cfg

    def save(self) -> None:
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(self.__dict__, f, indent=2, ensure_ascii=False)
        except OSError:
            pass
