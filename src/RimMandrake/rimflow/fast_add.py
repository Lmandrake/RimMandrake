#!/usr/bin/env python3
"""fast_add.py - the fast add lane: one small idea of the owner for a mod in the Maturation Pipeline goes from his words
to a tested change in the mod and one station on his walk, without a pass through every stage.

The owner, 9:05 AM PST 2026-11-28: "Fast add mode. Let's develop this capability for simple tickets like this to not clog
the whole pipeline up for a single idea." Item RIMMANDRAKE_BUILD_FAST_ADD_LANE_ONE_IDEA_NOT_WHOLE_PIPELINE; pilot
RIMMANDRAKE_BREAK_LADDER_UNDER_HEAVY_CLIMBER_LETTER_AND_CRUNCH. Page design/specs/2026-11-28-fast-add-lane/boundary.md;
selftest selftest_fast_add.py; rule design/RimMandrake/standing_rulings.md §A fast add takes one small idea of his to the
game.

    fast_add.py open <Mod> --owner-said "<his words>" --design-file <F> [--id NAME] [--dry-run]
    fast_add.py open <Mod> --why "<the Conductor's reason>" --design-file <F>      the Conductor's own act
    fast_add.py status <ID> [--run]          exit 0 done, 1 not done, 2 could not look
    fast_add.py record <ID> [--bar-id B] [--offline-row T]... [--live-row T]... [--station N --station-file P]
                            [--station-mark TEXT] [--fix-sha SHA] [--publish]
    fast_add.py adopt <ID> <Mod> --idea "..." --bar "..." [--owner-said "..."] [the record flags] [--publish]
    fast_add.py stop <ID> --why "<why the idea is not small>" [--publish]
    fast_add.py list [<Mod>]

Exit codes: `status` 0 done, 1 not done, 2 could not look (the ticket's outcome check). `open`, `record`, `adopt`, `stop`:
0 done, 2 refused (the refusal and its path to pass are printed), 3 could not look (the cause is printed).

The design file: header lines `Name:`, `Idea:`, `Bar:`, `Test:` and an optional `Said-at:`, a blank line, then the
Conductor's design paragraph (`FORM` below). `open` refuses a mod that is not in the pipeline or not locked, a held mod,
a passed version (it writes the idea on the mod's next-version list) and a bar with a number; each refusal names its
path to pass. Then it writes the lane's record infrastructure/state/fast_adds/<ID>.json and lands it, files the ticket
with his words and the outcome check `fast_add.py status <ID>`, writes the worker's brief from roles/fast_add.md and
launches one detached worker. `status` reads five parts from the mod's own records, never from a note.
"""
import argparse
import datetime as DT
import glob
import json
import os
import re
import subprocess
import sys
if __package__:
    from .settings_source import settings_path
else:
    from settings_source import settings_path

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import time_budget  # noqa: E402

SEAT = "BENCH"
CONDUCTOR_ACT = "RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS"
TEMPLATE = os.path.join(HERE, "roles", "fast_add.md")
REC_DIR = os.path.join("infrastructure", "state", "fast_adds")
LAUNCH_TIMEOUT_S = time_budget.LAUNCH_S     # hang guard on one `cli.py file`, `./publish` or launch (class launch)
PUBLISH_TIMEOUT_S = time_budget.PUBLISH_S   # hang guard on one `./publish` (class publish)
SLOT_RX = re.compile(r"\{[A-Z_]+\}")
FORM = ("Name: RIMMANDRAKE_<VERB>_<INTENTION>_<TWIST>\n"
        "Idea: <the idea in plain words, one line; the Maturation page shows it>\n"
        "Bar: <one sentence: what the player sees or can do; no number>\n"
        "Test: <the pass or fail test: offline cases red on the present code; one live scene PASS on the build and FAIL "
        "on a planted fault>\n"
        "Said-at: <when he said it, e.g. 9:05 AM PST 2026-11-28 (optional; default now)>\n"
        "\n"
        "<the Conductor's design paragraph: what the player sees, the one parameter and its default, what must pass "
        "and what must fail>")
LOCKED_STAGES = ("preflight", "offline_build", "blind_challenge", "in_game", "pre_human", "his_walk")


class Refused(Exception):
    """A refusal of the lane; its text names the path to pass."""


class CouldNotLook(Exception):
    """A record the lane needs cannot be read; the cause is named."""


# ---- small readers -------------------------------------------------------------------------------------------------

def pac(now=None):
    """-> "9:05 AM PST 2026-11-28" for `now` (a datetime, default the clock)."""
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("America/Los_Angeles")
    except Exception:       # noqa: BLE001  no tz database: UTC, named
        tz = DT.timezone.utc
    t = (now or DT.datetime.now(DT.timezone.utc)).astimezone(tz)
    return "%s %s %s" % (t.strftime("%I:%M %p").lstrip("0"), t.strftime("%Z"), t.strftime("%Y-%m-%d"))


def _json(path):
    """-> the parsed file; raises CouldNotLook naming the cause."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise CouldNotLook("%s: %s" % (path, e))


def _jsonl(path):
    """-> the parsed lines of `path` ([] when the file is absent); a line that does not parse is skipped."""
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError as e:
        raise CouldNotLook("%s: %s" % (path, e))
    out = []
    for ln in lines:
        try:
            v = json.loads(ln)
        except ValueError:
            continue
        if isinstance(v, dict):
            out.append(v)
    return out


def vdir(root, mod):
    return os.path.join(root, "design", "concepts", mod, "version")


def rec_path(root, iid):
    return os.path.join(root, REC_DIR, iid + ".json")


def rec_rel(iid):
    return "%s/%s.json" % (REC_DIR.replace(os.sep, "/"), iid)


def read_record(root, iid):
    """-> the lane's record of `iid`, or None when there is none. Raises CouldNotLook on a record that does not parse."""
    p = rec_path(root, iid)
    if not os.path.exists(p):
        return None
    rec = _json(p)
    if not isinstance(rec, dict):
        raise CouldNotLook("%s: not a JSON object" % p)
    return rec


def write_record(root, rec):
    p = rec_path(root, rec["id"])
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=1, ensure_ascii=False, sort_keys=True)
        f.write("\n")
    os.replace(tmp, p)


def records(root, mod=None):
    out = []
    for p in sorted(glob.glob(os.path.join(root, REC_DIR, "*.json"))):
        try:
            rec = _json(p)
        except CouldNotLook:
            continue
        if isinstance(rec, dict) and (mod is None or rec.get("mod") == mod):
            out.append(rec)
    return out


def default_runner(argv, cwd=None):
    """-> (rc, output) of one outside call (the ledger, ./publish, the launcher). A hang guard, never a speed bar."""
    limit = PUBLISH_TIMEOUT_S if os.path.basename(str(argv[0])) == "publish" else LAUNCH_TIMEOUT_S
    try:
        r = subprocess.run(argv, cwd=cwd or REPO, capture_output=True, text=True, timeout=limit,
                           stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return -1, "ran past its %d s hang guard: %s" % (limit, " ".join(argv[:4]))
    except OSError as e:
        return -1, "could not start: %s" % e
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()


# ---- the design file -----------------------------------------------------------------------------------------------

def parse_design(text, iid=None, now=None):
    """-> (fields, notes). fields: id, idea, bar, test, said_at, design. A missing Idea: is repaired from the bar and a
    missing Said-at: from the clock (each a note). A missing name, bar, test or design paragraph raises Refused with the
    form that passes (a fault of form handed back in the same call)."""
    head, body, in_head = {}, [], True
    for ln in (text or "").splitlines():
        if in_head:
            m = re.match(r"^\s*(Name|Idea|Bar|Test|Said-at)\s*:\s*(.*)$", ln, re.I)
            if m:
                head[m.group(1).lower()] = m.group(2).strip()
                continue
            if not ln.strip():
                if head:
                    in_head = False
                continue
            in_head = False
        body.append(ln)
    f = {"id": (iid or head.get("name") or "").strip(), "bar": head.get("bar", ""), "test": head.get("test", ""),
         "idea": head.get("idea", ""), "said_at": head.get("said-at", ""), "design": "\n".join(body).strip()}
    missing = [k for k, name in (("id", "Name:"), ("bar", "Bar:"), ("test", "Test:"), ("design", "the design paragraph"))
               if not f[k]]
    if missing:
        names = {"id": "Name: (or --id)", "bar": "Bar:", "test": "Test:", "design": "the design paragraph"}
        raise Refused("the design file lacks %s. Repair it to this form and run the same open again:\n%s"
                      % (", ".join(names[k] for k in missing), FORM))
    if not re.match(r"^[A-Z][A-Z0-9]*(_[A-Z0-9]+)+$", f["id"]):
        raise Refused("the name %r is not a ticket name (PROJECT_VERB_INTENTION_TWIST in capitals; `rimflow namecheck "
                      "<NAME>` shows how a name parses). Repair the Name: line and run the same open again." % f["id"])
    notes = []
    if not f["idea"]:
        f["idea"] = f["bar"].rstrip(". ")
        f["idea"] = f["idea"][:1].lower() + f["idea"][1:]
        notes.append("repaired: the design file has no Idea: line; the idea on the page is the bar sentence")
    if not f["said_at"]:
        f["said_at"] = pac(now)
        notes.append("repaired: the design file has no Said-at: line; it reads %s, the time of this open" % f["said_at"])
    return f, notes


def bar_refusal(bar):
    """-> None for a bar that is an experience, else the refusal with its path to pass."""
    import bar_rule as BR
    if re.search(r"\d", bar):
        return ("the bar %r holds a number. A bar is what the player sees, never a tuning number (CLAUDE.md §A passing bar "
                "is an experience). Path to pass: write what the player sees with no number, and put the number in the "
                "design as the Mod Setting's default." % bar)
    kind, words = BR.detect({"what": bar})
    if kind:
        return ("the bar %r pins %s (%r; bar_rule.py). Path to pass: write what the player sees or can do, and put the "
                "number or the count in the design as the Mod Setting's default." % (bar, kind, words))
    return None


# ---- the gate ------------------------------------------------------------------------------------------------------

def mod_place(root, mod):
    """-> {"version", "stage", "state"} of a mod in the pipeline; raises Refused for a mod that is not in it or whose
    version is not locked, and CouldNotLook for a record that does not parse."""
    v = vdir(root, mod)
    if not os.path.exists(os.path.join(v, "stage_record.json")):
        raise Refused("%s is not in the Maturation Pipeline: there is no design/concepts/%s/version/stage_record.json. "
                      "Path to pass: a new mod enters at Intake (src/RimMandrake/rimflow/roles/designer.md); the idea "
                      "goes into its design there." % (mod, mod))
    sr = _json(os.path.join(v, "stage_record.json"))
    ver = _json(os.path.join(v, "VERSION.json")) if os.path.exists(os.path.join(v, "VERSION.json")) else {}
    stage, state = str(sr.get("stage") or ""), str(ver.get("state") or "")
    place = {"version": str(ver.get("version") or sr.get("version") or "UNMEASURED"), "stage": stage, "state": state}
    if stage == "passed" or state.startswith("passed"):
        place["passed"] = True
        return place
    if stage not in LOCKED_STAGES or not state.startswith("locked"):
        raise Refused("%s %s is at %s and its version is %r, not locked: there is no locked bar list to add a bar to. "
                      "Path to pass: the Designer is writing %s's bars now; give the idea to the Designer by the "
                      "ordinary route (src/RimMandrake/rimflow/roles/designer.md), with his words."
                      % (mod, place["version"], stage or "no stage", state.split(":")[0] or "unset", mod))
    return place


def hold_refusal(mod, holds=None):
    """-> None when no hold or `pipe off` row holds the mod, else the refusal (it quotes the hold and its way back)."""
    import mod_owner_hold as H
    try:
        h = H.held(mod, holds)
    except H.Unreadable as e:
        raise CouldNotLook("the hold list: %s (nothing opens on a mod that the lane cannot prove unheld)" % e)
    if not h:
        return None
    return "%s is held: %s. Nothing is filed, written or launched until it is lifted." % (mod, H.status(h))


def advancing_refusal(mod, advancing=None):
    """-> None when `mod` is on the advancing list (control.advancing_mods), else the refusal with its path to pass
    (design/specs/2026-12-02-noon-holds-off/boundary.md)."""
    import control as C
    if advancing is None:
        try:
            listed = C.advancing_mods()
        except Exception as e:  # noqa: BLE001 - could not look is never "mod is advancing"
            raise CouldNotLook("the advancing list: %s (nothing opens on a mod that the lane cannot prove advancing)" % e)
    else:
        listed = list(advancing)
    if C.key(mod) in {C.key(m) for m in listed}:
        return None
    return ("%s is not on the advancing list (mod_pipeline.advancing: %s). Nothing is filed, written or launched "
            "until it is added. Path to pass: ./pipe set mod_pipeline.advancing '[...]' --why \"...\" (the owner "
            "or the Conductor)." % (mod, ", ".join(listed) or "none"))


def next_version_line(root, mod, place, f, said, why, now=None):
    """Append the idea, with his words, as one section of the mod's version/next_version/README.md. -> its repo path."""
    rel = "design/concepts/%s/version/next_version/README.md" % mod
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    head = "" if os.path.exists(p) else "# %s: next version (after %s)\n" % (mod, place.get("version"))
    words = ('*"%s"*' % said) if said else "none: the Conductor's act"
    block = ("\n## %s (%s next version, from the fast add lane %s)\n"
             "- **Why here:** %s\n"
             "- **His words** (%s): %s\n"
             "- **Idea:** %s\n"
             "- **Bar he would see:** %s\n"
             "- **Acceptance test:** %s\n"
             "- **Design:** %s\n") % (f["id"], mod, pac(now).split(" ")[-1], why, f.get("said_at") or "time unknown",
                                       words, f["idea"], f["bar"], f["test"], " ".join(f["design"].split()))
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(head + block)
    return rel


# ---- the brief -----------------------------------------------------------------------------------------------------

def running_runs():
    """-> [(unit, item)] of the detached runs that are running now. Raises CouldNotLook when the records cannot be read."""
    try:
        import detached_helper as D
        out = []
        for r in D.all_records():
            if r.get("status") == "running" and D.live_status(r) == "running":
                out.append((str(r.get("unit")), str(r.get("item"))))
        return out
    except Exception as e:      # noqa: BLE001  the brief says it could not look
        raise CouldNotLook("the detached run records: %s" % e)


def titles(root, items):
    """-> {item: title} from the ledger for the named items. Raises CouldNotLook when the ledger cannot be read."""
    try:
        import model
        w = model.replay(model.read())
    except Exception as e:      # noqa: BLE001  named: the caller says which runs it could not place
        raise CouldNotLook("the ledger titles: %s" % e)
    return {i: getattr(w.items.get(i), "title", None) for i in items if w.items.get(i) is not None}


def others_on(root, mod, iid, runs=None):
    """-> the lines of the brief's section on the other runs on the mod: the other open fast adds of the mod, the
    detached runs whose item names the mod, and the newest work bundle state file of the mod."""
    lines = []
    for r in records(root, mod):
        if r.get("id") != iid and not r.get("stopped"):
            lines.append("- Fast add `%s` on %s (%s): its worker may be live. Stay out of the files that its item names."
                         % (r["id"], mod, r.get("idea")))
    try:
        rs = running_runs() if runs is None else runs
        names = {}
        if rs:
            try:
                names = titles(root, [i for _, i in rs])
            except CouldNotLook as e:
                lines.append("- Could not read %s: a run whose id does not name %s is not listed here; read "
                             "`./pipe show %s`." % (e, mod, mod))
        from item_identity import item_mod     # the one rule for the mod an item names
        for unit, item in rs:
            if item != iid and item_mod(item, [mod], names.get(item)) == mod:
                lines.append("- The detached run `%s` works `%s`." % (unit, item))
    except CouldNotLook as e:
        lines.append("- Could not read the live runs (%s): read `./pipe show %s`." % (e, mod))
    wb = sorted(glob.glob(os.path.join(root, "infrastructure", "bundles", "WB-mod-%s-*.md" % mod)))
    if wb:
        lines.append("- The newest work bundle state file of %s is `%s`; when its holder is live, stay out of the files "
                     "that it names." % (mod, os.path.relpath(wb[-1], root).replace(os.sep, "/")))
    if not lines:
        lines.append("- At this open no other run on %s was seen. Read `./pipe show %s` before your last build." % (mod, mod))
    return "\n".join(lines)


def render(ctx):
    """-> the brief text from roles/fast_add.md; raises Refused when a slot stays unfilled (a template defect)."""
    try:
        with open(TEMPLATE, encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        raise CouldNotLook("the worker template %s: %s" % (TEMPLATE, e))
    for k, v in ctx.items():
        text = text.replace("{%s}" % k, str(v))
    left = sorted(set(SLOT_RX.findall(text)))
    if left:
        raise CouldNotLook("the worker template has slots that open does not fill: %s" % ", ".join(left))
    return text


def brief_ctx(root, mod, place, f, said, why, others):
    if said:
        block = '"%s"' % said
        source = "OWNER:<the tsn of his words on this ticket's file event; `cli.py show %s` names it>" % f["id"]
        prov = ("This is a change of a locked version by his words; the ticket's file event carries them "
                "(`--owner-said`).")
    else:
        block = "None: this fast add is the Conductor's own act. The Conductor's reason: %s" % why
        source = "the Conductor's act (%s)" % CONDUCTOR_ACT
        prov = ("This is a change of a locked version by the Conductor's act; log it with `--per-ruling %s --why "
                "\"fast add %s\"`." % (CONDUCTOR_ACT, f["id"]))
    return {"ID": f["id"], "MOD": mod, "VERSION": place["version"], "STAGE": place["stage"], "IDEA": f["idea"],
            "SAID_AT": f["said_at"], "SAID_BLOCK": block, "DESIGN": f["design"], "BAR": f["bar"], "TEST": f["test"],
            "OTHERS": others, "SMALL_LIST": "design/concepts/%s/version/small_list.json" % mod, "SOURCE": source,
            "PROVENANCE_LINE": prov, "FRESH_JUDGE": fresh_judge()}


def fresh_judge():
    """-> the fresh-judge block of roles/builder.md, through its one reader (maturation.read_fresh_judge)."""
    import maturation as M
    return M.FRESH_JUDGE


# ---- open ----------------------------------------------------------------------------------------------------------

def opus_cap():
    import control_settings as S
    return S.setting("ticket_lane.opus_cap_usd")     # the one runaway-spend cap of an opus helper; its danger is doc'd there


def status_check(iid):
    return "cmd:python3 src/RimMandrake/rimflow/fast_add.py status %s" % iid


def file_argv(f, mod, place, said, why, per_ruling=CONDUCTOR_ACT):
    title = ("%s %s, fast add by his word: %s. Bar: %s Acceptance test: %s"
             % (mod, place["version"], f["idea"], f["bar"], f["test"]))
    argv = [sys.executable, os.path.join(HERE, "cli.py"), "file", f["id"], "--for", SEAT, "--title", title,
            "--effect", status_check(f["id"]), "--seat", SEAT]
    if said:
        argv += ["--owner-said", said, "--why", why or "fast_add.py open: a fast add on %s by his words" % mod]
    else:
        argv += ["--per-ruling", per_ruling or CONDUCTOR_ACT, "--why", why]
    return argv + ["--publish"]


def route_fast_add(iid, mod, *, model=None, effort=None, game=None, machine=None, holds=None, stops=None,
                   router_fx=None):
    """Ask the work router for a fast-add worker route when `router.binds` is on (Step 3).

    With `router.binds` off, returns the unbound default (`model`, else the role builder of the control store, with its
    effort) without calling the router.
    With `router.binds` on, enforces holds, stops, game/machine pins and account lines, raising Refused on a wait.
    """
    import role_models as RM
    model = model or RM.model("builder")     # the role's model, read from the store at launch
    effort = effort or RM.effort_for("builder", model)
    import work_router as WR

    rfx = dict(router_fx or {})
    if "router_binds" in rfx:
        on = bool(rfx["router_binds"]() if callable(rfx["router_binds"]) else rfx["router_binds"])
        why = "on" if on else "router.binds is off"
    else:
        on, why = WR.router_binds_on()
    if not on:
        return {
            "bound": False, "provider": "Claude", "model": model,
            "effort": effort, "machine": machine, "account": None,
            "game": WR.canonical_game(game) if game else None, "why": why,
        }
    pins = {}
    if game:
        pins["game"] = game
    if machine:
        pins["machine"] = machine
    req = {
        "item": iid,
        "kind": "fast_add",
        "mod": mod,
        "needs": "bridge" if game else "offline",
        "pins": pins,
    }
    if model:
        req["model"] = model
    if effort:
        req["effort"] = effort
    if "router_route" in rfx:
        route = rfx["router_route"](req)
    else:
        route = WR.route_start(
            req, snapshot=rfx.get("router_snapshot"), binds=True,
            holds=rfx.get("holds", holds), stops=rfx.get("stops", stops),
            game_lock=rfx.get("game_lock"),
        )
    if not isinstance(route, dict) or not route.get("provider"):
        reason = (route or {}).get("why") if isinstance(route, dict) else "router returned no fast-add route"
        raise Refused(str(reason or "no open route for fast add"))
    return route


def launch_argv(iid, brief, model, *, effort=None, host=None, account=None, game=None, router_decided=False):
    argv = [sys.executable, os.path.join(HERE, "detached_helper.py"), "launch", "--by-program", "fast_add",
            "--seat", SEAT, "--item", iid, "--brief-file", brief, "--model", model, "--budget-usd", "%g" % opus_cap()]
    if effort:
        argv += ["--effort", str(effort)]
    if host and str(host).strip().lower() not in ("archmagi", "local"):
        argv += ["--host", str(host)]
    if account:
        argv += ["--env", "RM_PICKED_ACCOUNT=%s" % account]
    if game:
        argv += ["--env", "RM_GAME_INSTANCE=%s" % game]
    if router_decided:
        argv += ["--env", "RM_ROUTER_DECIDED=1"]
    return argv


def publish_argv(root, msg, rels):
    return [os.path.join(root, "publish"), "-m", msg] + list(rels)


def briefs_root():
    env = os.environ.get("RM_FAST_ADD_BRIEFS")
    if env:
        return env
    helper = os.path.expanduser("~/dev/Lodestar/bin/lib/agent_storage.py")
    r = subprocess.run([sys.executable, helper, "rimmandrake"], capture_output=True, text=True,
                       timeout=time_budget.CALL_S)      # hang guard (class call)
    base = (r.stdout or "").strip()
    if r.returncode or not base:
        raise CouldNotLook("agent_storage.py rimmandrake gave no folder (rc %s): %s" % (r.returncode, r.stderr.strip()))
    return os.path.join(base, "conductor", "briefs")


def open_fast_add(root, mod, said=None, design_path=None, iid=None, dry=False, why=None, runner=None, now=None,
                  holds=None, briefs_dir=None, runs=None, model=None, per_ruling=CONDUCTOR_ACT, advancing=None,
                  game=None, machine=None, router_fx=None):
    """Open one fast add. -> {"id", "brief", "unit", "lines"}. Raises Refused (with its path to pass) or CouldNotLook."""
    runner = runner or default_runner
    said = said.strip() if isinstance(said, str) and said.strip() else None
    if not said and not (isinstance(why, str) and why.strip()):
        raise Refused("a fast add records his words (--owner-said \"<his words>\") or the Conductor's reason (--why "
                      "\"...\"). Add one and run the same open again.")
    try:
        with open(design_path, encoding="utf-8") as fh:
            text = fh.read()
    except (OSError, TypeError) as e:
        raise Refused("the design file %r cannot be read (%s). Write it in this form and run the same open again:\n%s"
                      % (design_path, e, FORM))
    f, notes = parse_design(text, iid, now)
    place = mod_place(root, mod)
    hr = hold_refusal(mod, holds)
    if hr:
        raise Refused(hr)
    ar = advancing_refusal(mod, advancing)
    if ar:
        raise Refused(ar)
    if place.get("passed"):
        why_here = "%s %s is passed: an idea for a passed version goes on its next version" % (mod, place["version"])
        if dry:
            raise Refused("%s. A run without --dry-run writes the idea with his words on design/concepts/%s/version/"
                          "next_version/README.md." % (why_here, mod))
        rel = next_version_line(root, mod, place, f, said, why_here, now)
        rc, out = runner(publish_argv(root, "%s: fast add refused, %s is passed; the idea is on its next version"
                                      % (f["id"], mod), [rel]), cwd=root)
        raise Refused("%s. The idea is written with his words on %s (%s). Nothing is filed or launched." % (
            why_here, rel, "landed" if rc == 0 else "NOT landed, rc %s: %s" % (rc, out)))
    br = bar_refusal(f["bar"])
    if br:
        raise Refused(br)
    route = route_fast_add(f["id"], mod, model=model, game=game, machine=machine, holds=holds, router_fx=router_fx)
    model = model or route["model"]     # the builder role's model from the store when no --model was given
    stamp = (now or DT.datetime.now(DT.timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    bdir = briefs_dir or briefs_root()
    brief = os.path.join(bdir, "fast_add_%s_%s.md" % (f["id"], stamp))
    text = render(brief_ctx(root, mod, place, f, said, why, others_on(root, mod, f["id"], runs)))
    rec = {"id": f["id"], "mod": mod, "version": place["version"], "idea": f["idea"], "bar": f["bar"],
           "test": f["test"], "design": f["design"], "said": said, "said_at": f["said_at"], "why": why,
           "opened_at": stamp, "brief": brief, "adopted": False, "parts": {}, "notes": notes}
    fa = file_argv(f, mod, place, said, why, per_ruling)
    if route.get("bound"):
        la = launch_argv(f["id"], brief, route.get("model") or model, effort=route.get("effort"),
                         host=route.get("machine"), account=route.get("account"), game=route.get("game"),
                         router_decided=True)
    else:
        la = launch_argv(f["id"], brief, model, effort=route.get("effort"))
    pa = publish_argv(root, "%s: fast add opened on %s %s" % (f["id"], mod, place["version"]), [rec_rel(f["id"])])
    lines = list(notes)
    if dry:
        lines += ["DRY RUN: nothing filed, written, landed or launched.", "RECORD %s" % rec_rel(f["id"]),
                  "FILE " + " ".join(_q(x) for x in fa), "PUBLISH " + " ".join(_q(x) for x in pa),
                  "LAUNCH " + " ".join(_q(x) for x in la), "BRIEF (would be %s):" % brief, text]
        print("\n".join(lines))
        return {"id": f["id"], "brief": None, "unit": None, "lines": lines, "route": route}
    os.makedirs(bdir, exist_ok=True)
    with open(brief, "w", encoding="utf-8") as fh:
        fh.write(text)
    write_record(root, rec)
    rc, out = runner(pa, cwd=root)
    if rc != 0:
        raise Refused("the record %s is written but did not land (rc %s): %s. Land it with `%s`, then file and launch "
                      "with the same open." % (rec_rel(f["id"]), rc, out, " ".join(_q(x) for x in pa)))
    rc, out = runner(fa, cwd=root)
    if rc != 0:
        raise Refused("the ticket was not filed (rc %s): %s. The record and the brief stand; file it with `%s`, then "
                      "launch with `%s`." % (rc, out, " ".join(_q(x) for x in fa), " ".join(_q(x) for x in la)))
    if route.get("bound") and route.get("provider") in ("Gemini", "Codex"):
        rfx = dict(router_fx or {})
        if "whole_send" in rfx:
            do_send = rfx["whole_send"]
        else:
            import whole_jobs as WJ
            do_send = WJ.send
        res = do_send(f["id"], route["provider"].lower(), text, route.get("machine"), None, route.get("model"),
                      effort=route.get("effort"))
        if not isinstance(res, dict) or res.get("decision") not in ("queued", "codex_sent", "gemini_sent", "admissible"):
            raise Refused("the ticket %s is filed, the routed %s worker did not start: %s"
                          % (f["id"], route["provider"], (res or {}).get("why") or res))
        unit = res.get("unit")
    else:
        rc, out = runner(la, cwd=root)
        m = re.search(r"^DETACHED (\S+)", out or "", re.M)
        unit = m.group(1) if m else None
        if rc != 0:
            raise Refused("the ticket %s is filed, the worker did not launch (rc %s): %s. Launch it with `%s`."
                          % (f["id"], rc, out, " ".join(_q(x) for x in la)))
    lines += ["TICKET %s (filed with his words; outcome check `%s`)" % (f["id"], status_check(f["id"])[4:]),
              "BRIEF %s" % brief, "RUN %s" % (unit or "launched; the launcher printed no unit")]
    print("\n".join(lines))
    return {"id": f["id"], "brief": brief, "unit": unit, "lines": lines, "route": route}


def _q(x):
    s = str(x)
    return s if re.match(r"^[\w@%+=:,./-]+$", s) else "'%s'" % s.replace("'", "'\\''")


# ---- the five parts ------------------------------------------------------------------------------------------------

def _green(root, t):
    """-> True when the row's runs_today stamp is green on its present build and non-empty command (judge_certificate's rule)."""
    import judge_certificate as JC
    cmd = str(t.get("command") or "").strip()
    r = t.get("runs_today") if isinstance(t.get("runs_today"), dict) else {}
    return bool(cmd and r.get("ran") and r.get("rc") == 0 and r.get("result", "PASS") == "PASS"
                and r.get("build") == JC.test_build(root, t) and r.get("command") == t.get("command"))


def _live_row_passed(r):
    """-> True iff an early_rows.jsonl record is an actual passing live reading."""
    if not isinstance(r, dict) or r.get("forbidden"):
        return False
    if str(r.get("verdict") or "").strip().upper() != "PASS":
        return False
    return str(r.get("outcome") or "SUCCESS").strip().upper() == "SUCCESS"


def _live_row_failed(r):
    """-> True iff an early_rows.jsonl record is a decisive failure of the mod/check (not an environmental/no-look non-run)."""
    if not isinstance(r, dict):
        return False
    import failure_class as FC
    if FC.of_row(r).counts or r.get("forbidden"):
        return True
    return str(r.get("verdict") or "").strip().upper() == "FAIL" and str(r.get("outcome") or "").strip().upper() not in (
        "COULD NOT LOOK", "ENVIRONMENT FAULT", "APPARATUS FAULT", "RANDOM MISS"
    )


def _ran_green(root, k, t):
    """-> True when the row's command exits 0 now. Raises CouldNotLook when it cannot start or passes its hang guard:
    a run that gave no verdict is never a red row."""
    import judge_certificate as JC
    try:
        r = subprocess.run(t["command"], shell=True, cwd=root, capture_output=True, text=True,
                           timeout=JC.RUN_TIMEOUT_S, stdin=subprocess.DEVNULL)    # the deciding-test hang guard
    except subprocess.TimeoutExpired:
        raise CouldNotLook("the offline row %s ran past its %d s hang guard (judge_certificate.RUN_TIMEOUT_S)"
                           % (k, JC.RUN_TIMEOUT_S))
    except OSError as e:
        raise CouldNotLook("the offline row %s could not start: %s" % (k, e))
    if r.returncode in (126, 127):
        diagnostic = r.stderr.strip() or "shell exit %s" % r.returncode
        raise CouldNotLook("the offline row %s could not start: %s" % (k, diagnostic))
    return r.returncode == 0


def parts(root, rec, run=False, tickets=None, look_fn=None):
    """-> (missing, facts). missing: one line per part that does not hold. facts: offline_green, live_pass, station.
    tickets supplies legacy tickets ({id: paths}). Without it, only the other four parts are measured.
    look_fn: optional reader(root, sha, mod) -> sealed completion of the fix.
    Raises CouldNotLook when a record that a part needs cannot be read."""
    iid, mod, p = rec["id"], rec["mod"], rec.get("parts") or {}
    v = vdir(root, mod)
    tt = _json(os.path.join(v, "test_table.json"))
    tests = tt.get("tests") if isinstance(tt, dict) else None
    if not isinstance(tests, dict):
        raise CouldNotLook("%s/test_table.json: no tests object" % v)
    named = set(p.get("offline_rows") or []) | set(p.get("live_rows") or [])
    rows = {k: t for k, t in tests.items() if isinstance(t, dict) and (t.get("fast_add") == iid or k in named)}
    offline = {k: t for k, t in rows.items() if t.get("kind") == "offline"}
    live = {k: t for k, t in rows.items() if str(t.get("kind", "")).startswith("live")}
    missing, facts = [], {"offline_green": False, "live_pass": False, "station": None}
    if not offline:
        missing.append("MISSING offline: no offline row of test_table.json is marked \"fast_add\": \"%s\"" % iid)
    else:
        red = []
        for k, t in sorted(offline.items()):
            cmd = str(t.get("command") or "").strip()
            ok = (_ran_green(root, k, t) if run else _green(root, t)) if cmd else False
            if not ok:
                red.append(k)
        if red:
            missing.append("MISSING offline: %s has no green reading on its present build (run its command, or "
                           "`fast_add.py status %s --run`)" % (", ".join(red), iid))
        else:
            facts["offline_green"] = True
    if not live:
        missing.append("MISSING live: no live row of test_table.json is marked \"fast_add\": \"%s\"" % iid)
    else:
        early = _jsonl(os.path.join(v, "in_game", "early_rows.jsonl"))
        unrun = _jsonl(os.path.join(v, "in_game", "unrun.jsonl"))
        lacking = []
        all_live_pass = True
        for k in sorted(live):
            got = [r for r in early if isinstance(r, dict) and r.get("test") == k]
            passed = bool(got) and _live_row_passed(got[-1])
            if not passed:
                all_live_pass = False
            failed = bool(got) and _live_row_failed(got[-1])
            has_unrun = any(isinstance(r, dict) and r.get("check") == k and str(r.get("command") or "").strip()
                            for r in unrun)
            if failed:
                lacking.append("%s (latest live reading is %s)" % (k, got[-1].get("outcome") or got[-1].get("verdict")))
            elif not passed and not has_unrun:
                lacking.append(k)
        if all_live_pass:
            facts["live_pass"] = True
        if lacking:
            missing.append("MISSING live: %s has no passing live reading (`maturation.py live-row %s`) and is not "
                           "UNRUN with its command (`maturation.py unrun %s`)" % (", ".join(lacking), mod, mod))
    lb = _json(os.path.join(v, "locked_bars.json"))
    ids = lb.get("ids") if isinstance(lb, dict) else None
    if not isinstance(ids, list):
        raise CouldNotLook("%s/locked_bars.json: no ids list" % v)
    if not p.get("bar_id"):
        missing.append("MISSING bar: no bar id is recorded (`fast_add.py record %s --bar-id <id>`)" % iid)
    elif p["bar_id"] not in ids:
        missing.append("MISSING bar: %s is not on the locked version (version/locked_bars.json; `maturation.py "
                       "lock-bars %s --add %s`)" % (p["bar_id"], mod, p["bar_id"]))
    sf, mark = p.get("station_file"), p.get("station_mark") or iid
    if not (p.get("station") and sf):
        missing.append("MISSING station: no walk station is recorded (`fast_add.py record %s --station N "
                       "--station-file <path>`)" % iid)
    else:
        try:
            with open(os.path.join(root, sf), encoding="utf-8", errors="replace") as fh:
                has = mark in fh.read()
        except OSError:
            has = False
        if has:
            facts["station"] = str(p["station"])
        else:
            missing.append("MISSING station: %s does not hold the station's mark %r" % (sf, mark))
    if tickets is not None:
        sha = str(p.get("fix_sha") or "")
        if not sha:
            missing.append("MISSING fresh reader: no fix sha is recorded (`fresh_reader.py read --fix <sha> <path>...`, "
                           "then `fast_add.py record %s --fix-sha <sha>`)" % iid)
        else:
            unread = None
            try:
                sealed = (look_fn or _sealed_look)(root, sha, mod)
            except CouldNotLook as error:
                unread, sealed = error, False
            if not sealed:
                try:
                    have = tickets()
                except Exception as e:      # noqa: BLE001  the ledger could not be read: could not look
                    raise CouldNotLook("the fresh reader tickets: %s" % e)
                base = "RIMMANDRAKE_READ_FIX_%s" % re.sub(r"[^0-9A-Fa-f]", "", sha)[:10].upper()
                if not any(str(i).startswith(base) for i in have or {}):
                    if unread:
                        raise unread
                    missing.append("MISSING fresh reader: no sealed read of the fix %s "
                                   "(`fresh_reader.py read --fix %s <path>...`)" % (sha, sha))
    return missing, facts


def word_of(rec, facts):
    if rec.get("stopped"):
        return "stopped: not small (%s); the idea is on the next version for the Designer" % rec["stopped"].get("why")
    if facts.get("station"):
        return "at your walk as station %s" % facts["station"]
    if facts.get("live_pass"):
        return "tested in game"
    if facts.get("offline_green"):
        return "tested offline"
    return "building"


def _sealed_look(root, sha, mod):
    from pathlib import Path
    import fresh_reader as FR

    try:
        check_root = Path(root)
        full = FR.beside.published_sha(check_root, sha)
        from work_bundle import is_code
        changed = FR.beside.git(check_root, "diff-tree", "--root", "--no-commit-id", "-r", "-z", "--name-only",
                                "--diff-filter=ACMRT", full).split("\0")
        fixed = [path for path in changed if is_code(path)]
        # the reader's own decider: a flagged path is never read again, so it owes no read here either
        return bool(fixed) and not FR.read_owed(check_root, full, fixed)
    except (FR.beside.CouldNotLook, OSError, subprocess.SubprocessError) as error:
        raise CouldNotLook("the sealed fresh read of %s: %s" % (sha, error)) from error


def _reader_tickets():
    import fresh_reader as FR
    return FR.reader_tickets()


def status(root, iid, run=False, tickets=None, look_fn=None):
    """-> (rc, lines, word): rc 0 done, 1 not done, 2 could not look."""
    try:
        rec = read_record(root, iid)
    except CouldNotLook as e:
        return 2, ["COULD NOT LOOK: %s" % e], "UNMEASURED"
    if rec is None:
        return 2, ["COULD NOT LOOK: no record of the fast add %s (%s); open it with `fast_add.py open` or adopt it"
                   % (iid, rec_rel(iid))], "UNMEASURED"
    try:
        missing, facts = parts(root, rec, run=run, tickets=tickets or _reader_tickets, look_fn=look_fn)
    except CouldNotLook as e:
        return 2, ["COULD NOT LOOK: %s" % e], "UNMEASURED"
    word = word_of(rec, facts)
    head = "%s on %s %s: %s; %s" % (iid, rec.get("mod"), rec.get("version"), rec.get("idea"), word)
    if rec.get("stopped"):
        return 1, [head, "STOPPED: %s (no part is owed; drop the ticket with this reason)" % rec["stopped"].get("why")], word
    if missing:
        return 1, [head, "NOT DONE: %d of 5 parts missing" % len(missing)] + missing, word
    return 0, [head, "DONE: the offline rows pass, the live row is recorded or UNRUN with its command, the bar is on the "
                     "version, the station is on the map, the fresh read is recorded"], word


def page_lines(root, mod):
    """-> one line per fast add of the mod's current version: "Fast add: <idea>: <state>". No spend figure."""
    try:
        ver = _json(os.path.join(vdir(root, mod), "VERSION.json")).get("version")
    except (CouldNotLook, AttributeError):
        ver = None
    out = []
    for rec in records(root, mod):
        if ver is not None and rec.get("version") != ver:
            continue
        try:
            _, facts = parts(root, rec)
            word = word_of(rec, facts)
        except CouldNotLook as e:
            word = "UNMEASURED (%s)" % e
        out.append("Fast add: %s: %s" % (rec.get("idea"), word))
    return out


# ---- record, adopt, stop -------------------------------------------------------------------------------------------

def record(root, iid, bar_id=None, offline_rows=(), live_rows=(), station=None, station_file=None, station_mark=None,
           fix_sha=None):
    """Write the worker's parts on the lane's record. -> the record. Raises CouldNotLook when there is no record."""
    rec = read_record(root, iid)
    if rec is None:
        raise CouldNotLook("no record of the fast add %s (%s)" % (iid, rec_rel(iid)))
    p = rec.setdefault("parts", {})
    for k, v in (("bar_id", bar_id), ("station", station), ("station_file", station_file),
                 ("station_mark", station_mark), ("fix_sha", fix_sha)):
        if v:
            p[k] = str(v)
    for k, vs in (("offline_rows", offline_rows), ("live_rows", live_rows)):
        for x in vs or ():
            if x not in p.setdefault(k, []):
                p[k].append(x)
    write_record(root, rec)
    return rec


def adopt(root, iid, mod, idea, bar, said=None, test="", runner=None, now=None, per_ruling=None, **kw):
    """Take a ticket that a hand opened into the lane's record. Files nothing and launches nothing. -> the record."""
    place = mod_place(root, mod)
    rec = read_record(root, iid) or {"id": iid, "parts": {}}
    rec.update({"mod": mod, "version": place["version"], "idea": idea, "bar": bar, "test": test, "said": said,
                "per_ruling": per_ruling,
                "adopted": True, "opened_at": (now or DT.datetime.now(DT.timezone.utc)).strftime("%Y%m%dT%H%M%SZ")})
    rec.setdefault("parts", {})
    write_record(root, rec)
    if any(kw.values()):
        rec = record(root, iid, **kw)
    print("ADOPTED %s on %s %s: %s" % (iid, mod, place["version"], rec_rel(iid)))
    return rec


def stop(root, iid, why, runner=None, now=None):
    """The worker found that the idea is not small: mark it stopped, write the reason on the ticket, and put the idea on
    the mod's next-version list for the Designer. -> the repo paths that it wrote."""
    runner = runner or default_runner
    rec = read_record(root, iid)
    if rec is None:
        raise CouldNotLook("no record of the fast add %s (%s)" % (iid, rec_rel(iid)))
    rec["stopped"] = {"why": why, "at": (now or DT.datetime.now(DT.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")}
    write_record(root, rec)
    f = {"id": iid, "idea": rec.get("idea") or "", "bar": rec.get("bar") or "", "test": rec.get("test") or "",
         "design": rec.get("design") or "", "said_at": rec.get("said_at") or ""}
    rel = next_version_line(root, rec["mod"], {"version": rec.get("version")}, f, rec.get("said"),
                            "the fast add stopped, not small: %s" % why, now)
    rc, out = runner([sys.executable, os.path.join(HERE, "cli.py"), "note", iid, "--text",
                      "FAST ADD STOPPED, NOT SMALL: %s. The idea, with his words, is on %s for the Designer." % (why, rel),
                      "--seat", SEAT, "--why", "fast_add.py stop", "--publish"], cwd=root)
    print("STOPPED %s: %s; the idea is on %s; the note %s" % (iid, why, rel, "landed" if rc == 0 else
                                                               "did NOT land (rc %s): %s" % (rc, out)))
    return [rec_rel(iid), rel]


def _publish(root, msg, rels, runner=None):
    rc, out = (runner or default_runner)(publish_argv(root, msg, rels), cwd=root)
    print(out.splitlines()[-1] if out else "publish rc %s" % rc)
    return rc


# ---- the command line ----------------------------------------------------------------------------------------------

def _record_flags(p):
    p.add_argument("--bar-id")
    p.add_argument("--offline-row", action="append", default=[])
    p.add_argument("--live-row", action="append", default=[])
    p.add_argument("--station", help="the station's number on the mod's walk map")
    p.add_argument("--station-file", help="the repo path of the walk map source that holds the station")
    p.add_argument("--station-mark", help="the text in that file that marks the station (default: the ticket's id)")
    p.add_argument("--fix-sha", help="the published commit covered by its fresh read")
    p.add_argument("--publish", action="store_true", help="land the lane's record (./publish, its path only)")


def _record_kw(a):
    return {"bar_id": a.bar_id, "offline_rows": a.offline_row, "live_rows": a.live_row, "station": a.station,
            "station_file": a.station_file, "station_mark": a.station_mark, "fix_sha": a.fix_sha}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("open", help="open one fast add: file, brief and launch")
    o.add_argument("mod")
    o.add_argument("--owner-said", help="his words, as he typed them")
    o.add_argument("--why", help="the Conductor's reason (alone: the Conductor's own act)")
    o.add_argument("--per-ruling", default=CONDUCTOR_ACT,
                   help="the ruling that the Conductor's own act cites, with --why and no --owner-said (default %s)"
                        % CONDUCTOR_ACT)
    o.add_argument("--design-file", required=True)
    o.add_argument("--id", help="the ticket name, when the design file has no Name: line")
    o.add_argument("--model", default=None, help="default: the role builder of the control store (./pipe model builder)")
    o.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("status", help="the five parts: exit 0 done, 1 not done, 2 could not look")
    s.add_argument("id")
    s.add_argument("--run", action="store_true", help="run each offline row's command instead of reading its stamp")
    r = sub.add_parser("record", help="write the worker's parts on the lane's record")
    r.add_argument("id")
    _record_flags(r)
    d = sub.add_parser("adopt", help="take a ticket that a hand opened into the lane's record")
    d.add_argument("id")
    d.add_argument("mod")
    d.add_argument("--idea", required=True)
    d.add_argument("--bar", required=True)
    d.add_argument("--test", default="")
    d.add_argument("--owner-said", help="his words of the adopted ticket, as he typed them (kept on the record)")
    d.add_argument("--per-ruling", help="the ruling of the Conductor's act, when the adopted ticket carries no words of "
                                        "his (kept on the record)")
    _record_flags(d)
    t = sub.add_parser("stop", help="the idea is not small: stop and send it to the Designer")
    t.add_argument("id")
    t.add_argument("--why", required=True)
    t.add_argument("--publish", action="store_true")
    ls = sub.add_parser("list", help="one line per fast add")
    ls.add_argument("mod", nargs="?")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "open":
            open_fast_add(REPO, a.mod, said=a.owner_said, design_path=a.design_file, iid=a.id, dry=a.dry_run,
                          why=a.why, model=a.model, per_ruling=a.per_ruling)
            return 0
        if a.cmd == "status":
            rc, lines, _ = status(REPO, a.id, run=a.run)
            print("\n".join(lines))
            return rc
        if a.cmd == "record":
            record(REPO, a.id, **_record_kw(a))
            print("RECORDED %s: %s" % (a.id, rec_rel(a.id)))
            return _publish(REPO, "%s: fast add parts recorded" % a.id, [rec_rel(a.id)]) if a.publish else 0
        if a.cmd == "adopt":
            adopt(REPO, a.id, a.mod, a.idea, a.bar, said=a.owner_said, test=a.test, per_ruling=a.per_ruling,
                  **_record_kw(a))
            return _publish(REPO, "%s: adopted into the fast add lane" % a.id, [rec_rel(a.id)]) if a.publish else 0
        if a.cmd == "stop":
            rels = stop(REPO, a.id, a.why)
            return _publish(REPO, "%s: fast add stopped, not small" % a.id, rels) if a.publish else 0
        if a.cmd == "list":
            for rec in records(REPO, a.mod):
                try:
                    word = word_of(rec, parts(REPO, rec)[1])
                except CouldNotLook as e:
                    word = "UNMEASURED (%s)" % e
                print("%s  %s %s  %s: %s" % (rec["id"], rec.get("mod"), rec.get("version"), rec.get("idea"), word))
            return 0
    except Refused as e:
        print("REFUSED: %s" % e)
        return 2
    except CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
