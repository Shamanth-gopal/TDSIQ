"""Layer 1: section, threshold, catch-up, certificate, 194Q, no-PAN, transporter, duplicate, rounding."""
from conftest import D, ORG, bills, vendors

from tdsiq.law import compute_law, rnd


def law(b, v, ledger=None, org=ORG):
    return compute_law(b, v, ledger, org).set_index("doc_no")


def test_194c_single_bill_above_30000_individual_vs_company():
    v = vendors(("IND", "ABCPK1234F", "Individual", ""), ("CO", "AABCK1234F", "Company", ""))
    r = law(bills(("1", D(2026, 4, 5), "IND", "Housekeeping contract", 40000), ("2", D(2026, 4, 5), "CO", "Security services", 40000)), v)
    assert (r.loc["1", "law_tds"], r.loc["1", "law_rate"]) == (400, 1.0)
    assert (r.loc["2", "law_tds"], r.loc["2", "law_rate"]) == (800, 2.0)


def test_194c_catch_up_on_earlier_bills_when_yearly_total_crosses_one_lakh():
    v = vendors(("EV", "ABCPE1234F", "Individual", ""))
    b = bills(*[(str(i), D(2026, 4 + i, 3), "EV", "Event set-up contract", 25000) for i in range(5)])
    r = law(b, v)
    assert list(r["law_tds"]) == [0, 0, 0, 0, 1250]         # exactly 1,00,000 is not above the limit; 5th bill crosses
    assert "catch-up" in r.loc["4", "note"]                 # and picks up the 1,00,000 of earlier bills


def test_catch_up_applies_even_when_crossing_bill_alone_exceeds_single_limit():
    v = vendors(("EL", "", "Individual", "PAN not furnished"))
    r = law(bills(("1", D(2026, 5, 1), "EL", "Electrical repair work", 42000), ("2", D(2026, 8, 1), "EL", "Electrical repair work", 26000),
                  ("3", D(2026, 11, 1), "EL", "Electrical repair work", 58000)), v)
    assert list(r["law_base"]) == [42000, 0, 84000]          # 26,000 picked up when the year crosses 1 lakh
    assert r.loc["3", "law_tds"] == 16800                    # no PAN: 20%


def test_194j_threshold_and_technical_vs_professional():
    v = vendors(("LAW", "AGNPR5567C", "Individual", ""), ("IT", "AADCC9021R", "Company", ""))
    r = law(bills(("1", D(2026, 4, 2), "LAW", "Legal fees", 30000), ("2", D(2026, 5, 2), "LAW", "Legal fees", 30000),
                  ("3", D(2026, 4, 2), "IT", "IT support and software maintenance (technical services)", 96000)), v)
    assert list(r["law_tds"]) == [0, 6000, 1920]


def test_rent_building_vs_machinery_per_month():
    v = vendors(("LL", "AEXPS6678N", "Individual", ""), ("EQ", "AABCE3390G", "Company", ""))
    r = law(bills(("1", D(2026, 4, 1), "LL", "Office rent", 240000), ("2", D(2026, 4, 1), "EQ", "Forklift equipment hire", 85000),
                  ("3", D(2026, 5, 1), "LL", "Office rent", 45000)), v)
    assert list(r["law_tds"]) == [24000, 1700, 0]


def test_194q_only_on_excess_over_50_lakh_and_only_if_buyer_turnover_test_met():
    v = vendors(("SUP", "AAACV2219P", "Company", ""))
    b = bills(*[(str(i), D(2026, 4 + i, 2), "SUP", "Fabric purchase (goods)", 900000) for i in range(7)])
    r = law(b, v)
    assert list(r["law_base"])[5:] == [400000, 900000]     # 6th bill crosses 50 lakh by 4 lakh
    assert list(r["law_tds"])[5:] == [400, 900]
    from tdsiq.config import Organisation
    r2 = law(b, v, org=Organisation(org_id="s", name="Small", turnover_above_10cr=False))
    assert r2["law_tds"].sum() == 0


def test_lower_deduction_certificate_splits_the_bill_that_crosses_its_limit():
    note = "Lower deduction certificate LDC/X/1 (old s.197): 2% on payments up to Rs 5,00,000; valid 01-Apr-2026 to 31-Mar-2027"
    v = vendors(("CON", "AAGCI4478B", "Company", note))
    r = law(bills(*[(str(i), D(2026, 4 + i, 5), "CON", "Consulting retainer", 200000) for i in range(4)]), v)
    assert list(r["law_tds"]) == [4000, 4000, 12000, 20000]  # 3rd bill: 1 lakh at 2% + 1 lakh at 10%


def test_transporter_declaration_means_no_tds():
    v = vendors(("TR", "BQRPK7712D", "Individual", "Transporter declaration on file: owns not more than 10 goods carriages; PAN furnished"))
    r = law(bills(("1", D(2026, 4, 1), "TR", "Freight inward", 90000)), v)
    assert r.loc["1", "law_tds"] == 0 and r.loc["1", "law_key"] == "NIL"


def test_duplicate_bill_gets_nil_and_is_left_out_of_yearly_total():
    v = vendors(("SG", "AAMCS6612T", "Company", ""))
    b = bills(("1", D(2026, 4, 3), "SG", "Security services", 120000), ("2", D(2026, 4, 3), "SG", "Security services", 120000))
    b.loc[1, "posting_date"] = D(2026, 4, 12)
    b.loc[1, "invoice_no"] = b.loc[0, "invoice_no"]
    r = law(b, v)
    assert r.loc["2", "is_dup"] and r.loc["2", "law_tds"] == 0 and r.loc["2", "dup_of"] == "1"


def test_gst_is_excluded_from_base_and_rounding_is_half_up():
    v = vendors(("CO", "AABCK1234F", "Company", ""))
    r = law(bills(("1", D(2026, 4, 5), "CO", "Security services", 31025)), v)
    assert r.loc["1", "law_base"] == 31025 and r.loc["1", "law_tds"] == 621    # 620.5 rounds up
    assert rnd(0.5) == 1 and rnd(2.5) == 3


def test_ledger_master_overrides_keywords():
    v = vendors(("PH", "DTRPM8890K", "Individual", ""))
    b = bills(("1", D(2026, 4, 5), "PH", "Product photography", 60000))
    assert law(b, v).loc["1", "law_key"] == "194C-IND"
    b.loc[0, "expense_head"] = "Photography"
    assert law(b, v, {"photography": "professional"}).loc["1", "law_key"] == "194J-PROF"


def test_placeholder_pan_is_not_a_valid_pan_without_vendor_master():
    import pandas as pd
    b = bills(("1", D(2026, 4, 5), "X", "Electrical repair work", 40000))
    b.loc[0, "pan"] = "PANNOTAVBL"
    r = compute_law(b, pd.DataFrame(columns=["vendor_code", "vendor_name", "pan", "pan_valid", "entity_type", "nature", "notes", "ldc", "transporter"]),
                    None, ORG).set_index("doc_no")
    assert r.loc["1", "law_rate"] == 20.0
