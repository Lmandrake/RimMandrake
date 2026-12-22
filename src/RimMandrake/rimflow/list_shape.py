#!/usr/bin/env python3
"""list_shape.py: the Workshop Pipeline's ticket split. An item with no outcome check gets parts, each with a check that tests
the need (and its "what would pass this check and leave the need unmet?" line), or a route. No model, no tokens.

Item RIMMANDRAKE_BUILD_SHAPE_STAGE_CHECK_TESTS_THE_NEED_NOT_PAPER, step 4 of
design/specs/2026-11-22-coordination-every-agent-must-use/plan.md (§Shape). Page design/specs/2026-11-23-list-shape/
boundary.md; selftest selftest_list_shape.py; acceptance acceptance/step4_shape_accept.py. Why: on 2026-11-23 about 70 of
1,527 open items carried an outcome check, so the lane (list_dispatch.py) could see only those.

    python3 src/RimMandrake/rimflow/list_shape.py holds ID          exit 0 every part's check holds; 1 one fails or is
                                                                    routed; 2 could not look (no parts, a blind check)
    python3 src/RimMandrake/rimflow/list_shape.py status [ID...]    the Shape facts of open items: due, shaped, weak, routed

The write is `rimflow shape <ID> --parts '<json list>' [--size small|large]` (cli.cmd_shape, which calls
`write_fields`), and `rimflow shape <ID> --enter` names an old item for intake (`--leave` takes it off). The lane starts a work run
with the intake instructions from roles/list_shape.md, rendered by `intake_text`.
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
BRIEF = os.path.join(HERE, "roles", "list_shape.md")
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


OWED = "owed"      # owed.KIND: an owed act is its filer's own (owed.py); the lane takes no run on it


def filer_owns(x):
    """-> why the lane leaves a ticket to its filer, or None. x: a model.Item, a facts() dict or a lane row dict. A ticket
    of kind `owed` is its filer's own act (boundary an-owed-ticket-is-never-due), and a job that the user does himself is
    his (his_own_job). This is the state guard that replaced
    the 24-hour wait before a ticket with no check (removed 2026-11-29 on the owner's order: "No pauses on crap like
    that."); a live lease, a live run, a wait, a block, a route and `pipe off` are the lane's other guards."""
    own = own_by_kind(x) or his_own_job(x)
    if own:
        return own
    claimed = x.get("window_claim") if isinstance(x, dict) else getattr(x, "window_claim", False)
    state = x.get("state") if isinstance(x, dict) else getattr(x, "state", None)
    if claimed and state in ("ready", "doing"):
        return ("the Conductor window claimed it (no run's unit on the claim): he works it, so no lane launches a "
                "second worker on it")
    return None


def his_own_job(x):
    """-> why a ticket is a job that the user does himself, or None: it is filed for OWNER and it needs owner (boundary
    his-own-job-is-never-the-lanes). One field alone is not the mark: an agent works a ticket for OWNER that needs
    offline, and it prepares a ticket for BENCH that needs owner. A direct line keeps its own mark."""
    def g(name):
        return x.get(name) if isinstance(x, dict) else getattr(x, name, None)
    if g("owner") == "OWNER" and g("needs") == "owner" and not _direct_mark(x, g("kind")):
        return ("it is the user's own job (filed for OWNER, needs owner): the user does it, so the lane shapes, bundles "
                "and launches nothing on it until `rimflow needs <ID> --to offline` hands it to an agent")
    return None


def own_by_kind(x):
    """-> why a ticket is its holder's own by what it is (kind owed, or a direct line marked mine or taken by a run), or
    None: filer_owns without the window claim, for the page's stage and its graph of tickets by hour."""
    kind = x.get("kind") if isinstance(x, dict) else getattr(x, "kind", None)
    if str(kind or "").strip().lower() == OWED:
        return "it is an owed act (kind owed): its filer's own work, so the lane shapes, bundles and launches nothing on it"
    # the direct line (boundary 2026-12-05-direct-line): a line marked mine is the Conductor's; an open line taken by a
    # run is that run's to its end; an open line is any one free worker's (the lane may start it once, short path)
    mark = _direct_mark(x, kind)
    if mark and mark != "open":
        return ("it is a direct line (%s): known work its holder does to its end, so the lane shapes, bundles and "
                "launches nothing on it" % ("taken by one run" if mark == "taken" else "mine: the Conductor's"))
    return None


def _direct_mark(x, kind):
    """-> "mine" | "open" | "taken" | None. A dict row carries `direct` (the mark word, or a note text read as mine);
    with no `direct` key a row of kind direct is mine. A model.Item carries `direct` = (ts, text, mark, unit)."""
    if isinstance(x, dict):
        if "direct" not in x:
            return "mine" if str(kind or "").strip().lower() == "direct" else None
        v = x.get("direct")
        if not v:
            return None
        v = v[2] if isinstance(v, (list, tuple)) and len(v) > 2 else v
        return v if v in ("mine", "open", "taken") else "mine"
    v = getattr(x, "direct", None)
    return (v[2] if len(v) > 2 else "mine") if v else None


def needs_shape_run(item):
    """item = {"effect", "route", "parts"} -> True when the item has no check, no route and no shaped split."""
    item = item or {}
    if _text(item.get("effect")) or route_ok(item.get("route")):
        return False
    return not shaped(item.get("parts"))["shaped"]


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


def due(item, cfg, now):
    """item = {"effect", "route", "parts", "named": epoch or None, "filed": epoch or None, "kind"} -> (bool, why).
    Due for Work intake: not of kind owed (filer_owns), no check, no route, no shaped split, and named, or filed at or
    after shape_from, at the first tick after its filing (an old item enters only when someone names it: plan §What the
    plan does not do). No wait by time stands before a new ticket (boundary a-new-ticket-is-due-at-the-first-tick)."""
    item = item or {}
    own = filer_owns(item)
    if own:
        return False, own
    if not needs_shape_run(item):
        if _text(item.get("effect")):
            return False, "it carries an outcome check"
        if route_ok(item.get("route")):
            return False, "it is routed to %s" % item["route"]["who"]
        return False, "it is shaped already"
    if item.get("named"):
        return True, "named for intake at %s" % _pac(item["named"])
    if item.get("guard_return"):
        return True, item["guard_return"]
    frm = (cfg or {}).get("shape_from")
    filed = item.get("filed")
    if not frm:
        return False, "it was never named for intake, and no shape_from is set, so no unshaped item enters by itself"
    frm = _epoch(frm)
    if frm is None:
        return False, "shape_from could not be read"
    if filed is None or filed < frm:
        return False, "filed before Shape went live (%s) and never named (`rimflow shape <ID> --enter`)" % _pac(frm)
    return True, "filed %.1f h ago with no check and no route" % ((now - filed) / 3600)


def _epoch(v):
    if isinstance(v, (int, float)):
        return float(v)
    import model as LM
    return LM.epoch(v)


def _pac(t):
    import datetime as dt
    pac = dt.timezone(dt.timedelta(hours=-8), "PST")
    return dt.datetime.fromtimestamp(t, pac).strftime("%Y-%m-%d %I:%M %p %Z").replace(" 0", " ")


def facts(item):
    """model.Item -> {"effect", "route", "parts", "size", "weak", "named", "filed", "shape_at", "shape_unit", "kind"}: the Shape
    facts the lane and the stage view read. The route is the first part that is routed and has no check. shape_at and
    shape_unit: when the last split was written, and by which unit (None: a window)."""
    sh = getattr(item, "shape", None) or {}
    parts = sh.get("parts")
    named = getattr(item, "shape_named", None)
    import model as LM
    created = getattr(item, "created_at", None)
    return {"effect": getattr(item, "effect", None), "route": first_route(parts), "parts": parts,
            "size": sh.get("size"), "weak": shaped(parts)["weak"] if parts else [],
            "named": _epoch(named) if named else None, "filed": LM.epoch(created) if created else None,
            "shape_at": LM.epoch(sh["at"]) if sh.get("at") else None, "shape_unit": sh.get("unit"),
            "guard_return": guard_return(item), "kind": getattr(item, "kind", None),
            "direct": getattr(item, "direct", None), "window_claim": getattr(item, "window_claim", False),
            "state": getattr(item, "state", None),
            "owner": getattr(item, "owner", None), "needs": getattr(item, "needs", None)}


def guard_return(item):
    """-> why a reopened live promise is due for Shape now, or None (boundary a-kept-promise-that-owes-a-guard-enters-
    shape). A closed item that an outage reopened (`live_from`), whose promise holds again (no `live_broken`), stays
    open only because it owes a guard (model.guard_owed: `kept` leaves such a fix open). With no check it has no other
    route: the alarm routes act on a broken promise, and an item filed before shape_from enters Shape only when named.
    Measured 2026-11-28: three such items sat `ready` from Nov 19 to 25 with nothing started. A started repair (doing)
    stays its holder's."""
    import model as LM
    if (getattr(item, "state", None) not in ("ready", "proposed") or not getattr(item, "live", None)
            or not getattr(item, "live_from", None) or getattr(item, "live_broken", None)):
        return None
    if not LM.guard_owed(item):
        return None
    return ("its live promise holds again after an outage reopened it, and it owes a guard (%s); no other route "
            "starts it" % LM.guard_why(item))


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


def intake_text(iid="<ID>"):
    """The first steps of a Workshop work run, before it fixes a ticket."""
    with open(BRIEF, encoding="utf-8") as f:
        return f.read().split("<!-- BRIEF -->", 1)[1].strip().replace("{item}", iid)


def game_pause():
    """-> the game work pause setting (list_dispatch._game_pause_setting) of RM_LIST_DISPATCH_CFG, else of the shipped
    list_dispatch.json. Raises when it cannot be read."""
    import list_dispatch as LD
    return LD._game_pause_setting(os.environ.get("RM_LIST_DISPATCH_CFG") or None)


def home_first(iid, home, pause=game_pause, unit=None):
    """-> None when a split of `iid` may be written now, else the refusal with its repair. In a helper run (`unit`, its
    RM_ROLE_UNIT) while the game work pause is on, an item with no home is refused: the home decides whether the pause
    holds the work, so it is written before the split (event 2026-11-29: a Shape run built game work on a homeless
    ticket during the pause). A pause that cannot be read refuses: could not look is never "off". A hand passes."""
    if not unit or str(home or "").strip():
        return None
    line = ('python3 src/RimMandrake/rimflow/cli.py home %s --home <mod:<folder>|pipeline:<part>|game:<need>|'
            'machine:<name>> --group <slug> --flag "LOOKS CURRENT" --seat BENCH --why "its home" --publish' % iid)
    try:
        s = pause()
    except Exception as e:  # noqa: BLE001
        return ("could not look whether game work is paused (%s: %s), and %s has no home. Repair: give it its home "
                "first, then write the split again: %s" % (type(e).__name__, e, iid, line))
    if not s or not s.get("on"):
        return None
    return ("game work is paused (%s) and %s has no home, so the pause cannot tell whether its work is game work. "
            "Repair: give it its home first, then write the split again: %s" % (s.get("reason") or "no reason written",
                                                                           iid, line))


# ---- status ---------------------------------------------------------------------------------------------------------

def status_main(ids):
    import list_effect as LE
    try:
        import list_dispatch as LD
        cfg = LD.load_cfg()
    except Exception:  # noqa: BLE001 - no cfg: due() reads "no shape_from"
        cfg = {}
    w = LE._world()
    now = time.time()
    picked = ids or [i for i, x in w.items.items() if x.state not in CLOSED and (
        x.shape or x.shape_named or due(facts(x), cfg, now)[0])]
    counts = {}
    for iid in picked:
        x = w.items.get(iid)
        if x is None:
            print("%-64s never filed" % iid)
            continue
        f = facts(x)
        d, why = due(f, cfg, now)
        s = shaped(f["parts"]) if f["parts"] else None
        kind = ("closed" if x.state in CLOSED else "due" if d else "routed" if f["route"] and not f["effect"]
                else "shaped" if s and s["shaped"] else "checked" if f["effect"] else "not due")
        counts[kind] = counts.get(kind, 0) + 1
        print("%-64s %-8s %s" % (iid, kind, why))
        for p in f["parts"] or []:
            tag = "check" if p.get("effect") else "route"
            print("    %-24s %s %s%s" % (p["name"], tag, p.get("effect") or json.dumps(p.get("route")),
                                         "" if not p.get("effect") or p.get("fooled_by") else "   [weak]"))
            if p.get("fooled_by"):
                print("    %-24s fooled by: %s" % ("", p["fooled_by"]))
        if f["effect"]:
            print("    item check: %s  (size %s)" % (f["effect"], f["size"] or "-"))
    print("list_shape status: %d item(s); %s" % (len(picked), ", ".join("%s %d" % kv for kv in sorted(counts.items()))))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    h = sub.add_parser("holds")
    h.add_argument("id")
    s = sub.add_parser("status")
    s.add_argument("ids", nargs="*")
    o = ap.parse_args(argv)
    if o.cmd == "holds":
        return holds_main(o.id)
    return status_main(o.ids)


if __name__ == "__main__":
    sys.exit(main())
