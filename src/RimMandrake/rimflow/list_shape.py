#!/usr/bin/env python3
"""list_shape.py: the split of a ticket. An item gets parts, each with a check that tests the need (and its "what would pass
this check and leave the need unmet?" line), or a route. No model, no tokens. Page design/specs/2026-11-23-list-shape/
boundary.md; selftest selftest_list_shape.py.

    python3 src/RimMandrake/rimflow/list_shape.py holds ID          exit 0 every part's check holds; 1 one fails or is
                                                                    routed; 2 could not look (no parts, a blind check)

The write is `rimflow shape <ID> --parts '<json list>' [--size small|large]` (cli.cmd_shape, which calls `write_fields`).
A part: {"name", "effect": check or None, "fooled_by": str or None, "route": None or {"who", "ask", "resumes"},
"holds_why": optional}. The checks are list_effect's forms.
"""
import argparse
import json
import shlex
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

ROUTES = ("judge", "owner", "conductor", "review")
SIZES = ("small", "large")
HOLDS_CMD = "cmd:python3 src/RimMandrake/rimflow/list_shape.py holds %s"
CLOSED = ("done", "dropped", "superseded")


def _text(v):
    return v.strip() if isinstance(v, str) and v.strip() else None


def route_ok(r):
    """-> True when r is a hand-over: a known `who`, and a non-empty `ask` and `resumes`."""
    return (isinstance(r, dict) and r.get("who") in ROUTES and bool(_text(r.get("ask")))
            and bool(_text(r.get("resumes"))))


def _check_ok(text):
    import list_effect as LE
    return bool(_text(text)) and LE.parse(text)["kind"] != "unreadable"


def _name(p, i):
    return str((p.get("name") if isinstance(p, dict) else None) or "part %d" % (i + 1))


def shaped(parts):
    """-> {"shaped", "unshaped", "weak"}. A part is shaped when it has a check a program can read, or a full route.
    "weak" names each check part with no fooled_by line: a mark for the page and the audit, never a stop."""
    unshaped, weak = [], []
    for i, p in enumerate(parts or []):
        n = _name(p, i)
        if not isinstance(p, dict):
            unshaped.append(n)
            continue
        if _check_ok(p.get("effect")):
            if not _text(p.get("fooled_by")):
                weak.append(n)
        elif not route_ok(p.get("route")):
            unshaped.append(n)
    return {"shaped": bool(parts) and not unshaped, "unshaped": unshaped, "weak": weak}




def first_route(parts):
    for p in parts or []:
        if isinstance(p, dict) and not _check_ok(p.get("effect")) and route_ok(p.get("route")):
            return p["route"]
    return None


def item_check(iid, parts):
    """-> the item's one outcome check: a lone check part's own check; the holds command when there is more than one
    part; None when no part has a check."""
    checks = [p["effect"].strip() for p in parts or [] if isinstance(p, dict) and _check_ok(p.get("effect"))]
    if not checks:
        return None
    if len(parts) == 1:
        return checks[0]
    return HOLDS_CMD % iid


# ---- the write (cli.cmd_shape) -------------------------------------------------------------------------------------

REPAIR = ("each part needs an outcome check (path-has:<repo path>::<text>, path-lacks:<repo path>::<text> or "
          "cmd:<command>) with its fooled_by line, or a route {\"who\": one of %s, \"ask\": \"<what is asked>\", "
          "\"resumes\": \"<what resumes the item>\"}" % "|".join(ROUTES))


def read_parts(text):
    """`--parts` text (a JSON list, or {"parts": [...]}, or @<path>) -> (parts, None) or (None, why)."""
    t = (text or "").strip()
    if t.startswith("@"):
        try:
            with open(t[1:], encoding="utf-8") as f:
                t = f.read()
        except OSError as e:
            return None, "the parts file cannot be read: %s" % e
    try:
        v = json.loads(t)
    except ValueError as e:
        return None, "the parts are not JSON (%s); give a JSON list of parts" % e
    if isinstance(v, dict) and isinstance(v.get("parts"), list):
        v = v["parts"]
    if not isinstance(v, list):
        return None, "the parts are not a JSON list"
    return v, None


def write_fields(iid, parts, size, gate):
    """-> (fields for the `shape` event, notes) or (None, refusal). gate(check, holds_why) -> (seen, refusal) is
    list_effect.attach_gate bound to the item. Nothing is written on a refusal; the refusal names each part and the
    repair, so the same run repairs it and writes again."""
    size = size or "small"
    if size not in SIZES:
        return None, "the size %r is not one of %s" % (size, ", ".join(SIZES))
    s = shaped(parts)
    if not s["shaped"]:
        if not parts:
            return None, "no parts: an empty split is not a split. Repair: %s." % REPAIR
        return None, "not shaped: %s. Repair: %s." % (", ".join(s["unshaped"]), REPAIR)
    names = [_name(p, i) for i, p in enumerate(parts)]
    if len(set(names)) != len(names):
        return None, "two parts share a name (%s); give each part its own name" % ", ".join(names)
    out, refusals = [], []
    for n, p in zip(names, parts):
        q = {"name": n, "effect": None, "fooled_by": _text(p.get("fooled_by")), "route": None}
        if _check_ok(p.get("effect")):
            q["effect"] = p["effect"].strip()
            seen, refusal = gate(q["effect"], _text(p.get("holds_why")))
            if refusal:
                refusals.append("part %s: %s" % (n, refusal))
                continue
            q["seen"] = seen
            if _text(p.get("holds_why")):
                q["holds_why"] = p["holds_why"].strip()
        else:
            r = p["route"]
            q["route"] = {"who": r["who"], "ask": r["ask"].strip(), "resumes": r["resumes"].strip()}
        out.append(q)
    if refusals:
        return None, "the step-1 gate refused a part's check:\n" + "\n".join(refusals)
    ev = {"parts": out, "size": size}
    check = item_check(iid, out)
    if check:
        ev["check"] = check
        ev["seen"] = (out[0]["seen"] if check == out[0].get("effect") else
                      {"verdict": "fails", "why": "each check part passed the step-1 gate at shape"})
    notes = []
    if s["weak"]:
        notes.append("weak (no 'what would pass this check and leave the need unmet' line; marked for the page and "
                     "the weekly audit, not stopped): %s" % ", ".join(s["weak"]))
    return ev, notes


# ---- the item check -------------------------------------------------------------------------------------------------

def own_check(effect, iid):
    """-> True when the check is `cmd:python3 src/RimMandrake/rimflow/list_shape.py holds <iid>`: the item's own check."""
    if not iid or not isinstance(effect, str) or not effect.startswith("cmd:"):
        return False
    try:
        return shlex.split(effect[4:]) == ["python3", "src/RimMandrake/rimflow/list_shape.py", "holds", iid]
    except ValueError:
        return False


def holds_parts(parts, root, run=None, iid=None):
    """-> (code, lines): 0 every part holds; 1 one fails or is routed; 2 none fails and one could not be looked at, or
    no parts. A routed part never holds: it keeps the item open until it is re-shaped. A part that runs its own item's
    check (iid) could not be looked at: run, it would start itself without end."""
    if not parts:
        return 2, ["the item has no parts to check"]
    if run is None:
        import list_effect as LE
        run = LE.run
    fails = blind = 0
    lines = []
    for i, p in enumerate(parts):
        n = _name(p, i)
        if not isinstance(p, dict):
            blind += 1
            lines.append("%s: unreadable part" % n)
        elif own_check(p.get("effect"), iid):
            blind += 1
            lines.append("%s: runs its own item's check (%s): not run, it would start itself without end" % (
                n, p["effect"]))
        elif _check_ok(p.get("effect")):
            v, out = run(p["effect"], root)
            fails += v == "fails"
            blind += v not in ("holds", "fails")
            lines.append("%s: %s (%s) %s" % (n, v, p["effect"], " ".join(str(out or "").split())[:200]))  # cut-ok: terminal display
        elif route_ok(p.get("route")):
            fails += 1
            r = p["route"]
            lines.append("%s: routed to %s (%s); resumes on %s" % (n, r["who"], r["ask"], r["resumes"]))
        else:
            blind += 1
            lines.append("%s: neither a check nor a route" % n)
    return (1 if fails else 2 if blind else 0), lines


def holds_text(iid, w, root, run=None):
    """-> (code, text): the answer of `holds <ID>` on the ledger world w, as holds_main prints it. check_once.py calls it
    in the beat's own process, with the world that beat already read."""
    it = w.items.get(iid)
    if it is None:
        return 2, "UNMEASURED: %s has never been filed" % iid
    code, lines = holds_parts((it.shape or {}).get("parts"), root, run=run, iid=iid)
    return code, "\n".join(list(lines) + [{0: "HOLDS", 1: "FAILS", 2: "UNMEASURED"}[code] + ": %s" % iid])


def holds_main(iid):
    try:
        import list_effect as LE
        w = LE._world()
    except Exception as e:  # noqa: BLE001 - could not look is never a verdict
        print("UNMEASURED: the ledger could not be read (%s: %s)" % (type(e).__name__, e))
        return 2
    code, text = holds_text(iid, w, LE.check_root())
    print(text)
    return code


# ---- status ---------------------------------------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    h = sub.add_parser("holds")
    h.add_argument("id")
    o = ap.parse_args(argv)
    return holds_main(o.id)


if __name__ == "__main__":
    sys.exit(main())
