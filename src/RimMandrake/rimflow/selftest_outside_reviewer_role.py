#!/usr/bin/env python3
"""selftest_outside_reviewer_role.py: the outside reviewer's role page gives it three more job kinds it can do.

Item RIMMANDRAKE_WIDEN_OUTSIDE_REVIEWER_ROLE_THREE_MORE_JOB_KINDS. The outside reviewer (a model that is not Claude,
on a machine that Archmagi cannot reach) reads only src/RimMandrake/rimflow/roles/outside_reviewer.md. A job kind it
can do needs, on that page: where its input comes from, where its output goes (a repo path and a branch
`outside-review/...`), when to stop, and what counts as significant. Covered, on files and imports only (no ledger
read, nothing written):
  kinds       a `## Job kind: <name>` section exists for each of the four kinds (blind review of new machinery,
              scan of unread pipeline files, rulings digest, def audit), and each has its Input, Output, Stop and
              Significant lines. The scan is the owner's ruling of 2026-12-02 (item
              RIMMANDRAKE_ENACT_GEMINI_READS_UNREAD_PIPELINE_CODE_FIXES_FIRST).
  outputs     each Output line names a repo path in backticks and a branch under `outside-review/`
  inputs      each repo path that an Input line names exists (a rename breaks the page, not the reviewer's night)
  commands    each `python3 -c` one-liner of the page compiles, and each module attribute it calls exists
  reaches     the lander never lands a digest, or an audit with a finding, by itself: a reader reads each and files
              each finding as a ticket. An audit that reads zero findings lands by the lander, since its reader has
              nothing to file (item RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_B35688871261)
  probes      removing the digest's Stop line or the scan's output path makes the page fail
Exit 0 all pass; 1 a check failed.
"""
import ast
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ROLE = os.path.join(HERE, "roles", "outside_reviewer.md")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils"))

KINDS = ("blind review of new machinery", "scan of unread pipeline files", "rulings digest", "def audit")
FIELDS = ("Input", "Output", "Stop", "Significant")
FAILS = []


def check(ok, what):
    print(("PASS  " if ok else "FAIL  ") + what)
    if not ok:
        FAILS.append(what)


def sections(text):
    """-> {kind name (lower case): section text} for each `## Job kind: <name>` heading."""
    out = {}
    parts = re.split(r"(?m)^## ", text)
    for p in parts[1:]:
        head, _, body = p.partition("\n")
        m = re.match(r"Job kind: (.+)", head.strip())
        if m:
            out[m.group(1).strip().lower()] = body
    return out


def field(body, name):
    """-> the text of the bullet `- <name>: ...` (with its indented continuation lines), or None."""
    m = re.search(r"(?m)^- %s: (.+(?:\n  .+)*)" % re.escape(name), body)
    return m.group(1) if m else None


def problems(text):
    """-> a list of what the page lacks, for the kinds and fields."""
    out = []
    secs = sections(text)
    for k in KINDS:
        if k not in secs:
            out.append("no section `## Job kind: %s`" % k)
            continue
        for f in FIELDS:
            if not field(secs[k], f):
                out.append("%s: no `- %s:` line" % (k, f))
        o = field(secs[k], "Output") or ""
        path = re.search(r"`(?!outside-review/)[\w./<>-]+/[\w./<>-]+`", o)
        branch = re.search(r"`outside-review/[^`]+`", o)
        if not path or not branch:
            out.append("%s: the Output line names no repo path and branch outside-review/" % k)
    return out


def main():
    text = open(ROLE, encoding="utf-8").read()
    probs = problems(text)
    check(not probs, "kinds + outputs: four job kinds, each with Input, Output (path and branch), Stop, Significant"
          + ("" if not probs else ": " + "; ".join(probs)))

    secs = sections(text)
    missing = []
    for k in KINDS:
        for p in re.findall(r"`((?:src|design|infrastructure|skills)/[^`<>*\s]+)`", field(secs.get(k, ""), "Input")
                            or ""):
            if not os.path.exists(os.path.join(ROOT, p)):
                missing.append(p)
    check(not missing and all(k in secs for k in KINDS),
          "inputs: each repo path that an Input line names exists" + ("" if not missing else ": " + ", ".join(missing)))

    # the page's one-liners: they must compile and each `X.attr` they call on an imported rimflow module must exist
    bad = []
    lines = re.findall(r'(?m)^\s*python3 -c "(.+)"', text)
    for code in lines:
        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            bad.append("does not compile: %s (%s)" % (code[:60], e))
            continue
        aliases = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    aliases[a.asname or a.name] = a.name
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in aliases \
                    and aliases[node.value.id] not in ("sys", "os"):
                try:
                    mod = __import__(aliases[node.value.id])
                except Exception as e:  # noqa: BLE001 — any import failure is the finding
                    bad.append("%s does not import: %s" % (aliases[node.value.id], e))
                    continue
                if not hasattr(mod, node.attr):
                    bad.append("%s has no %s" % (aliases[node.value.id], node.attr))
    check(len(lines) >= 4 and not bad, "commands: %d one-liners compile and name real attributes%s"
          % (len(lines), "" if not bad else ": " + "; ".join(sorted(set(bad)))))

    import outside_review_lander as L
    outs = []
    for k in ("rulings digest", "def audit"):
        outs += re.findall(r"`((?:design|infrastructure)/[^`\s]+\.md)`", field(secs.get(k, ""), "Output") or "")
    found = "- animal-density a.xml:3 BiomeDef : no animal spawns\n\nread: 2 XML files; findings: 1; could not look: 0\n"
    zero = "No findings.\n\nread: 2 XML files; findings: 0; could not look: 0\n"
    landed_alone = []
    for p in outs:
        p = p.replace("<Mod>", "Pyrelands")
        if L.allowed(p) or L.zero_finding_audit(p, found) or (p.startswith(L.DEF_AUDIT) and "<" not in p
                                                               and not L.zero_finding_audit(p, zero)):
            landed_alone.append(p)
    check(len(outs) >= 2 and not landed_alone,
          "reaches: the digest and an audit with a finding wait for a reader; an audit with zero findings lands"
          + ("" if not landed_alone else ": " + ", ".join(landed_alone)))

    if "rulings digest" in secs:
        planted = text.replace(secs["rulings digest"], re.sub(r"(?m)^- Stop: .+(?:\n  .+)*\n", "",
                                                              secs["rulings digest"]))
        check(any("rulings digest: no `- Stop:`" in p for p in problems(planted)),
              "probe: a page with the digest's Stop line removed is red")
    else:
        check(False, "probe: no digest section to plant a fault in")

    scan_output = field(secs.get("scan of unread pipeline files", ""), "Output")
    if scan_output:
        planted = text.replace("- Output: " + scan_output, "- Output: branch `outside-review/scan`", 1)
        check(any(p.startswith("scan of unread pipeline files: the Output line") for p in problems(planted)),
              "probe: a scan Output line with only its branch is red")
    else:
        check(False, "probe: no scan Output line to plant a fault in")

    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
