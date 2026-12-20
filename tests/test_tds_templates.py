"""TDS console and vendor master templates: headers, empty files and the worked example end to end."""
import sys
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "templates"))
from build_tds_templates import CHALLAN_COLS, DEDUCTEE_COLS, VENDOR_COLS, build_console, build_vendor_master  # noqa: E402
from build_template import build  # noqa: E402

from tdsiq.config import Organisation  # noqa: E402
from tdsiq.pipeline import run  # noqa: E402
from tdsiq.readers import read_console, read_vendor_master  # noqa: E402

T = ROOT / "templates"


def test_committed_templates_ship_empty_with_their_headers():
    wb = load_workbook(T / "tds_console_template.xlsx")
    assert wb.sheetnames[:4] == ["Instructions", "Statement Status", "Deductee Details", "Challan Details"]
    assert [c.value for c in wb["Deductee Details"][1]] == [c[0] for c in DEDUCTEE_COLS]
    assert [c.value for c in wb["Challan Details"][1]] == [c[0] for c in CHALLAN_COLS]
    assert wb["Deductee Details"].max_row == 1
    vm = load_workbook(T / "vendor_master_template.xlsx")
    assert [c.value for c in vm["Vendor Master"][1]] == [c[0] for c in VENDOR_COLS] and vm["Vendor Master"].max_row == 1


def test_example_sheets_are_never_read_as_data():
    c, _ = read_console(T / "tds_console_template.xlsx")
    assert c["deductees"].empty and c["challans"].empty and c["filed_quarters"] == []
    v, _ = read_vendor_master(T / "vendor_master_template.xlsx")
    assert v.empty


def test_structured_certificate_and_transporter_columns(tmp_path):
    v, rep = read_vendor_master(build_vendor_master(tmp_path / "v.xlsx", filled=True))
    v = v.set_index("vendor_code")
    assert v.loc["V009", "ldc"]["limit"] == 1600000 and v.loc["V009", "ldc"]["rate"] == 2
    assert v.loc["V002", "transporter"] and not v.loc["V016", "pan_valid"]
    assert v.loc["V011", "tds_nature"] == "rent_building" and not rep.issues


def test_the_three_example_templates_reconcile_cleanly(tmp_path):
    res = run(build(tmp_path / "pr.xlsx", filled=True), build_console(tmp_path / "c.xlsx", filled=True),
              build_vendor_master(tmp_path / "v.xlsx", filled=True), None, Organisation(org_id="t", name="Template"))
    assert res.filed == ["Q1"]
    assert set(res.detail["Three-Way Result"]) == {"All three agree"} and res.exceptions.empty
    assert res.totals["law"] == res.totals["books"] == res.totals["return"] == res.totals["challans"] == 43900


def test_empty_console_template_does_not_break_a_run(tmp_path):
    res = run(build(tmp_path / "pr.xlsx", filled=True), T / "tds_console_template.xlsx", T / "vendor_master_template.xlsx",
              None, Organisation(org_id="t", name="Template"))
    assert res.filed == [] and res.totals["law"] == 43900
