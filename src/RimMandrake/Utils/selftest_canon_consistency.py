#!/usr/bin/env python3
"""selftest_canon_consistency.py -- offline selftest for canon_consistency.py.

Verifies:
1. save_baseline() and CLI `--baseline bare.json --update-baseline` handle bare filenames
   (os.path.dirname(path) == "") without crashing with FileNotFoundError.
2. find_contradictions() always cites two DISTINCT docs (doc_a != doc_b) when documents
   overlap on one value (e.g. doc A mentions v1 & v2 while doc B mentions v1).
3. Same-doc restatements are not flagged; severity ranking (BEDROCK > RULED_VS_RULED >
   RULED_VS_UNCONFIRMED), thin coverage, changed-ruling worklist, and --strict exit code.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "canon_consistency.py")
sys.path.insert(0, HERE)
import canon_consistency as cc  # noqa: E402

FAILS = []
CHECKED = [0]


def check(label, cond, detail=""):
    CHECKED[0] += 1
    if cond:
        print("  ok   %s" % label)
    else:
        print("  FAIL %s%s" % (label, ("  -- " + str(detail)) if detail else ""))
        FAILS.append(label)


def _claim(doc, line, entity, attr, val, certainty="RULED", text=None):
    return {
        "kind": "prose",
        "entity": entity,
        "attribute": attr,
        "value": val,
        "certainty": certainty,
        "text": text or f"{entity} {attr} {val}",
        "provenance": {"doc": doc, "line_start": line, "line_end": line},
    }


def main() -> int:
    # 1. Cross-doc contradiction with overlapping docs must cite two distinct documents
    extracted_overlap = {
        "/tmp/doc_a.md": ("h1", [
            _claim("doc_a.md", 10, "WaterTarget", "ratio", "8%", "RULED"),
            _claim("doc_a.md", 20, "WaterTarget", "ratio", "25%", "RULED"),
        ]),
        "/tmp/doc_b.md": ("h2", [
            _claim("doc_b.md", 5, "WaterTarget", "ratio", "8%", "RULED"),
        ]),
    }
    findings = cc.find_contradictions(extracted_overlap)
    check("overlapping cross-doc contradiction is detected", len(findings) == 1, findings)
    if findings:
        f = findings[0]
        check("overlapping cross-doc contradiction cites two DISTINCT docs (doc_a != doc_b)",
              f["doc_a"] != f["doc_b"] and {f["doc_a"], f["doc_b"]} == {"doc_a.md", "doc_b.md"},
              (f["doc_a"], f["doc_b"]))
        check("overlapping cross-doc contradiction severity is RULED_VS_RULED",
              f["severity"] == "RULED_VS_RULED", f["severity"])

    # 2. Same-doc only disagreement is NOT flagged
    extracted_same = {
        "/tmp/doc_a.md": ("h1", [
            _claim("doc_a.md", 10, "WaterTarget", "ratio", "8%", "RULED"),
            _claim("doc_a.md", 20, "WaterTarget", "ratio", "25%", "RULED"),
        ]),
    }
    check("same-doc restatement is not flagged as cross-doc contradiction",
          cc.find_contradictions(extracted_same) == [])

    # 3. Severity ranking: BEDROCK_VIOLATION sorts before RULED_VS_RULED
    extracted_sev = {
        "/tmp/a.md": ("ha", [
            _claim("a.md", 1, "Alpha", "limit", "10", "RULED"),
            _claim("a.md", 2, "Beta", "law", "arc", "BEDROCK"),
        ]),
        "/tmp/b.md": ("hb", [
            _claim("b.md", 1, "Alpha", "limit", "20", "RULED"),
            _claim("b.md", 2, "Beta", "law", "latitude", "TENTATIVE"),
        ]),
    }
    sev = cc.find_contradictions(extracted_sev)
    check("severity ranking puts BEDROCK_VIOLATION ahead of RULED_VS_RULED",
          [x["severity"] for x in sev] == ["BEDROCK_VIOLATION", "RULED_VS_RULED"],
          [x["severity"] for x in sev])

    # 4. Thin coverage
    thin = cc.find_thin_coverage(extracted_overlap, threshold=1)
    check("thin coverage excludes entities with >=2 ruled mentions", thin == [], thin)
    thin_sev = cc.find_thin_coverage(extracted_sev, threshold=1)
    check("thin coverage flags entity with 1 ruled/bedrock mention (beta)",
          [t["entity"] for t in thin_sev] == ["beta"], thin_sev)

    # 5. Changed-ruling worklist
    base = {"docs": {
        "a.md": {"hash": "oldhash", "ruled_triples": [["alpha", "limit", "10"]]},
    }}
    wl, unb = cc.build_worklist(
        {os.path.join(cc.ROOT, "a.md"): ("newhash", [_claim("a.md", 1, "Alpha", "limit", "20", "RULED")]),
         os.path.join(cc.ROOT, "new.md"): ("hnew", [])},
        base,
    )
    check("worklist reports RULING_CHANGED_OR_REMOVED and NEW_RULING on hash change",
          {w["kind"] for w in wl} == {"RULING_CHANGED_OR_REMOVED", "NEW_RULING"}, wl)
    check("worklist reports unbaselined doc separately", unb == ["new.md"], unb)

    # 6. Bare filename --baseline with --update-baseline does NOT crash (os.path.dirname == "")
    with tempfile.TemporaryDirectory() as td:
        doc1 = os.path.join(td, "doc1.md")
        doc2 = os.path.join(td, "doc2.md")
        with open(doc1, "w", encoding="utf-8") as fh:
            fh.write("# Rulings\n\n**Pyrelands** heat cap is 80 — owner ruling.\n")
        with open(doc2, "w", encoding="utf-8") as fh:
            fh.write("# Rulings\n\n**Pyrelands** heat cap is 95 — owner ruling.\n")

        p = subprocess.run(
            [sys.executable, TOOL, doc1, "--baseline", "bare_baseline.json", "--update-baseline"],
            cwd=td, capture_output=True, text=True, timeout=60,
        )
        check("CLI --baseline bare_baseline.json --update-baseline exits 0",
              p.returncode == 0, p.stderr)
        check("CLI wrote bare_baseline.json in cwd",
              os.path.isfile(os.path.join(td, "bare_baseline.json")))

        # 7. --strict exits 1 on RULED_VS_RULED contradiction and 0 on clean single doc
        p_clean = subprocess.run(
            [sys.executable, TOOL, doc1, "--baseline", "bare_baseline.json", "--strict"],
            cwd=td, capture_output=True, text=True, timeout=60,
        )
        check("CLI --strict exits 0 when no alarm contradictions exist",
              p_clean.returncode == 0, p_clean.stdout + p_clean.stderr)
        p_strict = subprocess.run(
            [sys.executable, TOOL, doc1, doc2, "--baseline", "bare_baseline.json", "--strict"],
            cwd=td, capture_output=True, text=True, timeout=60,
        )
        check("CLI --strict exits 1 on RULED_VS_RULED contradiction",
              p_strict.returncode == 1 and "RULED_VS_RULED" in p_strict.stdout,
              (p_strict.returncode, p_strict.stdout + p_strict.stderr))

    print("\n%d assertion(s) checked, %d failed" % (CHECKED[0], len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
