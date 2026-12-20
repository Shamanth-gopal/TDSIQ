"""Rebuild the synthetic sample organisations and their answer keys.

    python tools/synthetic_data/build_dataset.py
"""
import importlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

from gen_common import build  # noqa: E402

CASES = {"nimbus_retail_apr_nov_2026": "case_nimbus_retail", "dummy_foods_apr_nov_2026": "case_dummy_foods"}

if __name__ == "__main__":
    for folder, mod in CASES.items():
        case = importlib.import_module(mod)
        g = build(case, ROOT / "data" / "samples" / folder)
        law = sum(r["exp_tds"] for r in g["inv"])
        books = sum(r["bk_tds"] for r in g["inv"])
        errs = sum(1 for r in g["inv"] if r["err"])
        print(f"{folder}: {len(g['inv'])} bills, law {law:,}, books {books:,}, {errs} law-vs-books errors, "
              f"{len(g['ret'])} statement rows, {len(g['chal'])} challans")
