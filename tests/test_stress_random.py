"""Stress tests on randomly generated deductors.

``stress_generator.py`` builds vendors, bills, books TDS, a console extract and challans, and works
out TDS as per law with its own implementation of the rulebook (no TDSIQ code). It plants law-vs-books,
books-vs-return and challan errors on separate bills. TDSIQ must reproduce the law column exactly and
report precisely the planted errors.
"""
import pytest

from stress_generator import TdsScenario
from tdsiq.pipeline import run_org


def _run(tmp_path, seed, **kw):
    messy = kw.pop("messy", False)
    sc = TdsScenario(seed, **kw)
    res = run_org(sc.write(tmp_path / f"s{seed}", messy=messy))
    return sc, res


@pytest.mark.parametrize("seed,turnover,messy", [(1, True, False), (2, True, False), (3, False, False), (8, True, False),
                                                 (101, True, True)])
def test_random_deductor(tmp_path, seed, turnover, messy):
    sc, res = _run(tmp_path, seed, turnover=turnover, messy=messy)
    det = res.detail.set_index("Doc No")
    for b in sc.bills:
        assert int(det.loc[b["doc"], "TDS as per Law"]) == b["law_tds"], b["doc"]
        assert abs(float(det.loc[b["doc"], "Correct TDS Base"] or 0) - b["law_base"]) <= 0.5, b["doc"]
    ex = res.exceptions
    assert {(r.code, r.ref) for r in ex[ex.layer == "Law vs Books"].itertuples()} == set(sc.planted_l2)
    got3 = {(r.code, r.ref if r.code != "EXTRA-RETURN" else None) for r in ex[ex.layer == "Books vs Return"].itertuples()}
    assert got3 == set(sc.planted_l3)
    ch = ex[ex.layer == "Challan"]
    assert {c for c in ch.code} <= {"LATE-DEPOSIT", "SHORT-DEPOSIT", "UNUSED-BALANCE"}
    assert any(ch.code == "LATE-DEPOSIT") and any(ch.code == "SHORT-DEPOSIT")
    short_sr = next(sr for c, sr in sc.planted_l4 if c == "SHORT-DEPOSIT")
    assert f"Challan {short_sr}" in set(ch[ch.code == "SHORT-DEPOSIT"].ref)


def test_volume(tmp_path):
    sc, res = _run(tmp_path, 77, n_vendors=220)
    det = res.detail.set_index("Doc No")
    assert len(sc.bills) > 1000
    assert all(int(det.loc[b["doc"], "TDS as per Law"]) == b["law_tds"] for b in sc.bills)
