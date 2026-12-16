"""PASS-59-682: code comments must not cite review-ledger ids (B06#8 style).

Those ledgers are gitignored, so a stranger cannot look the id up. A comment
says why in words, or cites a roadmap id (PASS-59-NNN).
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER_REF = re.compile(r"\bB\d\d#\d+\b")
SCAN_DIRS = ("templates", "static/js", "routes", "services", "scraper")
SUFFIXES = {".html", ".js", ".py"}


def test_no_review_ledger_ids_in_source():
    hits = []
    for d in SCAN_DIRS:
        for p in (ROOT / d).rglob("*"):
            if p.suffix not in SUFFIXES or p.name.endswith(".bundle.js"):
                continue
            for n, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                if LEDGER_REF.search(line):
                    hits.append(f"{p.relative_to(ROOT)}:{n}")
    assert not hits, "review-ledger ids in comments: " + ", ".join(hits)
