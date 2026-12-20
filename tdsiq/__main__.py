"""Command line: python -m tdsiq run|evaluate ...

  python -m tdsiq run data/samples/nimbus_retail_apr_nov_2026 --out reconciliation.xlsx
  python -m tdsiq run --books books.xlsx --console tds_console.xlsx --vendor-master vendors.csv --out reconciliation.xlsx
  python -m tdsiq evaluate data/samples/nimbus_retail_apr_nov_2026
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import Organisation
from .evaluation import score
from .pipeline import run, run_org
from .report import write_workbook


def main(argv=None):
    ap = argparse.ArgumentParser(prog="tdsiq", description="TDSIQ - three-way TDS reconciliation (law vs books vs filed statements)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("run", "evaluate"):
        sp = sub.add_parser(name)
        sp.add_argument("org", nargs="?", help="organisation folder with org.json, books.xlsx, tds_console.xlsx, vendor_master.csv")
        sp.add_argument("--books"), sp.add_argument("--console"), sp.add_argument("--vendor-master"), sp.add_argument("--ledger-master")
        sp.add_argument("--turnover-below-10cr", action="store_true", help="194Q does not apply to the buyer")
        if name == "run":
            sp.add_argument("--out", default="tdsiq_reconciliation.xlsx")
    a = ap.parse_args(argv)
    if a.org:
        res = run_org(a.org)
    else:
        if not a.books:
            sys.exit("Give an organisation folder, or --books (with --console and --vendor-master if you have them)")
        org = Organisation(org_id="cli", name=Path(a.books).stem, turnover_above_10cr=not a.turnover_below_10cr)
        res = run(a.books, a.console, a.vendor_master, a.ledger_master, org)
    for rep in res.ingest:
        print(rep.summary())
        for i in rep.issues:
            print("  !", i)
    t = res.totals
    print(f"Law {t['law']:,} | Books {t['books']:,} | Return {t['return']:,} | Challans {t['challans']:,} | "
          f"Short {t['short']:,} | Excess {t['excess']:,}")
    if a.cmd == "run":
        write_workbook(res, a.out)
        print(f"Written {a.out} (run {res.run_id})")
        return 0
    sc = score(res, Path(a.org) / "answer_key.xlsx")
    print(f"Accuracy {sc} = {sc.accuracy:.1%}")
    if len(sc.misses):
        print(sc.misses.to_string(index=False))
    return 0 if sc.accuracy == 1 else 1


if __name__ == "__main__":
    sys.exit(main())
