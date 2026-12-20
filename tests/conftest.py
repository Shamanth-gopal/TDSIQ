import datetime as dt
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tdsiq.config import Organisation  # noqa: E402
from tdsiq.pipeline import run_org  # noqa: E402

SAMPLES = ROOT / "data" / "samples"
NIMBUS, FOODS = SAMPLES / "nimbus_retail_apr_nov_2026", SAMPLES / "dummy_foods_apr_nov_2026"


@pytest.fixture(scope="session")
def nimbus():
    return run_org(NIMBUS)


@pytest.fixture(scope="session")
def foods():
    return run_org(FOODS)


def row(res, doc):
    return res.detail[res.detail["Doc No"] == doc].iloc[0]


def bills(*specs):
    """Build a tiny purchase register: (doc, date, vendor code, nature, taxable[, bk_code, bk_rate, bk_base, bk_tds])."""
    out = []
    for i, s in enumerate(specs):
        doc, d, vc, nature, taxable = s[:5]
        bk = s[5:] if len(s) > 5 else ("", 0.0, 0.0, 0.0)
        out.append(dict(doc_no=doc, posting_date=d, invoice_no=f"INV-{doc}", invoice_date=d, vendor_code=vc, vendor_name=vc,
                        pan="", expense_head="", nature=nature, taxable=float(taxable), gst=round(taxable * 0.18),
                        total=taxable + round(taxable * 0.18), bk_section="", bk_code=bk[0], bk_rate=bk[1], bk_base=bk[2], bk_tds=bk[3],
                        src_row=i + 2, src_sheet="test"))
    return pd.DataFrame(out)


def vendors(*specs):
    """(code, pan, entity, notes)"""
    from tdsiq.readers.masters import pan_valid, parse_declarations
    rows = []
    for code, pan, entity, notes in specs:
        dd = parse_declarations(notes)
        rows.append(dict(vendor_code=code, vendor_name=code, pan=pan, pan_valid=pan_valid(pan), entity_type=entity, nature="",
                         notes=notes, ldc=dd.get("ldc"), transporter=dd.get("transporter", False), tds_nature=""))
    return pd.DataFrame(rows)


ORG = Organisation(org_id="t", name="Test")
D = dt.date
