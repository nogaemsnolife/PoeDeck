"""Personal notes and price alerts attached to items of the main screen."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .format import fmt_num

DIV_UNITS = ("div", "d")
_THRESHOLD_RE = re.compile(r"^(\d+(?:[.,]\d+)?)\s*([a-z]*)$")


@dataclass(frozen=True)
class Threshold:
    amount: float
    in_div: bool    # amount in divines, so the alert follows the divine rate; otherwise in the base currency

    def base(self, divine_rate: float | None) -> float | None:
        """The threshold in the game's base currency; None while the divine rate is unknown."""
        if not self.in_div:
            return self.amount
        return self.amount * divine_rate if divine_rate else None

    def text(self, unit: str) -> str:
        return f"{fmt_num(self.amount)} {'div' if self.in_div else unit}"

    @classmethod
    def parse(cls, text: str, unit: str) -> "Threshold | None":
        """"150", "150 ex", "1,5 div" -> Threshold; "" -> None. Raises ValueError on anything else."""
        text = text.strip().lower()
        if not text:
            return None
        m = _THRESHOLD_RE.match(text)
        if not m or m.group(2) not in ("", unit, *DIV_UNITS):
            raise ValueError(f'expected a number, optionally followed by "{unit}" or "div"')
        return cls(float(m.group(1).replace(",", ".")), m.group(2) in DIV_UNITS)

    @classmethod
    def from_dict(cls, d: dict | None) -> "Threshold | None":
        return cls(float(d["amount"]), bool(d.get("in_div"))) if d else None

    def to_dict(self) -> dict:
        return {"amount": self.amount, "in_div": self.in_div}


@dataclass(frozen=True)
class ItemNote:
    text: str = ""
    below: Threshold | None = None   # alert when the price drops below
    above: Threshold | None = None   # alert when the price rises above

    @property
    def empty(self) -> bool:
        return not self.text and self.below is None and self.above is None

    def alert(self, price: float, divine_rate: float | None) -> str | None:
        """ "below" / "above" while the price is past that threshold, else None."""
        below = self.below.base(divine_rate) if self.below else None
        above = self.above.base(divine_rate) if self.above else None
        if below is not None and price < below:
            return "below"
        if above is not None and price > above:
            return "above"
        return None

    @classmethod
    def from_dict(cls, d: dict) -> "ItemNote":
        return cls(str(d.get("text", "")), Threshold.from_dict(d.get("below")), Threshold.from_dict(d.get("above")))

    def to_dict(self) -> dict:
        d: dict = {"text": self.text}
        if self.below:
            d["below"] = self.below.to_dict()
        if self.above:
            d["above"] = self.above.to_dict()
        return d
