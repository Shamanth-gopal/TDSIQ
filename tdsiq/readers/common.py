from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook


def norm(h) -> str:
    return re.sub(r"[^a-z0-9]", "", str(h or "").lower())


def find_header(rows, must: list[set[str]], scan: int = 15) -> int:
    """Index of the first row that holds at least one alias from each required group."""
    for i, r in enumerate(rows[:scan]):
        cells = {norm(c) for c in r if c is not None}
        if all(cells & g for g in must):
            return i
    raise ValueError("header row not found")


def map_columns(header, aliases: dict[str, list[str]]) -> dict[str, int]:
    """field -> column index. Aliases are tried in order, so put the most specific first."""
    idx = {norm(h): i for i, h in enumerate(header) if h is not None}
    out = {}
    for fld, names in aliases.items():
        for n in names:
            if n in idx and idx[n] not in out.values():
                out[fld] = idx[n]
                break
    return out


def to_date(v):
    if v is None or v == "":
        return None
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    s = str(v).strip()
    for f in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d-%b-%Y", "%d %b %Y", "%d.%m.%Y"):
        try:
            return dt.datetime.strptime(s[:11].strip(), f).date()
        except ValueError:
            pass
    return None


def to_num(v) -> float:
    if v is None or v == "":
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace(",", "").replace("₹", "").replace("Rs", "").strip()
    if s.endswith("%"):
        s = s[:-1]
    try:
        return float(s)
    except ValueError:
        return 0.0


def code_str(v) -> str:
    if v is None or v == "":
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def sheet_rows(path, name_hint: str | None = None, formulas: bool = False):
    """(values, formulas or None, sheet name). Formula text is kept so a value missing from an
    uncalculated file can be recomputed."""
    path = Path(path)
    if path.suffix.lower() == ".csv":
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
        return [list(df.columns)] + df.values.tolist(), None, path.stem
    wb = load_workbook(path, data_only=True)
    ws = None
    if name_hint:
        ws = next((wb[n] for n in wb.sheetnames if name_hint in n.lower()), None)
    ws = ws or wb[wb.sheetnames[0]]
    vals = [list(r) for r in ws.iter_rows(values_only=True)]
    fml = None
    if formulas:
        wf = load_workbook(path, data_only=False)[ws.title]
        fml = [list(r) for r in wf.iter_rows(values_only=True)]
    return vals, fml, ws.title
