"""Convert hand-collected source files into the plain-text format the loader reads.

Build-time only (needs beautifulsoup4 and openpyxl from requirements-build.txt).

  sources/raw-html/hdfc-statements.html   -> sources/text/hdfc-statements.txt   (HDFC FAQ accordion saved from the page)
  sources/raw-html/amfi-investor-faqs.html -> sources/text/amfi-investor-faqs.txt (AMFI accordion)
  sources/hdfc/hdfc-ter-report.xls         -> sources/text/hdfc-ter-report.txt   (daily TER file, one block per scheme)

Text format: blocks separated by a blank line, lines starting with "#" are comments, and a
block may begin with "@scheme=<slug>" and/or "@url=<url>" lines.

Run: python scripts/prepare_sources.py
"""
from __future__ import annotations

import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config

SRC = config.SOURCES_DIR
OUT = SRC / "text"


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\xa0", " ")).strip()


def qa_block(q: str, a: str) -> str:
    return f"Q: {q}\nA: {a}"


def write(name: str, header: str, blocks: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(header.strip() + "\n\n" + "\n\n".join(blocks) + "\n", encoding="utf-8")
    print(f"wrote sources/text/{name}: {len(blocks)} blocks")


def hdfc_statements() -> None:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup((SRC / "raw-html" / "hdfc-statements.html").read_text(encoding="utf-8"), "html.parser")
    blocks = []
    for li in soup.select("li.iKsLYa_item"):
        q = clean(li.select_one("button p").get_text(" "))
        q = re.sub(r"^\d+\.\s*", "", q)
        content = li.select_one(".iKsLYa_content")
        for br in content.find_all("br"):
            br.replace_with(" ")
        blocks.append(qa_block(q, clean(content.get_text(" "))))
    write("hdfc-statements.txt",
          "# HDFC Mutual Fund: Download Account Statement page FAQs. Saved from https://www.hdfcfund.com/services/consolidated-account-statement on 2026-12-05.",
          blocks)


def amfi_faqs() -> None:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup((SRC / "raw-html" / "amfi-investor-faqs.html").read_text(encoding="utf-8"), "html.parser")
    blocks = []
    for item in soup.select("div.MuiAccordion-root"):
        q = clean(item.select_one("h3 button p").get_text(" "))
        region = item.select_one(".MuiAccordionDetails-root")
        paras = [clean(p.get_text(" ")) for p in region.find_all(["p", "li"])]
        a = " ".join(p for p in paras if p)
        if q and a:
            blocks.append(qa_block(q, a))
    write("amfi-investor-faqs.txt",
          "# AMFI (Association of Mutual Funds in India): Investor Service FAQs. Saved from https://www.amfiindia.com/investor/become-mf-distributor?zoneName=InvestorService on 2026-12-05.",
          blocks)


# xlsx column positions after [name, code, date]: Regular plan 3..7, Direct plan 8..12
COLS = ("base expense ratio", "brokerage cost", "transaction cost", "statutory levies including GST", "total TER")
TER_NAMES = {  # name in the TER file -> scheme slug
    "HDFC Large Cap Fund": "large-cap",
    "HDFC Flexi Cap Fund": "flexi-cap",
    "HDFC ELSS - Tax Saver Fund": "elss",
    "HDFC Mid Cap Fund": "mid-cap",
}


def ter_report() -> None:
    import datetime as dt

    import openpyxl

    path = SRC / "hdfc" / "hdfc-ter-report.xls"  # actually an .xlsx file saved with an .xls name
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "ter.xlsx"
        shutil.copy(path, copy)
        ws = openpyxl.load_workbook(copy, data_only=True).active
        rows = [r for r in ws.iter_rows(values_only=True) if r and r[0] in TER_NAMES]

    def d(s: str) -> dt.date:
        return dt.datetime.strptime(s, "%d-%b-%Y").date()

    def fmt(vals) -> str:
        return ", ".join(f"{n} {v:.2f}%" for n, v in zip(COLS, vals))

    blocks = []
    last_day = max(d(r[2]) for r in rows)
    for name, slug in TER_NAMES.items():
        mine = sorted((r for r in rows if r[0] == name), key=lambda r: d(r[2]))
        latest = mine[-1]
        first = mine[0]
        reg, dire = latest[3:8], latest[8:13]
        dmin, dmax = min(r[12] for r in mine), max(r[12] for r in mine)
        rmin, rmax = min(r[7] for r in mine), max(r[7] for r in mine)
        disp = config.SCHEME_BY_SLUG[slug]["name"]
        month = f"{d(latest[2]):%B %Y}"
        blocks.append(
            f"@scheme={slug}\n"
            f"Q: What is the Total Expense Ratio (TER) breakdown of {disp} on {latest[2]}?\n"
            f"A: As per the HDFC Mutual Fund Total Expense Ratio report, on {latest[2]} the Direct Plan of {disp} had a total TER of "
            f"{dire[4]:.2f}% ({fmt(dire[:4])}). The Regular Plan had a total TER of {reg[4]:.2f}% ({fmt(reg[:4])}). "
            f"TER is reported daily: during {month} the Direct Plan total TER ranged from {dmin:.2f}% to {dmax:.2f}% "
            f"and the Regular Plan total TER from {rmin:.2f}% to {rmax:.2f}% (report covers {first[2]} to {latest[2]})."
        )
    write("hdfc-ter-report.txt",
          f"# HDFC Mutual Fund: Total Expense Ratio (TER) report, daily TER to {last_day:%d-%b-%Y}. Source file: sources/hdfc/hdfc-ter-report.xls, "
          "downloaded from https://www.hdfcfund.com/statutory-disclosure/total-expense-ratio-of-mutual-fund-schemes/reports",
          blocks)


if __name__ == "__main__":
    hdfc_statements()
    amfi_faqs()
    ter_report()
