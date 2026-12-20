"""TDS sections, rates, thresholds and how an expense is mapped to a section.

Rates and thresholds are those for Tax Year 2026-27 under Section 393 of the Income-tax Act, 2025.
Old 1961 section numbers are kept as the readable key. Payment codes follow published rate charts:
check them against the notified codes before relying on them.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Section:
    key: str
    old: str
    new_ref: str
    code: str
    rate: float
    nature: str
    threshold: str
    single_limit: float = 0          # a single bill above this triggers TDS (0 = no single-bill test)
    yearly_limit: float = 0          # yearly total above this triggers TDS, with catch-up on earlier bills
    monthly_limit: float = 0         # rent: per month
    excess_over: float = 0           # 194Q: TDS only on the amount above this

    @property
    def family(self) -> str:
        return self.old[:4]


SECTIONS = {s.key: s for s in [
    Section("194C-IND", "194C", "393(1) Table Sl.6(i)", "1023", 1.0, "Contract work - individual / HUF", "Rs 30,000 single bill or Rs 1,00,000 in the year", 30000, 100000),
    Section("194C-OTH", "194C", "393(1) Table Sl.6(i)", "1024", 2.0, "Contract work - others", "Rs 30,000 single bill or Rs 1,00,000 in the year", 30000, 100000),
    Section("194J-FTS", "194J(a)", "393(1) Table Sl.6(iii)", "1026", 2.0, "Fees for technical services", "Rs 50,000 in the year", 0, 50000),
    Section("194J-PROF", "194J(b)", "393(1) Table Sl.6(iii)", "1027", 10.0, "Professional fees", "Rs 50,000 in the year", 0, 50000),
    Section("194I-PM", "194I(a)", "393(1) Table Sl.2(ii)", "1008", 2.0, "Rent - plant, machinery, equipment", "Rs 50,000 per month", monthly_limit=50000),
    Section("194I-LB", "194I(b)", "393(1) Table Sl.2(ii)", "1009", 10.0, "Rent - land, building, furniture", "Rs 50,000 per month", monthly_limit=50000),
    Section("194H", "194H", "393(1) Table Sl.1(ii)", "1006", 2.0, "Commission or brokerage", "Rs 20,000 in the year", 0, 20000),
    Section("194Q", "194Q", "393(1) Table Sl.8(ii)", "1031", 0.1, "Purchase of goods", "Rs 50 lakh per seller in the year (TDS on the excess)", excess_over=5000000),
    Section("194A", "194A", "393(1) Table Sl.5(iii)", "1022", 10.0, "Interest other than bank / post office", "Rs 10,000 in the year", 0, 10000),
]}
CODE_TO_KEY = {s.code: s.key for s in SECTIONS.values()}

# Nature categories, checked in this order. A ledger master overrides the keywords.
NATURE_RULES = [
    ("transport", r"freight|transport|cargo|carriage|goods carriage|logistic"),
    ("interest", r"\binterest\b"),
    ("commission", r"commission|brokerage"),
    ("rent_machinery", r"(hire|rent|rental|lease)\b.*\b(equipment|machinery|machine|forklift|plant|vehicle|refrigerat\w*|generator)"
                       r"|(equipment|machinery|machine|forklift|plant|vehicle|refrigerat\w*|generator)\b.*\b(hire|rent|rental|lease)"),
    ("rent_building", r"\brent\b|\blease\b|premises|office space"),
    ("goods", r"\bgoods\b|\bpurchase\b|raw material"),
    ("technical", r"technical|software|\bit support\b|\berp\b|maintenance \(technical"),
    ("professional", r"legal|audit|advisory|chartered|consult|professional|documentation fees|architect|medical"),
    ("contract", r"housekeeping|security|guard|advertis|promotion|event|cater|repair|installation|design|artwork|"
                 r"photograph|printing|contract|labour|job work|manpower|cleaning|courier"),
]
CATEGORY_LABEL = {
    "transport": "contract (transport)", "contract": "contract work", "professional": "professional fees",
    "technical": "technical services", "rent_building": "rent of land or building", "rent_machinery": "rent of machinery or equipment",
    "commission": "commission", "goods": "purchase of goods", "interest": "interest",
}
CATEGORY_ALIASES = {"contractor": "contract", "contract_work": "contract", "fts": "technical", "rent": "rent_building",
                    "rent_plant": "rent_machinery", "brokerage": "commission", "purchase": "goods"}


def classify_nature(text: str, expense_head: str = "", ledger: dict | None = None) -> tuple[str | None, str]:
    """Return (category, source). Source says whether the ledger master or a keyword decided it."""
    if ledger:
        cat = ledger.get(str(expense_head or "").strip().lower())
        if cat:
            cat = CATEGORY_ALIASES.get(cat, cat)
            return cat, f"ledger master ({expense_head})"
    t = f"{text or ''} | {expense_head or ''}".lower()
    for cat, pat in NATURE_RULES:
        m = re.search(pat, t)
        if m:
            return cat, f"keyword '{m.group(0).strip()}'"
    return None, "no rule matched"


def entity_is_individual(pan: str, entity_type: str = "") -> bool:
    if pan and len(pan) == 10 and pan[3].isalpha():
        return pan[3].upper() in ("P", "H")
    return bool(re.search(r"individual|huf|proprietor|prop\.", str(entity_type or ""), re.I))


def section_for(category: str | None, pan: str, entity_type: str, buyer_194q: bool) -> str | None:
    if category in ("contract", "transport"):
        return "194C-IND" if entity_is_individual(pan, entity_type) else "194C-OTH"
    return {"professional": "194J-PROF", "technical": "194J-FTS", "rent_building": "194I-LB", "rent_machinery": "194I-PM",
            "commission": "194H", "interest": "194A", "goods": "194Q" if buyer_194q else None}.get(category)
