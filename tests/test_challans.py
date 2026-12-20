"""Layer 4: challans, interest and the links between them."""
from conftest import foods, nimbus  # noqa: F401


def test_late_deposit_is_one_line_per_month_with_matching_months(nimbus):  # noqa: F811
    late = nimbus.exceptions[nimbus.exceptions["code"] == "LATE-DEPOSIT"]
    assert len(late) == 1 and late.iloc[0]["interest"] == 1320
    assert "5 days after" in late.iloc[0]["expl"] and "2 months" in late.iloc[0]["expl"]


def test_short_deposit_and_interest(nimbus):  # noqa: F811
    s = nimbus.exceptions[nimbus.exceptions["code"] == "SHORT-DEPOSIT"].iloc[0]
    assert (s["diff"], s["interest"]) == (15000, 675)


def test_unused_balance_links_to_the_missing_statement_row(nimbus, foods):  # noqa: F811
    u = nimbus.exceptions[nimbus.exceptions["code"] == "UNUSED-BALANCE"].iloc[0]
    assert u["diff"] == 8500 and "PJ-0028" in u["expl"]
    u2 = foods.exceptions[foods.exceptions["code"] == "UNUSED-BALANCE"]
    assert len(u2) == 1 and "PV-0040" in u2.iloc[0]["expl"]


def test_interest_totals(nimbus):  # noqa: F811
    t = nimbus.totals
    assert (t["late_interest"], t["short_deposit_interest"], t["short_deduction_interest"]) == (1320, 675, 2722)
