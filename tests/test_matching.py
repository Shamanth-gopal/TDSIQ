"""Layer 3: statements matched to books on PAN, code, date and amount; one exception per root cause."""
from conftest import foods, nimbus, row  # noqa: F401


def test_each_return_error_found_once(nimbus):  # noqa: F811
    br = nimbus.exceptions[nimbus.exceptions["layer"] == "Books vs Return"]
    assert sorted(br["code"]) == sorted(["RETURN-CODE-ERROR", "RETURN-MISSING", "RETURN-TDS-MISMATCH", "RETURN-QUARTER-ERROR",
                                         "RETURN-PAN-ERROR", "EXTRA-RETURN"])
    assert br["ref"].is_unique


def test_quarter_error_is_one_issue_not_missing_plus_extra(nimbus):  # noqa: F811
    r = row(nimbus, "PJ-0043")
    assert r["Books vs Return Exception"] == "RETURN-QUARTER-ERROR"
    assert "Q1" in r["Explanation"] and "Q2" in r["Explanation"]
    assert (nimbus.detail["Doc No"] == "Not in books").sum() == 1


def test_books_errors_reported_correctly_are_not_return_errors(nimbus):  # noqa: F811
    for doc in ("PJ-0069", "PJ-0071"):        # GST in base (reported as booked); rent not deducted (nothing to report)
        r = row(nimbus, doc)
        assert r["Books vs Return Exception"] == "" and r["Three-Way Result"] == "Law vs books exception"


def test_keying_error_is_one_exception_with_its_side_effect_explained(nimbus, foods):  # noqa: F811
    r = row(nimbus, "PJ-0035")
    assert r["Books vs Return Exception"] == "RETURN-TDS-MISMATCH" and r["Three-Way Result"] == "Books vs return exception"
    assert "side effect" in r["Explanation"]
    assert "Matched on" not in r["Match Basis"] and "TDS differs" in r["Match Basis"]
    assert (nimbus.exceptions["ref"] == "PJ-0035").sum() == 1
    f = row(foods, "PV-0062")
    assert "unused balance" in f["Explanation"]
    assert not ((foods.exceptions["code"] == "UNUSED-BALANCE") & foods.exceptions["expl"].str.contains("Aug-2026")).any()


def test_extra_row_names_the_row_it_repeats(nimbus):  # noqa: F811
    x = nimbus.detail[nimbus.detail["Doc No"] == "Not in books"].iloc[0]
    assert "PJ-0058" in x["Explanation"]


def test_deposit_short_shows_at_bill_level(nimbus):  # noqa: F811
    for doc in ("PJ-0076", "PJ-0078"):
        assert row(nimbus, doc)["Three-Way Result"] == "Deposit short"


def test_pan_error_flagged_in_vendor_recon(nimbus):  # noqa: F811
    v = nimbus.vendors.set_index("Vendor Name")
    assert v.loc["Deepak Agencies", "PAN Differs in Return"] == "Yes"
