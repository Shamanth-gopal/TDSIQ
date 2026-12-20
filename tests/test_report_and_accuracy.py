from conftest import FOODS, NIMBUS, foods, nimbus  # noqa: F401
from openpyxl import load_workbook

from tdsiq.evaluation import score
from tdsiq.report import write_workbook


def test_both_samples_score_100_percent(nimbus, foods):  # noqa: F811
    for res, folder in ((nimbus, NIMBUS), (foods, FOODS)):
        sc = score(res, folder / "answer_key.xlsx")
        assert sc.accuracy == 1, sc.misses.to_string()


def test_headline_totals(nimbus):  # noqa: F811
    t = nimbus.totals
    assert (t["law"], t["books"], t["return"], t["challans"]) == (516643, 431123, 307289, 416123)
    assert (t["short"], t["excess"]) == (100504, 14984)


def test_summary_tab_is_formulas_only_with_checks(nimbus, tmp_path):  # noqa: F811
    p = write_workbook(nimbus, tmp_path / "out.xlsx")
    wb = load_workbook(p)
    assert wb.sheetnames == ["Summary", "Three-Way Recon", "Exceptions", "Challan Recon", "Vendor Recon", "Quarter-Section Summary", "Assumptions"]
    sm = wb["Summary"]
    amounts = [r[1] for r in sm.iter_rows(min_row=4, values_only=True) if r[1] not in (None, "")]
    assert amounts and all(isinstance(a, str) and a.startswith("=") for a in amounts)
    checks = [r[0] for r in sm.iter_rows(values_only=True) if r[0]]
    assert "Checks (all should be TRUE)" in checks


def test_run_is_reproducible(nimbus):  # noqa: F811
    from tdsiq.pipeline import run_org
    assert run_org(NIMBUS).run_id == nimbus.run_id
