"""Layer 2 - law vs books. Every difference gets a root-cause code, an explanation with amounts,
and a fix that fits the cause."""
from __future__ import annotations

from .law import inr
from .rules.sections import CODE_TO_KEY, SECTIONS

LAW_CODES = {
    "194C-ENTITY-RATE": "Wrong 194C rate for the vendor's entity type",
    "SECTION-MISCLASSIFIED": "Payment booked under the wrong section",
    "RENT-RATE": "Machinery rent and building rent rates swapped",
    "TDS-OMITTED": "TDS due but not deducted",
    "DEDUCTED-BELOW-THRESHOLD": "TDS deducted though no threshold was met",
    "TDS-NOT-APPLICABLE": "TDS deducted where none applies",
    "GST-IN-TDS-BASE": "GST included in the TDS base",
    "CATCH-UP-MISSED": "Threshold crossed but earlier bills not taxed",
    "194Q-FULL-BILL": "194Q charged on the full bill, not the excess over Rs 50 lakh",
    "NO-PAN-RATE": "No PAN but normal rate used",
    "CERTIFICATE-CAP-EXCEEDED": "Certificate rate used beyond its limit or validity",
    "DUPLICATE-BILL": "TDS deducted on a duplicate bill",
    "BASE-DIFFERENCE": "TDS base differs from the taxable value",
    "RATE-DIFFERENCE": "Rate differs from the applicable rate",
    "NATURE-UNCLASSIFIED": "Nature of expense not recognised",
}


def _books_key(r) -> str | None:
    if r["bk_code"] in CODE_TO_KEY:
        return CODE_TO_KEY[r["bk_code"]]
    sec = str(r["bk_section"]).upper().replace(" ", "")
    for k, s in SECTIONS.items():
        if sec and sec == s.old.upper():
            if s.old == "194C":
                return "194C-IND" if abs(r["bk_rate"] - 1.0) < 1e-9 else "194C-OTH"
            return k
    return None


def classify(r) -> tuple[str, str, str]:
    """(code, explanation, fix) for one bill; code is '' when law and books agree."""
    law, bk = int(r["law_tds"]), int(round(r["bk_tds"]))
    lk, bkk = r["law_key"], _books_key(r)
    diff = law - bk
    short = f"{inr(diff)} short" if diff > 0 else f"{inr(-diff)} excess"
    if r["is_dup"]:
        if bk:
            return ("DUPLICATE-BILL", f"Same vendor, invoice no., date and amount as {r['dup_of']}; {inr(bk)} TDS deducted on the duplicate.",
                    "Reverse the duplicate posting and its TDS.")
        return "", "", ""
    if not r["category"]:
        return ("NATURE-UNCLASSIFIED", f"'{r['nature']}' under '{r['expense_head']}' could not be mapped to a TDS section; books show {inr(bk)}.",
                "Add the expense head to the ledger master and re-run.")
    if law == bk and (law == 0 or r["law_code"] == r["bk_code"] or not r["bk_code"]):
        return "", "", ""
    if law and not bk:
        return ("TDS-OMITTED", f"{r['law_section']} TDS of {inr(law)} is due ({r['note']}) but the books deducted nothing.",
                "Deduct from the next payment and deposit with interest at 1% a month; report in the next statement or a correction.")
    if bk and not law:
        if lk and lk != "NIL" and lk in SECTIONS:
            sec = SECTIONS[lk]
            booked_as = f" under {r['bk_section'] or r['bk_code']}" if bkk and bkk != lk else ""
            return ("DEDUCTED-BELOW-THRESHOLD",
                    f"{inr(bk)} deducted{booked_as}, but this is {sec.nature.lower()} under {sec.old} and its thresholds are not met ({r['note']})",
                    "Stop deducting; the vendor claims the excess as credit, or refund it before the statement is filed.")
        return ("TDS-NOT-APPLICABLE", f"{inr(bk)} deducted where no TDS applies ({r['note'] or 'not a TDS payment'}).",
                "Stop deducting; the vendor claims the excess as credit.")
    lsec, bsec = SECTIONS.get(lk), SECTIONS.get(bkk) if bkk else None
    if bsec and lsec and bkk != lk:
        if bsec.family == "194C" and lsec.family == "194C":
            who = "an individual or HUF" if lk == "194C-IND" else "a firm, LLP or company"
            return ("194C-ENTITY-RATE", f"Vendor is {who} (PAN {r['pan_law'] or r['pan']}); 194C rate is {lsec.rate:g}%, books used {r['bk_rate']:g}%: {short}.",
                    "Deduct the shortfall from the next payment and deposit with interest." if diff > 0 else "Correct the rate going forward.")
        if bsec.family == "194I" and lsec.family == "194I":
            return ("RENT-RATE", f"{lsec.nature} is {lsec.old} at {lsec.rate:g}%; books used {bsec.old} at {bsec.rate:g}%: {short}.",
                    "Correct the rate to the right 194I clause going forward." if diff < 0 else "Deduct the shortfall and deposit with interest.")
        return ("SECTION-MISCLASSIFIED", f"{lsec.nature} belongs under {lsec.old} at {lsec.rate:g}%; books used {bsec.old} at {r['bk_rate']:g}%: {short}.",
                f"Deduct the shortfall under code {lsec.code}, deposit with interest and correct the section in the statement."
                if diff > 0 else "Correct the section going forward; the vendor claims the excess.")
    sec = lsec
    if not r["pan_ok"] and r["bk_rate"] < r["law_rate"]:
        return ("NO-PAN-RATE", f"No valid PAN on file - {r['law_rate']:g}% applies; books used {r['bk_rate']:g}%: {short}.",
                "Collect the PAN or deduct at the higher rate; deposit the shortfall with interest.")
    if r["ldc_cert"] and diff > 0 and r["law_rate"] > r["bk_rate"]:
        return ("CERTIFICATE-CAP-EXCEEDED", f"Certificate {r['ldc_cert']} limit used up - {r['note'].split('Certificate')[-1].strip(' .') if 'Certificate' in r['note'] else ''}. "
                f"Books kept {r['bk_rate']:g}%: {short}.",
                "Track certificate use; deduct at the normal rate beyond the limit and deposit the shortfall with interest.")
    if r["gst"] and abs(r["bk_base"] - r["total"]) < 1 and abs(r["total"] - r["taxable"]) >= 1:
        return ("GST-IN-TDS-BASE", f"Books took the invoice total {inr(r['total'])}, including GST of {inr(r['gst'])}, as the TDS base; "
                f"the base is the taxable value {inr(r['taxable'])}: {short}.",
                "Exclude GST shown separately from the base; the vendor claims the excess.")
    if sec and sec.excess_over and r["bk_base"] > r["law_base"]:
        return ("194Q-FULL-BILL", f"194Q charged on the full bill of {inr(r['bk_base'])}; only {inr(r['law_base'])} is above Rs 50 lakh: {short}.",
                "Charge 194Q only on the excess over Rs 50 lakh; the vendor claims the excess.")
    if r["law_base"] > r["bk_base"] + 0.5 and "catch-up" in r["note"]:
        return ("CATCH-UP-MISSED", f"{r['note']} Books deducted on {inr(r['bk_base'])} only: {short}.",
                "Deduct catch-up TDS on the earlier bills and deposit with interest.")
    if abs(r["law_base"] - r["bk_base"]) > 0.5:
        return ("BASE-DIFFERENCE", f"Books base {inr(r['bk_base'])} vs correct base {inr(r['law_base'])}: {short}.",
                "Correct the base." if diff < 0 else "Deduct the shortfall and deposit with interest.")
    return ("RATE-DIFFERENCE", f"Books rate {r['bk_rate']:g}% vs applicable {r['law_rate']:g}%: {short}.",
            "Correct the rate." if diff < 0 else "Deduct the shortfall and deposit with interest.")
