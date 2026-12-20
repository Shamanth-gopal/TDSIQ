"""Layer 2: each law-vs-books difference gets its root cause, not just a direction."""
from conftest import nimbus, row  # noqa: F401


def test_every_root_cause_is_found_with_amounts(nimbus):  # noqa: F811
    want = {"PJ-0020": ("194C-ENTITY-RATE", 2106), "PJ-0051": ("SECTION-MISCLASSIFIED", 9600), "PJ-0031": ("RENT-RATE", -6800),
            "PJ-0071": ("TDS-OMITTED", 24000), "PJ-0069": ("GST-IN-TDS-BASE", -522), "PJ-0082": ("CATCH-UP-MISSED", 894),
            "PJ-0072": ("194Q-FULL-BILL", -762), "PJ-0026": ("NO-PAN-RATE", 7980), "PJ-0088": ("CERTIFICATE-CAP-EXCEEDED", 12000),
            "PJ-0091": ("DUPLICATE-BILL", -2400), "PJ-0006": ("DEDUCTED-BELOW-THRESHOLD", -1200)}
    for doc, (code, diff) in want.items():
        r = row(nimbus, doc)
        assert r["Law vs Books Exception"] == code, doc
        assert r["TDS as per Law"] - r["TDS as per Books"] == diff, doc


def test_fixes_are_specific_never_generic(nimbus):  # noqa: F811
    lb = nimbus.exceptions[nimbus.exceptions["layer"] == "Law vs Books"]
    assert not lb["fix"].str.contains("Remove duplicate").any() or set(lb[lb["fix"].str.contains("duplicate")]["code"]) == {"DUPLICATE-BILL"}
    assert not lb["expl"].str.contains("review required").any()
    assert lb["fix"].str.len().min() > 20


def test_clean_bills_carry_no_warning(nimbus):  # noqa: F811
    ok = nimbus.detail[nimbus.detail["Three-Way Result"] == "All three agree"]
    assert len(ok) == 65
    assert not ok["Explanation"].str.contains("differs|review|exception", case=False).any()
    assert set(row(nimbus, "PJ-0012")[["Three-Way Result"]]) == {"All three agree"}     # transporter nil is clean
