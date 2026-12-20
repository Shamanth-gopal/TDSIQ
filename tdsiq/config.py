"""Run settings and organisation profiles."""
from __future__ import annotations

import datetime as dt
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class Settings:
    """Interest rates, deadlines and matching limits. All rates are per month or part of a month."""

    interest_cutoff: dt.date = dt.date(2026, 11, 30)   # indicative interest is worked out to this date
    deposit_due_day: int = 7                           # TDS for a month is due by this day of the next month
    march_due: tuple = (4, 30)                         # TDS for March is due by 30 April
    late_deposit_rate: float = 1.5                     # % per month or part, from deduction to deposit
    short_deduction_rate: float = 1.0                  # % per month or part, from deductible to cut-off
    quarter_match_window_days: int = 7                 # a return row dated this close to a books entry, across a quarter end, is a quarter error
    no_pan_rate: float = 20.0
    no_pan_rate_194q: float = 5.0

    @classmethod
    def from_dict(cls, d: dict) -> "Settings":
        d = dict(d or {})
        if isinstance(d.get("interest_cutoff"), str):
            d["interest_cutoff"] = dt.date.fromisoformat(d["interest_cutoff"])
        if "march_due" in d:
            d["march_due"] = tuple(d["march_due"])
        return cls(**d)


@dataclass
class Organisation:
    """One deductor's configuration. Nothing here is shared across organisations."""

    org_id: str
    name: str
    tan: str = ""
    deductor_type: str = "Company"
    turnover_above_10cr: bool = True      # 194Q applies only if the buyer's prior-year turnover exceeded Rs 10 crore
    period_start: str | None = None
    period_end: str | None = None
    ledger_master: str | None = None      # optional file names, relative to the organisation folder
    vendor_master: str = "vendor_master.csv"
    books: str = "books.xlsx"
    console: str = "tds_console.xlsx"
    settings: Settings = field(default_factory=Settings)
    root: Path | None = None

    @classmethod
    def load(cls, folder: str | Path) -> "Organisation":
        folder = Path(folder)
        raw = json.loads((folder / "org.json").read_text())
        settings = Settings.from_dict(raw.pop("settings", {}))
        return cls(settings=settings, root=folder, **raw)

    def path(self, name: str | None) -> Path | None:
        if not name or self.root is None:
            return None
        p = self.root / name
        return p if p.exists() else None

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("root", None)
        d["settings"]["interest_cutoff"] = str(self.settings.interest_cutoff)
        return d
