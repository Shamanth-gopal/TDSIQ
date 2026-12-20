"""The purchase register template shared with GSTIQ reads cleanly, and its worked example agrees with the law."""
import sys
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "templates"))
from build_template import HEADERS, build  # noqa: E402

from tdsiq.config import Organisation  # noqa: E402
from tdsiq.pipeline import run  # noqa: E402
from tdsiq.readers import read_books  # noqa: E402


def test_committed_template_has_the_common_headers():
    wb = load_workbook(ROOT / "templates" / "purchase_register_template.xlsx")
    assert wb.sheetnames == ["Instructions", "Purchase Register", "Example"]
    assert [c.value for c in wb["Purchase Register"][1]] == HEADERS
    assert wb["Purchase Register"].max_row == 1          # ships empty


def test_template_example_reads_with_credit_note_skipped_and_multi_rate_combined(tmp_path):
    b, rep = read_books(build(tmp_path / "t.xlsx", filled=True))
    assert list(b["doc_no"]) == ["PUR/26-27/0001", "PUR/26-27/0002", "PUR/26-27/0003", "PUR/26-27/0004"]
    assert b.set_index("doc_no").loc["PUR/26-27/0004", "taxable"] == 600000
    assert b.set_index("doc_no").loc["PUR/26-27/0001", "gst"] == 21600       # CGST + SGST
    assert any("credit note" in r for _, r in rep.skipped)
    assert any("combined" in n for n in rep.notes)


def test_template_example_agrees_with_law(tmp_path):
    res = run(build(tmp_path / "t.xlsx", filled=True), org=Organisation(org_id="t", name="Template"))
    d = res.detail
    assert list(d["TDS as per Law"]) == [2400, 17500, 24000, 0]
    assert (d["TDS as per Law"] == d["TDS as per Books"]).all() and (d["Law vs Books Exception"] == "").all()
