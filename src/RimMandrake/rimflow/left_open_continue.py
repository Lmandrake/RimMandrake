#!/usr/bin/env python3
"""left_open_continue: a detached run that ends success with work left is continued by itself
(RIMMANDRAKE_CONTINUE_LEFT_OPEN_RUNS_WITHOUT_A_HAND_RELAUNCH).

2026-11-18: a four-ticket lane closed one ticket and exited, a five-step code split did step one and exited with a
LEFT OPEN note, and the Conductor relaunched each by hand; a third run, stopped by its spend cap mid-job, was resumed
by hand. Owner: "Why are you having to relaunch it?" His 2026-11-15 rule: a wait is automated or paused with an alarm,
never hand-walked.

  plan    finish calls it with the run's clone still standing: what the run left, from its own ledger
  run     `left_open_continue.py run --unit U`, its own unit (<U>-continue, --no-block) started by finish: it waits
          for the run's clone to be given back (detached_helper.launch does), checks the gates again and launches ONE
          continuation of the same work, same model, seat, budget and env, with a header quoting what was left

A run is continued when it ended success (exit 0) and either its item is still open with a `LEFT OPEN:` note written
since the run began, or its brief is a lane (it says "lane" and bullets ticket ids) with tickets still open: the
continuation then works the first open ticket. A run the spend watchdog stopped is continued only when its launch
carried `--continue-on-cap N` (default 0), at most N times along its chain: a cap stays meaningful. A run whose own
item is open works that item, the open lane tickets listed; a closed one hands off to the first open lane ticket whose
dated wait is not running. A run that ended success with its item open and nothing said (no LEFT OPEN: note, none in
its result text, no open lane ticket) is continued ONCE, kind `owed`, to close the item on its published sha or say
what is left; an owed continuation that ends the same way is the alarm (RIMMANDRAKE_CLOSE_DETACHED_ITEM_AT_RUN_END:
13 such runs were closed by hand in five days, 6 of them with work left, so a close from the exit alone is wrong).
A run that a writing stop order ended (`pipe stop --at-easy-spot | --write-now`) has its trial voided, but the void
does not bar its carry-on (control.carry_stop): it is planned like any run that ended success, and its continuation
starts only once the cause of the stop is gone: the stop's scope switch is lifted (the step waits, and the timed pass
kicks it after `pipe on`), and the account gate takes it as a NEW run, so a drain holds it until the switch. A stop
with --end, a kill or a hand void stays void (RIMMANDRAKE_CONTINUE_A_RUN_THE_CONDUCTOR_STOPPED_VOIDED_MEANS_NO_CARRY_ON:
2026-11-24, two runs stopped for the account switch wrote LEFT OPEN notes, read "the run is voided", and the Conductor
relaunched both by hand).
A run that a machine restart killed (detached_helper.restart_kill) is not continued here: stop_resume.py resumes it in its
own session and clone, once for each boot (design/specs/2026-12-28-crash-resume/boundary.md).
A run that ended its own work is not continued: it ended success and the last note it wrote on its open item opens by
handing the rest to the Conductor or the owner (HANDOFF_RX: "LEFT FOR THE CONDUCTOR: ...", "LEFT OPEN: only the
Conductor's close is left"). The Conductor log gets one line saying so
(RIMMANDRAKE_FIX_LEFT_OPEN_CONTINUE_RELAUNCHES_FINISHED_RUN_AS_INTERRUPTED: 2026-12-04, a gather run and a review run
wrote that note, were continued as owed, and the reviewer's brief began "An earlier attempt was interrupted"). The
first line of every relaunch brief says what the record shows (record_says).
Boundary: design/specs/2026-11-19-run-end-continue/boundary.md. Never continued:
any other killed run, a voided (but see above) or failed run, a closed item (a lane with every ticket closed), an owner-held mod, a paused pipeline,
a `pipe off` switch on its scope; a gate that cannot be read is a named no. A continuation that landed no work commit
on origin/main (`landed`: a commit in its own time that names its item and touches more than the ledger) is not
continued again: the next one is the alarm ALARM_ID in the Conductor log and no launch. A continuation that landed one
is continued again, with no count (RIMMANDRAKE_CONTINUE_BUILDER_PAST_THREE_RESTARTS_WHEN_EACH_MADE_PROGRESS: on
2026-12-03 a count of three a day stopped the Ignition builder twice, each segment having landed 16-31 commits). A
stuck run's effort ladder keeps its own guard. The header
carries no spend, cap or remainder (owner 2026-11-16: no launched agent is told its spend).

The continuation RESUMES the ended session (`--resume`) when its transcript is found and its last context is under
the applicable limit, whatever the time since it ended; the prompt is then the header alone. A LEFT OPEN checkpoint
uses the control store's `context.checkpoint_resume_max_tokens` and waits for the new-run account gate. A larger (or unreadable)
context starts FRESH when the run left a progress record (PROGRESS: or LEFT OPEN: notes on its item since its chain
began): the brief is the header, that record and the previous brief, and the record names why (continue_fresh_why).
With no progress record it resumes anyway, so nothing is lost (continue_resume_why). A session that began on another
account than the new run's is never resumed: the launch starts fresh (detached_helper.fresh_for_account). The Conductor's manual
`detached_helper.py launch --resume` follows the same rule (conductor_resume). Boundary:
design/specs/2026-11-21-live-sitting-context-burn/boundary.md (RIMMANDRAKE_STOP_RESUME_REWRITING_CONTEXT_A_MILLION_AT_ONCE).
A blind role never resumes a judgement: a judge, reader, examiner, challenger or coverage
judge starts fresh every time, or as a fork of a prepared judge session that passed the blindness check
(`judge_beside.py`; RIMMANDRAKE_LAUNCH_SIX_CONTEXT_KEEPING_CHANGES_FROM_THE_SCAN; owner 2026-11-20: "The
needless churn of shutdown->reload context->figure out what to do when you literally started that way before
shutdown. That needs to STOP." and "blind judges and others don't inherit the builder's context").
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import detached_helper as DH  # noqa: E402
import fulltext  # noqa: E402
import control_settings as CS  # noqa: E402

ALARM_ID = "DETACHED_CONTINUE_LIMIT_REACHED"
HEAD = "LEFT OPEN CONTINUE"
# A lane brief names itself a lane in its first heading ("# Lane watchers: ...", "# Lane 3 meters: ..."). The word
# anywhere else is no lane: on 2026-11-27 a readying brief that named "the ticket lane" and bulleted nine items to read
# was continued on one of them after its own item closed; judge briefs ("lane 1") and mod packets read the same way.
LANE_RX = re.compile(r"#+\s*lane\b", re.I)     # matched on the first heading line only (is_lane_brief)
BULLET_ID_RX = re.compile(r"^\s*[-*]\s+`([A-Z][A-Z0-9_]{7,})`", re.M)
# The control store keeps separate lines for ordinary resumes and saved LEFT OPEN checkpoints.
# Read them at each choice so a steering act binds without a software version.
PROGRESS_HEADS = ("PROGRESS:", "LEFT OPEN:")
RELOAD_PHRASE = "state saved, restart me"
# The opening words of a note that hands the rest to the Conductor or the owner. Opening words and these forms only: a
# note that merely names one of them (an order he gave, "the Conductor's log parser") is work left, and is continued.
_WHO = r"(?:the )?(?:Conductor|owner)"
_THEIRS = r"(?:" + _WHO + r"'s|his)"
_ACT = r"(?:act|close|pick|call|word|lift|talk|decision|ruling|answer|look|walk|pass|yes)\b"
HANDOFF_RX = re.compile(
    r"[*_ ]*(?:LEFT (?:OPEN )?FOR (?:THE )?(?:CONDUCTOR|OWNER)\b(?!-)"
    r"|LEFT OPEN:[*_ ]*(?:"
    r"(?:only|just) " + _THEIRS + r" [^.;:]{0,40}?\b(?:is|are) left\b"
    r"|(?:the rest|what is left|all that is left|the (?:one|only) (?:part|thing|act)(?: left)?) is (?:only )?"
    r"(?:for " + _WHO + r"\b(?!-)|" + _THEIRS + r"(?: " + _ACT + r"|\s*(?=[.,;:(]|$)))"
    r"|waits for " + _THEIRS + " " + _ACT +
    r"))", re.I)
CONDUCTOR_PROJECTS = None      # the transcripts' projects dir for conductor_resume (None: detached_helper's default)
BLIND_VERBS = ("JUDGE", "CHALLENGE", "PILOT", "EXAMINE")
ROLE_RX = re.compile(r"\byou are (?:a|an|the)\s+(?:[\w-]+\s+){0,2}?(judge|reviewer|reader|examiner|challenger)\b", re.I)
# A heading that assigns the role can identify an old launch. A heading about fixing its code cannot.
TITLE_RX = re.compile(r"^#+\s*(?:(?:a|the|one)\s+)?(blind (?:judge|challenge|read(?:er)?|review|round)|"
                      r"fresh read(?:er)?|second reader|naive judge|independent (?:read|review|judge)|"
                      r"coverage judge|examiner|challenger)\b", re.I)
TERMINAL = ("done", "dropped", "superseded")     # model.TERMINAL, without importing the ledger here
LEDGER_PATHS = ("infrastructure/state/ledger/", "infrastructure/state/items/", "infrastructure/state/queue/")  # cli._LEDGER_ONLY
READ_STATES = r"""
import json, os, sys
sys.path.insert(0, os.path.join("src", "RimMandrake", "rimflow"))
import time
import model
items = model.replay(model.read()).items


def start(i):
    try:
        import start_check as SC
        return SC.facts(items, items.get(i), time.time())
    except Exception as e:
        return {"unreadable": "%s: %s" % (type(e).__name__, e)}


print(json.dumps({i: {"state": getattr(items.get(i), "state", None), "wait_until": getattr(items.get(i), "wait_until", None),
                      "start": start(i)} for i in sys.argv[1:]}))
"""


def local(t):
    return time.strftime("%Y-%m-%d %I:%M %p %Z", time.localtime(t))


def brief_of(rec):
    """-> the brief the chain began with (a continuation's own brief is header + this), or ""."""
    for p in (rec.get("continue_brief_src"), rec.get("brief_src")):
        try:
            with open(p or "/nonexistent", encoding="utf-8", errors="replace") as f:
                return f.read()
        except OSError:
            continue
    return ""


def is_lane_brief(text):
    """True when the first heading line of `text` (the first line that starts with #) starts with the word Lane."""
    for line in (text or "").splitlines():
        if line.lstrip().startswith("#"):
            return bool(LANE_RX.match(line.lstrip()))
    return False


def lane_tickets_of(rec):
    """-> the ticket ids a lane brief bullets, in order; [] for a brief that is not a lane (its first heading does not
    start with the word Lane)."""
    b = brief_of(rec)
    if not is_lane_brief(b):
        return []
    return list(dict.fromkeys(BULLET_ID_RX.findall(b)))


def read_states(clone, ids):
    """-> {id: {"state", "wait_until", "start"}} as the run's clone folds its ledger; raises when it cannot be read."""
    if not ids:
        return {}
    r = subprocess.run([sys.executable, "-c", READ_STATES] + list(ids), cwd=clone, capture_output=True, text=True,
                       timeout=300, stdin=subprocess.DEVNULL)  # budget: class=rimflow
    if r.returncode:
        raise RuntimeError("ledger read in %s exited %d: %s" % (clone, r.returncode, (r.stderr or "")))
    return json.loads(r.stdout)


def capped(rec):
    """True when the spend watchdog (or claude's own budget stop) ended the run."""
    import role_launch as RL
    return DH.cap_stopped(RL.read_result({"out": rec.get("out") or "", "err": rec.get("err") or ""}))


def _state(v):
    """A lane read: {"state", "wait_until"}, or a bare state (a plan written before the waits were read)."""
    return v.get("state") if isinstance(v, dict) else v


def result_left_open(rec):
    """-> the run's own `LEFT OPEN:` paragraph from its result text (DH.result_left_open), its spend sentences taken
    out, or "" when the result says none. A run that wrote it only there said what is left."""
    import spend_talk
    return spend_talk.strip(DH.result_left_open(rec)).strip()


def last_left_open(notes, item, since):
    """-> the newest note on `item` since `since` that starts LEFT OPEN:, or None."""
    best = None
    for e in notes or []:
        t = DH._epoch(e.get("ts")) if isinstance(e, dict) else None
        if (t is not None and t >= since and e.get("id") == item and e.get("event") == "note"
                and str(e.get("text") or "").strip().upper().startswith(DH.LEFT_OPEN)):
            if best is None or t >= best[0]:
                best = (t, e)
    return best[1] if best else None


def handed_over(notes, item, rec):
    """-> the run's last note on `item` when its opening words hand the rest to the Conductor or the owner (HANDOFF_RX),
    else None. The run's own notes only: stamped with its unit and written since it began. Its run-end note, which the
    program writes under the same unit, is not one of them."""
    since, unit = rec.get("at") or 0, rec.get("unit")
    mine = []
    for e in notes or []:
        t = DH._epoch(e.get("ts")) if isinstance(e, dict) else None
        if (t is not None and t >= since and e.get("id") == item and e.get("event") == "note"
                and unit and e.get("role_unit") == unit
                and not str(e.get("text") or "").startswith("DETACHED run %s " % unit)):
            mine.append((t, e))
    if not mine:
        return None
    last = sorted(mine, key=lambda x: x[0])[-1][1]      # stable: of two in one second, the later in the ledger
    return last if HANDOFF_RX.match(str(last.get("text") or "").strip()) else None


def last_reload_note(notes, item, since):
    """-> the newest PROGRESS:/LEFT OPEN: note on `item` since `since` requesting a context reload
    ('state saved, restart me', RELOAD_PHRASE), or None."""
    best = None
    for e in notes or []:
        t = DH._epoch(e.get("ts")) if isinstance(e, dict) else None
        txt = str(e.get("text") or "").strip() if isinstance(e, dict) else ""
        if (t is not None and t >= since and e.get("id") == item and e.get("event") == "note"
                and txt.upper().startswith(PROGRESS_HEADS) and RELOAD_PHRASE in txt.lower()):
            if best is None or t >= best[0]:
                best = (t, e)
    return best[1] if best else None


def result_reload(rec):
    """-> the stripped report text when the run ended asking for a context reload ('state saved, restart me'), else ''."""
    import spend_talk
    txt = spend_talk.strip(DH.run_report(rec)).strip()
    return txt if RELOAD_PHRASE in txt.lower() else ""


# ---------------------------------------------------------------- gates (each injectable; a read failure is a no)
def _paused(mod):
    import pipeline_pause
    return pipeline_pause.blocks(mod)


def _held(mod):
    import mod_owner_hold
    h = mod_owner_hold.held(mod) if mod else None
    return mod_owner_hold.status(h) if h else None


def _voided(unit):
    import control as C
    return bool(C.voided([unit]))


def _blocked(spec):
    import control as C
    return C.blocked(spec)


def _stopped(unit):
    """-> the writing stop order that voided the unit and leaves it to be carried on, or None (control.carry_stop)."""
    import control as C
    return C.carry_stop(unit)


GATES = {"paused": _paused, "held": _held,
         "voided": _voided, "blocked": _blocked, "stopped": _stopped}
SWITCH_WAIT = "switch: "    # recheck's answer for a stopped run whose stop's switch (or another) still blocks it


def gate_why(rec, item, gates, seen=None, carry=True):
    """-> (the gate's name, why no continuation may start now), or (None, None). A run voided only by a writing stop
    that carries it on (the `stopped` gate) passes the voided gate; `seen["stopped"]` then holds that stop. carry
    False: every void is a no (a run that a machine restart killed, which waits for no stop's cause)."""
    g = dict(GATES, **(gates or {}))
    mod = (rec.get("env") or {}).get("RM_CONTROL_MOD")
    spec = {"family": "detached", "item": item, "mod": mod}
    for name, arg in (("voided", rec.get("unit")), ("held", mod), ("paused", mod), ("blocked", spec)):
        try:
            v = g[name](arg)
            if name == "voided" and v and carry:
                st = g["stopped"](arg)
                if st:
                    v = None
                    if seen is not None:
                        seen["stopped"] = st
        except Exception as e:  # noqa: BLE001  a gate that cannot be read never lets a launch through
            return name, "the %s gate could not be read (%s: %s)" % (name, type(e).__name__, e)
        if v:
            return name, ("the run is voided" if name == "voided" else str(v))
    return None, None


def gate_no(rec, item, gates):
    """-> why no continuation may start now, or None. Every void is a no here."""
    return gate_why(rec, item, gates, carry=False)[1]


def continuation_switch(rec, item, gates=None):
    if "ticket_switch" in (gates or {}):
        return gates["ticket_switch"](rec, item)
    import control as C
    from item_identity import item_mod
    mod = (rec.get("env") or {}).get("RM_CONTROL_MOD") or item_mod(item, C.known_mods())
    if not (item and mod):
        return None
    try:
        hold = C.blocked({"mod": mod})
    except C.Unreadable:     # could not look is a wait, never "no switch"
        return ("Launch waits: the switches could not be read (the control store, or on Guardian Archmagi's copy); "
                "it starts when they can be read (`./pipe why %s` names the cause)." % mod)
    return "Launch waits for %s. `./pipe why %s` names what lifts it." % (" ".join(hold.split()), mod) if hold else None


def landed(rec, now, repo=None, fetch=True, runner=subprocess.run):
    """-> (n, why, shas): the work commits this run landed on origin/main. A work commit is one whose committer time
    lies between the run's start and its end (or now), whose subject names the run's item or its chain's first item
    (`./publish -m "<ITEM>: ..."`), and which touches a file outside LEDGER_PATHS (a note or claim is no work).
    n is None when the look failed (UNMEASURED, why names it). repo: the run's clone while it stands, else this repo.
    One fetch first; a fetch that failed reads the clone's origin/main as it is, and why says so."""
    clone = rec.get("clone")
    repo = repo or (clone if clone and os.path.isdir(os.path.join(clone, ".git")) else DH.REPO)
    stale = ""
    if fetch:
        try:
            r = runner(["git", "fetch", "-q", "--no-tags", "origin", "main"], cwd=repo, capture_output=True, text=True,
                       # budget: class=call
                       timeout=120, stdin=subprocess.DEVNULL)
            if r.returncode:
                stale = "; fetch exit %d, origin/main may be stale" % r.returncode
        except (OSError, subprocess.SubprocessError) as e:
            stale = "; fetch failed (%s), origin/main may be stale" % str(e)[-80:]
    items = [x for x in (rec.get("item"), rec.get("continue_root_item")) if x]
    start, end = int(rec.get("at") or 0), int(rec.get("ended") or now)
    try:
        r = runner(["git", "log", "origin/main", "--since=@%d" % start, "--until=@%d" % end, "--format=%x1e%H %s",
                    "--name-only"], cwd=repo, capture_output=True, text=True,
                   # budget: class=call
                   timeout=120, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return None, "UNMEASURED: git log of origin/main in %s failed (%s)" % (repo, str(e)[-80:]), []
    if r.returncode:
        return None, "UNMEASURED: git log of origin/main in %s exit %d (%s)" % (
            repo, r.returncode, ((r.stderr or "") + (r.stdout or "")).strip()[-80:]), []
    shas = []
    for block in r.stdout.split("\x1e")[1:]:
        lines = [ln for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        sha, _, subject = lines[0].partition(" ")
        if any(i in subject for i in items) and any(not f.startswith(LEDGER_PATHS) for f in lines[1:]):
            shas.append(sha[:10])
    return len(shas), "%d work commit(s) naming %s on origin/main between %s and %s%s%s" % (
        len(shas), " or ".join(sorted(set(items))) or "no item", local(start), local(end),
        (" (" + ", ".join(shas[:5]) + ")") if shas else "", stale), shas


def relaunched(rec, targets, now, root=None):
    """-> the unit of a run of one of `targets` (the item, its lane's open tickets) launched after this run began (a
    hand relaunch, another continuation), or None."""
    import stop_resume as SR
    later = sorted((r for r in SR.recent_records(root, now) if r.get("unit") != rec.get("unit")
                    and r.get("item") in set(targets)
                    and (r.get("at") or 0) > (rec.get("at") or 0)
                    and r.get("status") not in ("launch_failed", "refused")), key=lambda r: r.get("at") or 0)
    return later[0]["unit"] if later else None


def waiting(got, now):
    """-> why the item's park forbids a continuation now, or None. The park is start_check's one answer (a block that
    holds, a dated wait ahead or unreadable: design/specs/2026-11-30-one-start-check/boundary.md), over the facts that
    the read in the clone wrote (`start`). A park that could not be read is a no, named. A read made before those facts
    were read gives only its wait date."""
    import start_check as SC
    g = got if isinstance(got, dict) else {}
    st = g.get("start")
    if isinstance(st, dict) and st.get("unreadable"):
        return "its park could not be read (%s), so it is treated as parked" % st["unreadable"]
    p = SC.check_facts(st if isinstance(st, dict) else {"wait_until": g.get("wait_until")}, now)
    return None if p is None else "%s, so a continuation now has nothing to do" % p.why


# ---------------------------------------------------------------- the stuck-worker ladder
# Owner by card 2026-11-25: a stuck worker gets "Effort up, then model up"; a Fable run on stuck work uses "High".
# Page design/specs/2026-11-25-effort-ladder/boundary.md. A run is stuck in two cases. Case one: the ticket filer
# (filing_gate.py) refused its set-down and the run ended without resolving that refusal (refused_why). Case two: the
# run ended with its test still red, or with a LEFT OPEN: note that names no cause outside the work (stuck_why).
# A cause outside the work: the owner or the Conductor acts next, a game, lane, file or account is held or paused, it
# waits for a date or another run, or it is not a helper's to do.
OUTSIDE_RX = re.compile(
    r"\b(?:owner|his (?:word|act|call|decision|look|walk|ruling)|(?:five|six) acts|Conductor|held|holds? (?:the|its) "
    r"(?:files?|game|bridge)|paused|cancel+ed|wait(?:s|ing)? (?:for|until|on)|until \d|account|quota|"
    r"leave line|no (?:free )?(?:game|lane)|no lane|lane is|is busy|another (?:live )?run|other mod|"
    r"(?:after|when) \S+ (?:lands|ends|is landed)|not (?:yet )?landed by|n[o']t a helper's|none a helper's|no tool|"
    r"no access|independent|blind|dated wait|(?:Guardian|SteveDesktop) lane|for the SSD)", re.I)
# The work's own test is still red.
RED_RX = re.compile(r"\b(?:FAIL(?:S|ED)?|still red|stays red|not met|not reproduced|did not hold|could not (?:fix|find)|"
                    r"cause (?:is )?unknown|no fix (?:found|worked)|stuck)\b", re.I)
# The run moved its work on: a part holds, a commit landed.
PROGRESS_RX = re.compile(r"\b(?:holds?|landed|published|built|done|closed|fixed)\b[^.;]{0,60}?\b[0-9a-f]{7,40}\b|"
                         r"\b(?:part|step) \S+ (?:holds|is done|landed)\b", re.I)


def refused_why(rec):
    """-> (stuck?, why) from the run's filing refusals: stuck when one is not resolved. A record that cannot be read is
    (False, why): it decides nothing here, and the run-end text already names it (detached_helper.filing_refusal_lines)."""
    try:
        import filing_gate as FG
        left, why = FG.read_refusals(rec.get("unit"), FG.state_dir())
    except Exception as e:  # noqa: BLE001
        return False, "its filing refusals could not be read (%s: %s)" % (type(e).__name__, e)
    if left is None:
        return False, "its filing refusals could not be read (%s)" % why
    if left:
        return True, "the filer refused its set-down of %s and the run did not resolve it" % ", ".join(
            r["id"] for r in left)
    return False, "no filing refusal is left open"


def stuck_why(text):
    """-> (stuck?, why) for a LEFT OPEN: note's words."""
    t = str(text or "")
    m = OUTSIDE_RX.search(t)
    if m:
        return False, "the note names a cause outside the work (%r)" % m.group(0)
    m = RED_RX.search(t)
    if m:
        return True, "the note says its test is still red (%r) and names no cause outside the work" % m.group(0)
    m = PROGRESS_RX.search(t)
    if m:
        return False, "the note names work that moved on (%r)" % m.group(0)
    return True, "the note names no cause outside the work"


def provider_usable(provider, reader=None):
    """-> False only when the account plan says NO for this provider's meter (`./acct can-use codex|agy`: under its
    line); a line that cannot be read is not a NO (a measurement that is missing is no finding about the provider), and
    Claude's own gate is the launch's (ACCOUNT GATE), not this step's."""
    acct = {"codex": "codex", "gemini": "agy"}.get(provider)
    if acct is None:
        return True
    try:
        if reader is None:
            import account_plan as AP
            reader = AP.meter_answer
        code, _ = reader(acct)
    except Exception:  # noqa: BLE001  a line that cannot be read does not skip a provider
        return True
    return code != 1


def ladder_step(rec, why, tried=None, providers=None, usable=None):
    """-> the ladder's next step for a stuck run: {"step": effort | provider | model | conductor, "provider", "model",
    "effort", "rung", "tried", "why"}. One ladder for every provider (effort.py holds the one route table):
      1. a higher effort on the same model (high -> xhigh; a Gemini model is named with its effort);
      2. another provider on the same rung, as a fresh run (providers: the run's own provider only, for a Claude run that
         the helper's plan() climbs, which keeps its own door; every provider for a Codex or Gemini end);
      3. a model on the next rung, as a fresh run (Sonnet -> Opus -> Fable 5.2 as before; Codex and Gemini have rungs 1-2);
      4. the Conductor, with the list of the routes tried. Fable 5.2 is the top (the fleet allows one attempt).
    tried: the job's routes so far (effort.route_key); no route is offered twice. A provider under its account line
    (usable(provider) False) is skipped and is not added to tried. -> None for a run the ladder does not climb: a model
    of no rung (no step is guessed for it) or a blind role (its verdict is calibrated for its model and effort, and its
    point is not to carry on another's work)."""
    import effort as EF
    provider = rec.get("provider") or "claude"
    model = rec.get("model")
    if EF.route(provider, model, None) is None or blind_role(rec, rec.get("item")):
        return None
    try:
        cur = EF.level(model, rec.get("effort")) if provider == "claude" else (
            EF.route(provider, model, rec.get("effort"))[2])
    except EF.UnderFloor:
        cur = EF.FLOOR      # an old record under the floor climbs from the floor
    rung = EF.rung_of(provider, model)
    seen = list(tried or [])
    key = EF.route_key(provider, model, cur)
    if key not in seen:
        seen.append(key)
    providers = tuple(providers or (("claude",) if provider == "claude" else EF.PROVIDERS))
    usable = usable or provider_usable

    def step(kind, p, r, lvl, model_out=None):
        lm = model_out or EF.launch_model(p, r, lvl)
        out_key = EF.route_key(p, lm, lvl)
        if out_key is None or out_key in seen:
            return None
        return {"step": kind, "provider": p, "model": lm, "effort": lvl, "rung": r, "tried": seen + [out_key],
                "why": ""}

    def said(got, text):
        got["why"] = "%s: %s" % (why, text)
        return got
    nxt = EF.effort_next(provider, model, cur)
    if nxt:
        got = step("effort", provider, rung, nxt, model_out=model if provider != "gemini" else None)
        if got:
            return said(got, "effort up, %s -> %s, same model %s" % (cur, nxt, got["model"]))
    for p in [x for x in EF.STEP_ORDER if x in providers and x != provider]:
        start = EF.route_start(p, rung)
        if not start or (p != "claude" and usable(p) is False):
            continue
        got = step("provider", p, rung, start[1], model_out=start[0])
        if got:
            return said(got, "another provider on rung %d, fresh: %s -> %s %s at %s" % (rung, provider, p, start[0], start[1]))
    for r in sorted(x for x in EF.RUNGS if x > rung):
        for p in [provider] + [x for x in EF.STEP_ORDER if x != provider]:
            start = EF.route_start(p, r)
            if p not in providers or not start or (p != provider and p != "claude" and usable(p) is False):
                continue
            lvl = EF.level(start[0], hard=True) if p == "claude" else start[1]   # stuck work is hard: Fable starts at high
            got = step("model", p, r, lvl, model_out=start[0])
            if got:
                return said(got, "at %s: model up, %s -> %s at %s, fresh from its progress record" % (cur, model, start[0], lvl))
    return {"step": "conductor", "provider": provider, "model": model, "effort": cur, "rung": rung, "tried": seen,
            "why": "%s; %s is the top of the ladder, so it goes to the Conductor (tried: %s)" % (
                why, model, ", ".join(seen))}


# ---- the climb of a job whose run ended (RIMMANDRAKE_BUILD_CLIMB_FOR_STUCK_CODEX_AND_GEMINI_RUNS; design/specs/
# 2026-12-07-one-decider/climb_boundary.md). The writer of a run's end states the facts below in its hand-off record's
# evidence, in this one spelling; the climb reads the record, never the run's prose.

def raise_first(rec, p, now, log_path=None, root=None):
    """The ladder's end: one RAISE FIRST line in the Conductor log, with the note, once per run. Nothing is launched
    and nothing is filed. -> plan with act raised | raise_failed | none."""
    rec = DH.read_record(rec["unit"], root) or rec
    if rec.get("ladder_raised"):
        return dict(p, act="none", why="the ladder's end was raised already")
    note = (p.get("note") or {}).get("text") or ""
    text = ("STUCK WORKER at the ladder's end: %s on %s (model %s, effort %s). %s.\n  RAISE FIRST: %s is stuck after "
            "every step of the effort ladder; nothing is launched and nothing is filed. Its note: %s" % (
                rec["unit"], rec["item"], rec.get("model"), rec.get("effort") or "table", p["why"], rec["item"],
                " ".join(str(note).split())))
    try:
        DH.conductor_line(text, now, log_path, head="EFFORT LADDER")
    except Exception as e:  # noqa: BLE001
        rec["ladder_raise_failed"] = {"at": now, "why": "%s: %s" % (type(e).__name__, e)}
        DH.write_record(rec, root)
        return dict(p, act="raise_failed", log_failed="%s: %s" % (type(e).__name__, e))
    rec["ladder_raised"] = {"at": now, "why": p["why"]}
    DH.write_record(rec, root)
    journal({"at": DH.iso(now), "unit": rec["unit"], "item": rec["item"], "act": "raise", "why": p["why"]}, root)
    return dict(p, act="raised")


def plan(rec, got, lane_states, now=None, gates=None, root=None):
    """-> {act: continue|alarm|none, why, ...}. rec: the finished run (its result set); got: read_item's {state, notes}
    for its item from the run's clone; lane_states: {ticket: state} for its lane's tickets."""
    now = now or time.time()
    item = rec.get("item")
    res = str(rec.get("result") or "")
    base = {"unit": rec.get("unit"), "item": item}
    if rec.get("continued_by"):
        return dict(base, act="none", why="already continued as %s" % rec["continued_by"])
    if res.startswith("killed"):
        boot = (gates or {}).get("boot")
        restart, unread = DH.restart_kill(rec, boot() if boot else None)
        if restart:
            return dict(base, act="none", why="killed by a machine restart (%s): stop_resume.py resumes it in its own "
                        "session" % restart)
        return dict(base, act="none", why="killed runs are never continued (%s)%s" % (
            res, "; whether a machine restart killed it could not be read: %s" % unread if unread else ""))
    cap = capped(rec)
    opt = int(rec.get("continue_on_cap") or 0)
    used = int(rec.get("cap_continues_used") or 0)
    if cap and used >= opt:
        return dict(base, act="none", why="stopped by the spend watchdog; its launch's --continue-on-cap %d is %s"
                    % (opt, "used" if opt else "not set"))
    if not cap and not res.startswith("success ("):
        return dict(base, act="none", why="the run did not end success (%s)" % (res or "no result"))
    if not isinstance(got, dict):
        return dict(base, act="none", why="its item's state could not be read from the run's clone")
    state = got.get("state")
    lane = lane_tickets_of(rec)
    ls = lane_states or {}
    open_lane = [t for t in lane if _state(ls.get(t)) and _state(ls.get(t)) not in TERMINAL]
    noted = last_left_open(got.get("notes"), item, rec.get("at") or 0)
    said = "" if noted else result_left_open(rec)
    if said:
        noted = {"ts": "its result text", "text": said}
    reloaded = last_reload_note(got.get("notes"), item, rec.get("at") or 0)
    reload_said = "" if (reloaded or noted) else result_reload(rec)
    if reload_said:
        reloaded = {"ts": "its result text", "text": reload_said}
    item_open = bool(state) and state not in TERMINAL
    over = handed_over(got.get("notes"), item, rec) if item_open and not cap else None
    # still its own work: another open lane ticket, a context reload it asked for, a set-down the filer refused
    if over and not [t for t in open_lane if t != item] and not result_reload(rec) and not refused_why(rec)[0]:
        return dict(base, act="none", handed_over=str(over.get("text")), why="the run ended its own work: its last note "
                    "on %s hands the rest to the Conductor or the owner" % item)
    kind = None
    newer_reload = reloaded and (not noted or (noted.get("ts") != "its result text" and
                                              DH._epoch(reloaded.get("ts")) >= DH._epoch(noted.get("ts"))))
    if item_open and newer_reload:
        target, kind, noted = item, "reload", reloaded
    elif item_open and (noted or open_lane or cap):
        target = item
    elif open_lane:
        free = [t for t in open_lane if not waiting(ls.get(t), now)]
        if not free:
            return dict(base, act="none", why="every open lane ticket waits: " + "; ".join(
                "%s: %s" % (t, waiting(ls.get(t), now)) for t in open_lane))
        target = free[0]
    elif not item_open:
        return dict(base, act="none", why="%s is %s" % (item, state or "absent from the ledger"))
    else:
        target, kind = item, "owed"
    switch = continuation_switch(rec, target, gates)
    owed_alarm = ("%s is still %s after a continuation asked only to close it or say what is left, and it did neither"
                  % (item, state)) if kind == "owed" and rec.get("continue_kind") == "owed" else None
    if owed_alarm and not switch:
        return dict(base, act="alarm", why=owed_alarm)
    waits = waiting(got, now) if target == item else None
    if waits:
        return dict(base, act="none", why=waits)
    seen = {}
    gname, no = gate_why(rec, target, gates, seen)
    stopped = seen.get("stopped")
    if no and not switch and not (stopped and gname == "blocked"):     # the step waits for the switch to lift
        return dict(base, act="none", why=no)
    ladder = None
    if target == item and not cap and kind != "reload":
        stuck, swhy = refused_why(rec)
        if stuck:
            kind = None     # a refused set-down is stuck work, not an item left unsaid
        elif noted and kind is None:
            stuck, swhy = stuck_why(noted.get("text"))
        if stuck:
            ladder = ladder_step(rec, swhy)
    if ladder and ladder["step"] == "conductor" and not switch:
        return dict(base, act="raise", why=ladder["why"], ladder=ladder,
                    note={"ts": noted.get("ts"), "text": noted.get("text")} if noted else None)
    if kind != "reload" and rec.get("continued_from") and not ladder and not switch:
        n, lwhy, _ = ((gates or {}).get("landed") or landed)(rec, now)
        if not n:       # 0 landed, or a look that failed: a named no
            return dict(base, act="alarm", why="continuation %s of %s landed no work commit, so the next one does not "
                        "start: %s" % (rec.get("continue_n") or "?", rec.get("continue_root_item") or item, lwhy))
    progress = progress_record(got.get("notes"), [x for x in (item, rec.get("continue_root_item")) if x],
                               chain_start(rec, root))
    if said:
        progress.append({"ts": "its result text", "text": said})
    elif reload_said:
        progress.append({"ts": "its result text", "text": reload_said})
    return dict(base, act="continue", target=target, open_lane=open_lane, capped=cap, kind=kind, progress=progress,
                ladder=ladder, stopped=stopped, waits_on=(SWITCH_WAIT + no) if no else None,
                **({"switch_hold": switch} if switch else {}),
                **({"owed_alarm": owed_alarm} if owed_alarm else {}),
                note={"ts": noted.get("ts"), "text": noted.get("text")} if noted else None,
                n=int(rec.get("continue_n") or 0) + 1,
                why=("stopped from outside; --continue-on-cap %d" % opt) if cap else
                    ("ended by stop order %s (%s), carried on once its cause is gone" % (
                        stopped["act"], stopped["mode"])) if stopped else
                    "context reload requested ('state saved, restart me')" if kind == "reload" else
                    "ended success with its item open and nothing said (OWED)" if kind == "owed" else
                    ("LEFT OPEN note" + (" in its result" if said else "") if noted and target == item
                     else "%d lane ticket(s) open" % len(open_lane)))


def blind_role(rec, target=None):
    """-> the blind role this run holds (a judge, reader, examiner, challenger, coverage judge: its point is NOT to
    carry another's context), or None. Read the launch's role or stage, its item names and the opening of its brief.
    A builder whose brief only names blind work as its subject keeps its checkpoint."""
    import item_packet
    b = brief_of(rec)
    role = item_packet.role_of(b, rec.get("env"))
    if role:
        return role
    for it in (rec.get("item"), target):     # BLIND and a judge's verb: its slot-2 verb, or any word of an old name
        s = str(it or "").upper()
        verbs = [s[12:].split("_", 1)[0]] if s.startswith("RIMMANDRAKE_") else s.split("_")
        if "BLIND" in s.split("_") and any(v in BLIND_VERBS for v in verbs):
            return "item %s" % it
    m = ROLE_RX.search(b[:800])  # cut-ok: search the brief header for a role
    if m:
        return "its brief says %r" % m.group(0)
    first = next((ln for ln in b.splitlines() if ln.strip()), "")
    m = TITLE_RX.match(first.lstrip())
    return "its brief's title starts with %r" % m.group(1) if m else None


def chain_start(rec, root=None):
    """-> the start time of the chain's first run (its continue_root's record), else this run's own start."""
    first = DH.read_record(rec["continue_root"], root) if rec.get("continue_root") else None
    for r in (first, rec):
        if isinstance((r or {}).get("at"), (int, float)):
            return r["at"]
    return 0


def progress_record(notes, items, since):
    """-> the run's progress record: every note on one of `items` whose text starts PROGRESS: or LEFT OPEN: (any case),
    written at or after `since`, as [{"ts", "text"}] oldest first, each text whole."""
    out = []
    for e in notes or []:
        t = DH._epoch(e.get("ts")) if isinstance(e, dict) else None
        if (t is not None and t >= since and e.get("event") == "note" and e.get("id") in set(items)
                and str(e.get("text") or "").strip().upper().startswith(PROGRESS_HEADS)):
            out.append((t, {"ts": e.get("ts"), "text": str(e.get("text"))}))
    return [n for _, n in sorted(out, key=lambda x: x[0])]


def progress_block(progress):
    """The progress record as brief text, or "" when there is none."""
    if not progress:
        return ""
    lines = ["---- the run's progress record (its PROGRESS: and LEFT OPEN: notes, oldest first, verbatim) ----"]
    for n in progress:
        lines.append("[%s]" % (n.get("ts") or "?"))
        lines += ["> " + ln for ln in str(n.get("text") or "").splitlines() or [""]]
    return "\n".join(lines) + "\n"


def whole_or_fresh(ctx, progress, limit=None):
    """The one rule. -> (resume?, why). ctx: the session's last context in tokens, or None when unreadable."""
    if limit is None:
        limit = CS.setting("context.resume_max_tokens")
    if ctx is not None and ctx < limit:
        return True, "its context of %d tokens is under %d: it resumes" % (ctx, limit)
    size = ("its context of %d tokens is at or over %d" % (ctx, limit) if ctx is not None else
            "its context is UNMEASURED (no main-thread usage), counted as at or over %d" % limit)
    if progress:
        return False, "%s, and it left a progress record (%d note(s)): a fresh session starts from it" % (
            size, len(progress))
    return True, "%s, but it left no progress record (no PROGRESS: or LEFT OPEN: note since its chain began): it " \
                 "resumes, so nothing is lost" % size


def ended_transcript(rec, projects=None):
    """-> (session id, its transcript path) of the ended run, either one None when it cannot be found."""
    import role_launch as RL
    res = RL.read_result(dict(rec))
    result_sid = res.get("session_id") if isinstance(res, dict) else None
    candidates = (result_sid, rec.get("session_id"), rec.get("resume_session"), rec.get("session"))
    sid = next((s for s in candidates if isinstance(s, str) and DH.SESSION_RE.fullmatch(s)), None)
    if not sid:
        import stop_resume as SR
        sid = SR.session_of(rec, projects)
    return sid, (DH.find_transcript(sid, projects) if sid else None)


def resume_choice(rec, p, now, projects=None):
    """-> (session id, None, why it resumes) to resume the ended run's session, or (None, why it starts fresh, None)."""
    if p.get("kind") == "reload":
        return None, "context reload ('state saved, restart me'): starting fresh from saved state and progress record", None
    role = blind_role(rec, p.get("target"))
    if role:
        return None, "a blind role (%s) always starts fresh, never in a session that holds earlier context" % role, None
    sid, t = ended_transcript(rec, projects)
    if not t:
        return None, "no transcript of its session was found", None
    limit = CS.setting("context.checkpoint_resume_max_tokens" if p.get("note") else "context.resume_max_tokens")
    resume, why = whole_or_fresh(DH.context_tokens(t), p.get("progress") or [], limit)
    return (sid, None, why) if resume else (None, why, None)


def conductor_resume(session, item, brief, projects=None, reader=None, env=None):
    """The Conductor's `launch --resume SESSION`, under the one rule. -> {"session": the session to resume or None,
    "brief": the brief to launch, "extra": record fields, "line": one line to print first, or ""}.
    A converted resume also returns the launch env with any fresh-start role carried over."""
    projects = projects or CONDUCTOR_PROJECTS
    t = DH.find_transcript(session, projects)
    if not t:          # the launch itself refuses a session with no transcript, as before
        return {"session": session, "brief": brief, "extra": {}, "line": ""}
    mine = sorted((r for r in DH.all_records() if session in (r.get("session"), r.get("resume_session"))
                   and isinstance(r.get("at"), (int, float))), key=lambda r: r["at"])
    if not mine:
        return {"session": session, "brief": brief, "line": "", "extra": {"continue_resume_why": "no run record holds "
                "session %s, so its progress record cannot be read: it resumes" % session}}
    got = (reader or (lambda i: DH.read_item(DH.REPO, i)))(item)
    if not isinstance(got, dict):       # could not look: never read as "no progress record", said as its own cause
        return {"session": session, "brief": brief, "line": "", "extra": {"continue_resume_why": "the notes of %s "
                "could not be read (progress record UNMEASURED): it resumes" % item}}
    items = [item] + [x for x in (mine[0].get("continue_root_item"), mine[0].get("item")) if x and x != item]
    progress = progress_record(got.get("notes"), items, chain_start(mine[0]))
    resume, why = whole_or_fresh(DH.context_tokens(t), progress)
    if resume:
        return {"session": session, "brief": brief, "extra": {"continue_resume_why": why}, "line": ""}
    new = {"item": item, "env": env}
    text = _fresh_text(new, session, item, brief, why, brief_of(mine[0]), progress)
    return {"session": None, "brief": text, "env": new["env"], "line": DH.FRESH_LINE % (session, why),
            "extra": {"continue_how": "fresh", "continue_fresh_why": why, "resume_converted_from": session}}


def _fresh_text(new, session, item, brief, why, orig, progress, unread=""):
    """The brief of a fresh start in place of a resume: the brief given, what stands, the progress record and the
    session's first brief. new: {"item", "env"}, whose env gets a fresh-start role (DH.mark_fresh)."""
    rest = "\n---- the previous run's brief ----\n" + orig.rstrip() + "\n" if orig.strip() else ""
    role = DH.mark_fresh(new, brief + "\n\n" + rest, session)
    if role:        # a judge or a reader starts with no history of the item (mark_fresh)
        progress = []
    rest = progress_block(progress) + rest
    packet_hint = "" if role else (" and the ITEM PACKET below (no packet, or a part left out: `python3 "
                                   "src/RimMandrake/rimflow/cli.py show %s`)" % item)
    return (brief.rstrip() + "\n\nThis is a FRESH session, not a resume of session %s (%s). Your clone stands on "
            "origin/main, or holds the unpublished work of that session (read `git status`). First read `git log "
            "--oneline -15`%s; do not redo work that is already published. Then carry on %s.\n\n" % (
                session, why, packet_hint, "from the progress record below" if progress else
                "with the work of the brief below; that session left no progress record that could be read" +
                (" (%s)" % unread if unread else ""))) + rest


def saved_progress(item, runs, clone):
    """-> (the PROGRESS: and LEFT OPEN: notes that the chain of `runs` (oldest first) left on `item`, why unread or "").
    clone: the new run's, on origin/main. The launcher's own clone can be older than the note (2026-12-29: a note
    published 7 minutes before was missing from a brief)."""
    if not runs:
        return [], "no run record holds the session"
    got = DH.read_item(clone, item)
    if not isinstance(got, dict):
        return [], "the notes of %s could not be read" % item
    items = [item] + [x for x in (runs[0].get("continue_root_item"), runs[0].get("item")) if x and x != item]
    return progress_record(got.get("notes"), items, chain_start(runs[0])), ""


def fresh_text(session, item, brief, why, clone, env=None):
    """The brief of a launch that was asked to resume `session` and may not (another account): the brief given, the
    session's progress record, the brief its first run had."""
    try:
        runs, unread = DH.session_records(session), ""
    except OSError as e:
        runs, unread = [], "the run records are unreadable (%s)" % e
    progress, unread2 = saved_progress(item, runs, clone)
    return _fresh_text({"item": item, "env": env}, session, item, brief, why, brief_of(runs[0]) if runs else "",
                       progress, unread or unread2)


def record_says(rec, p):
    """-> what the record shows of the previous run, for the first line of its relaunch brief. It never says why a run
    was stopped, and never "interrupted" for a run that exited 0."""
    if p.get("stopped"):
        return "was stopped"
    if not str(rec.get("result") or "").endswith("(exited 0)"):
        return "was interrupted"
    if p.get("capped"):
        return "was stopped"
    if p.get("kind") == "owed":
        return "ended with its item still open and said nothing about what is left"
    return "ended with work left"


def header(rec, p, now):
    """The continuation's brief header. Its first line says what the record shows (record_says). Never a word on spend,
    its cap, what is left of one or why a run was stopped (RIMMANDRAKE_HIDE_CAP_STOP_FROM_RESUMED_RUN_READER_TRIMMED)."""
    if p.get("kind") == "reload":
        lines = ["CONTEXT RELOAD (left_open_continue.py, %s): segment %d for %s (the previous segment %s)." % (
            local(now), p["n"] + 1, rec.get("continue_root_item") or rec["item"], record_says(rec, p))]
        lines.append("Your previous segment %s on %s saved state and requested a fresh context reload ('state saved, "
                     "restart me'). Reconcile first: check the clone (`git log --oneline -15`, uncommitted state) and, "
                     "if working at a live game, confirm the live game matches your `session.checkpoint` (staging again "
                     "from the checkpoint save if it differs). Do not re-measure rows that already stand."
                     % (rec["unit"], rec["item"]))
        if p.get("note"):
            lines.append("Its reload note (%s), verbatim:" % (p["note"].get("ts") or "?"))
            lines += ["> " + ln for ln in str(p["note"].get("text") or "").splitlines() or [""]]
        return "\n".join(lines) + "\n" + ("\n" + progress_block(p.get("progress")) if p.get("progress") else "")
    lines = ["CONTINUED BY ITSELF (left_open_continue.py, %s): continuation %d for %s (the previous run %s). Publish "
             "your work as you go: a continuation that lands no work commit is not continued again." % (
                 local(now), p["n"], rec.get("continue_root_item") or rec["item"], record_says(rec, p))]
    if p.get("capped") or (p.get("stopped") and p.get("kind") != "owed"):
        lines.append("Your previous run %s on %s %s before it finished." % (rec["unit"], rec["item"],
                                                                             record_says(rec, p)))
    elif p.get("kind") == "owed":
        lines.append("Your previous run %s on %s ended success but left the item open and said nothing: no close, no "
                     "LEFT OPEN: note. Your one job is to settle that. If its work is done and published, close the item "
                     "on that sha (`python3 src/RimMandrake/rimflow/cli.py close %s --sha <sha> --seat %s --why \"...\"`). "
                     "If work is left, do it and close, or write a note whose text starts LEFT OPEN: and says exactly "
                     "what is left. Ending with neither raises an alarm to the Conductor."
                     % (rec["unit"], rec["item"], rec["item"], rec.get("seat") or "BENCH"))
    else:
        lines.append("Your previous run %s on %s ended success with work left, so it is carried on without a hand "
                     "relaunch." % (rec["unit"], rec["item"]))
    if p.get("note"):
        lines.append("Its LEFT OPEN note (%s), verbatim:" % (p["note"].get("ts") or "?"))
        lines += ["> " + ln for ln in str(p["note"].get("text") or "").splitlines() or [""]]
    if p.get("ladder"):
        lad = p["ladder"]
        lines.append("You were stuck, so the effort ladder carries you on one step up (%s). Use the Test Pilot's method "
                     "now: write each theory before you test it, and change one thing per experiment." % lad["why"])
        lines.append("If you are still stuck when you end, first write a note whose text starts PROGRESS: with each "
                     "theory, its experiment, its reading, and the files that matter, then your LEFT OPEN: note. %s" % (
                         "A higher model starts fresh from that record." if lad["step"] == "effort" else
                         "The Conductor reads that record next."))
    if p.get("open_lane"):
        lines.append("Still open: %s (lane tickets in the brief below; you work %s first)."
                     % (", ".join("`%s`" % t for t in p["open_lane"]), p["target"]))
    if p.get("resumed"):
        lines.append("This is the same session, resumed: everything above is your own earlier work. Your clone is a new "
                     "one on origin/main (the footer names it): what you had not published is not in it%s. Read `git "
                     "log --oneline -5` and carry on from where you stopped; do not re-read what you already know." % (
                         "; it was saved in %s (HEAD, diff.patch, untracked.tar, deleted)" % rec["bundle"]
                         if rec.get("bundle") else ""))
        return "\n".join(lines) + "\n"
    import item_packet
    role = item_packet.role_of(brief_of(rec), rec.get("env"))
    packet_hint = "" if role else (" and the ITEM PACKET below (no packet, or a part left out: `%s`)"
                                   % (item_packet.SHOW % p["target"]))
    lines.append("This is a fresh session with no memory of the previous one. Your clone stands on origin/main, with "
                 "the previous run's unpublished work restored from its bundle when it left one (read `git status`; "
                 "your record's clone_how says what came back). First "
                 "read `git log --oneline -15`%s; do not redo work that is already published. Then carry on from where "
                 "it stopped%s." % (packet_hint, ", as the progress record below says" if p.get("progress") else ""))
    return "\n".join(lines) + "\n" + ("\n" + progress_block(p.get("progress")) if p.get("progress") else "")


def alarm(rec, p, now, log_path=None, root=None):
    """The Conductor-log alarm, once per run. A log write that failed marks nothing, so the next pass raises it again.
    -> plan with act alarmed | alarm_failed | none."""
    rec = DH.read_record(rec["unit"], root) or rec
    if rec.get("continue_alarm"):
        return dict(p, act="none", why="alarm already raised")
    msg = ("ALARM %s: %s on %s ended with work left and is NOT continued: %s. Look at the item "
           "(rimflow show %s) and relaunch by hand or close it." % (
               ALARM_ID, rec["unit"], rec["item"], p["why"], rec["item"]))
    import handoff_record as HR
    try:
        rec_h, _ = HR.shadow_write({"writer": "left_open_continue", "ticket": rec["item"], "about": "run:" + rec["unit"],
                                    "kind": "continue limit reached", "outcome": "failed", "reason": "fix-unknown",
                                    "evidence": "run:" + rec["unit"], "text": "%s: %s" % (HEAD, msg)}, now=now)
        DH.conductor_line(msg, now, log_path, head=HEAD, owed=HR.old_line_owed(rec_h))
    except Exception as e:  # noqa: BLE001
        rec["continue_alarm_failed"] = {"at": now, "why": "%s: %s" % (type(e).__name__, e)}
        DH.write_record(rec, root)
        journal({"at": DH.iso(now), **{k: v for k, v in p.items() if k != "note"}, "act": "alarm_failed",
                 "log_failed": str(e)}, root)
        return dict(p, act="alarm_failed", log_failed="%s: %s" % (type(e).__name__, e))
    rec["continue_alarm"] = {"at": now, "why": p["why"]}
    rec.pop("continue_alarm_failed", None)
    DH.write_record(rec, root)
    journal({"at": DH.iso(now), **{k: v for k, v in p.items() if k != "note"}, "act": "alarm"}, root)
    return dict(p, act="alarmed")


def journal(row, root=None):
    try:
        with open(os.path.join(DH.runs_dir(root), "left_open_continue.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(row, sort_keys=True, default=str) + "\n")
    except OSError:
        pass


def read_target(target):
    """The step's own read of its target, from the clone the step runs in. -> read_item's dict, or None."""
    return DH.read_item(DH.REPO, target)


def recheck(rec, now, gates=None, root=None, reader=None):
    """The continuation step's own look, minutes after finish planned it: the plan still stands? -> why not, or None.
    The target is read again (a close or a new dated wait since finish stops the launch)."""
    p = rec.get("continue_plan") or {}
    if p.get("act") != "continue":
        return "no continuation planned"
    if rec.get("continued_by"):
        return "already continued as %s" % rec["continued_by"]
    claim = rec.get("continue_claim")
    if claim and now - claim < 900:
        return "another continuation step claimed it at %s" % local(claim)
    later = relaunched(rec, [p["target"]] + list(p.get("open_lane") or []), now, root)
    if later:
        return "already relaunched as %s" % later
    gname, no = gate_why(rec, p["target"], gates)
    if no:
        return (SWITCH_WAIT + no) if p.get("stopped") and gname == "blocked" else no
    try:
        got = (reader or read_target)(p["target"])
    except Exception as e:  # noqa: BLE001
        got, err = None, "%s: %s" % (type(e).__name__, e)
    else:
        err = "no ledger answer"
    if not isinstance(got, dict):
        return "the target %s could not be read again before launch (%s)" % (p["target"], err)
    st = got.get("state")
    if not st or st in TERMINAL:
        return "the target %s is now %s" % (p["target"], st or "absent from the ledger")
    return waiting(got, now)


def continued_line(unit, rec, p, new, lad, sid, fresh_why):
    """The Conductor's line for a continuation that launched. A continuation has no daily count (its guard is
    progress), so no line names one."""
    how = "%s, %s" % (("EFFORT LADDER: " + lad["why"]) if lad else "same model %s" % rec.get("model"),
                      "its session resumed" if sid else "fresh: " + str(fresh_why))
    if p.get("kind") == "reload":
        return "%s on %s requested a context reload (%s); continued as %s on %s, %s (reload %d; a reload spends no " \
               "daily continuation slot)" % (unit, rec["item"], p.get("why"), new, p["target"], how, p["n"])
    return "%s on %s ended with work left (%s); continued as %s on %s, %s (continuation %d; the next one starts only " \
           "if this one lands a work commit)" % (unit, rec["item"], p.get("why"), new, p["target"], how, p["n"])


def wait_for_account(rec, now, why, root):
    rec["continue_waits"] = {"at": now, "why": why}
    DH.write_record(rec, root)
    journal({"at": DH.iso(now), "unit": rec["unit"], "item": rec.get("item"), "act": "waits", "why": why}, root)
    return {"unit": rec["unit"], "act": "none", "why": "waits for the account switch: " + why[:200]}  # cut-ok: terminal display


def wait_for_ticket_switch(rec, item, now, why, root):
    old = rec.get("continue_waits") or {}
    if old.get("why") != why:
        rec["continue_waits"] = {"at": now, "why": why, "on": "switch"}
        DH.write_record(rec, root)
        journal({"at": DH.iso(now), "unit": rec["unit"], "item": item, "act": "waits", "why": why}, root)
    return {"unit": rec["unit"], "act": "none", "why": why}


def run(unit, now=None, launch_fn=None, gates=None, root=None, log_path=None, reader=None, projects=None,
        plan_dir=None):
    """The continuation unit's step: launch the planned continuation once. -> {act, why, ...}. plan_dir: a test's
    account plan folder (account_end_wait)."""
    now = now or time.time()
    rec = DH.read_record(unit, root)
    if not rec:
        return {"unit": unit, "act": "none", "why": "no record"}
    p = dict(rec.get("continue_plan") or {})
    if p.get("act") == "continue" and not rec.get("continued_by"):
        switch = continuation_switch(rec, p["target"], gates)
        if switch:
            return wait_for_ticket_switch(rec, p["target"], now, switch, root)
    why = recheck(rec, now, gates, root, reader)
    if why and why.startswith(SWITCH_WAIT):      # a stopped run: its stop's cause (a switch) is not gone yet
        rec["continue_waits"] = {"at": now, "why": why, "on": "switch"}
        DH.write_record(rec, root)
        journal({"at": DH.iso(now), "unit": unit, "item": rec.get("item"), "act": "waits", "why": why}, root)
        return {"unit": unit, "act": "none", "why": "waits for the switch to lift: " + why[len(SWITCH_WAIT):][:200]}  # cut-ok: terminal display
    if why:
        if p.get("act") == "continue":
            rec["continue_skipped"] = {"at": now, "why": why}
            DH.write_record(rec, root)
            journal({"at": DH.iso(now), "unit": unit, "item": rec.get("item"), "act": "skipped", "why": why}, root)
        return {"unit": unit, "act": "none", "why": why}
    if p.get("owed_alarm"):
        return alarm(rec, dict(p, why=p["owed_alarm"]), now, log_path, root)
    if (p.get("ladder") or {}).get("step") == "conductor":
        return raise_first(rec, dict(p, why=p["ladder"]["why"]), now, log_path, root)
    new_account_gate = needs_new_account_gate(p)
    waits_for = account_end_wait(now, plan_dir, carried=not new_account_gate)
    if waits_for:       # its run was told to save and end because the account ends: kick_waiting starts it after
        return wait_for_account(rec, now, waits_for, root)
    rec["continue_claim"] = now
    DH.write_record(rec, root)
    root_brief = rec.get("continue_brief_src") or rec.get("brief_src")
    sid, fresh_why, resume_why = resume_choice(rec, p, now, projects)
    lad = p.get("ladder") or {}
    if lad.get("step") == "model":      # a model change writes the whole context again: the fresh start is cheaper
        sid, fresh_why, resume_why = None, "the effort ladder moves to a higher model (%s -> %s): a model change " \
            "writes the whole context again, so it starts fresh from the worker's progress record" % (
                rec.get("model"), lad.get("model")), None
    model = lad.get("model") if lad.get("step") == "model" else rec.get("model")
    role = blind_role(rec, p["target"])
    import stop_resume as SR

    def written(resumed):
        orig = brief_of(rec)
        if role:
            return ("An earlier attempt %s. Carry on with the original assignment in a fresh session.\n\n%s"
                    % (record_says(rec, p), orig)) if orig.strip() else orig
        text = header(rec, dict(p, resumed=resumed), now)
        if orig.strip() and not resumed:
            text += "\n---- the previous run's brief ----\n" + orig.rstrip() + "\n"
        return SR.with_card_text(p["target"], text, DH.REPO)
    extra = {"continued_from": unit, "continue_root": rec.get("continue_root") or unit,
             "continue_root_item": rec.get("continue_root_item") or rec["item"], "continue_n": p["n"],
             "continue_brief_src": root_brief, "continue_on_cap": int(rec.get("continue_on_cap") or 0),
             "cap_continues_used": int(rec.get("cap_continues_used") or 0) + (1 if p.get("capped") else 0)}
    if new_account_gate:
        extra["continue_new_account_gate"] = True
    if p.get("kind"):
        extra["continue_kind"] = p["kind"]
    extra["effort"] = lad.get("effort") or DH.effort_of(rec)      # not stuck: the same effort as the run it carries on
    if lad:
        extra["ladder_step"] = lad["step"]
        extra["ladder_why"] = lad["why"]
    launch_fn = launch_fn or DH.launch
    # The remote pickup's pin and receipt identify the previous launch, not its successor.
    env = dict(rec.get("env") or {})
    env.pop("RM_PICKED_ACCOUNT", None)
    env.pop("RM_ATTEMPT_ID", None)
    if role:
        import item_packet
        env[item_packet.ROLE_ENV] = role

    def go(session, why):
        x = dict(extra, continue_how="resume" if session else "fresh")
        if why:
            x["continue_fresh_why"] = why
        elif resume_why:
            x["continue_resume_why"] = resume_why
        kw = {"resume_session": session, "projects": projects} if session else {}
        try:
            return launch_fn(rec.get("seat"), p["target"], written(bool(session)), model,
                             rec.get("max_s") or "none", rec.get("budget_usd") or 0.0, now=now,
                             env=env or None, clone=SR.given_clone(rec), extra=x,
                             skip_launch_checks=("continuation of %s: the same work, whose launch checks already ran"
                                                 % unit) if p["target"] == rec.get("item") else None,
                             fresh_brief=lambda why, clone: written(False), **kw)
        except Exception as e:  # noqa: BLE001
            return 1, "%s: %s" % (type(e).__name__, e)
    code, out = go(sid, fresh_why)
    if sid and code and "has no transcript" in str(out):     # it vanished between the look and the launch
        sid, fresh_why = None, "the resume of session %s was refused: %s" % (sid, " ".join(str(out).split()))
        code, out = go(None, fresh_why)
    rec = DH.read_record(unit, root) or rec
    rec.pop("continue_claim", None)
    if code and str(out).startswith("refused: " + DH.GATE):
        return wait_for_account(rec, now, out, root)
    other = DH.started_fresh(out) if sid else None
    if other:           # the launch found the session on another account and started fresh
        sid, fresh_why = None, other
    m = re.match(r"DETACHED (\S+)", out or "")
    if code == 0 and m:
        rec.update(continued_by=m.group(1), continued_at=now)
        DH.write_record(rec, root)
        line = continued_line(unit, rec, p, m.group(1), lad, sid, fresh_why)
        try:
            DH.conductor_line(line, now, log_path, head=HEAD)
        except Exception as e:  # noqa: BLE001
            print("conductor log not written: %s" % e, file=sys.stderr)
        journal({"at": DH.iso(now), "unit": unit, "item": rec["item"], "act": "continued", "new": m.group(1),
                 "target": p["target"]}, root)
        return {"unit": unit, "act": "continued", "new": m.group(1), "why": p.get("why")}
    rec["continue_refused"] = {"at": now, "why": str(out)}
    DH.write_record(rec, root)
    try:
        DH.conductor_line("%s on %s ended with work left but its continuation was REFUSED: %s" % (
            unit, rec["item"], " ".join(str(out).split())), now, log_path, head=HEAD)
    except Exception:  # noqa: BLE001
        pass
    journal({"at": DH.iso(now), "unit": unit, "item": rec["item"], "act": "refused", "why": str(out)}, root)
    return {"unit": unit, "act": "refused", "why": str(out)[:300]}  # cut-ok: terminal display


def account_end_wait(now, plan_dir=None, carried=True):
    """-> why no continuation may start while the account ends (drain_refusal's text), or None. plan_dir: a test's
    folder; then only its notice is read. carried False: the gate of a NEW run, for a run a stop order ended (it is no
    longer live, so a drain holds its carry-on until the switch)."""
    return DH.drain_refusal(now, {"continued_from": "-"} if carried else {},
                            path=os.path.join(plan_dir, "notice.json") if plan_dir else None)


def needs_new_account_gate(p):
    """A stopped or checkpointed run has yielded its slot, so a drain holds its successor."""
    return bool(p.get("stopped") or p.get("note"))


def kick_waiting(now=None, root=None, runner=subprocess.run, plan_dir=None, gates=None):
    """Start the continuations that waited for the account switch, once the plan has headroom (the account plan's
    timed pass calls this after each pass, through the actuator's check). Checkpointed runs and runs ended by a
    writing stop wait for the gate of a new run and for their other gates to open. -> one line."""
    import stop_resume as SR
    now = now or time.time()
    waiting_recs = [r for r in SR.recent_records(root, now) if r.get("continue_waits") and not r.get("continued_by")]
    if not waiting_recs:
        return "left_open: none waits"
    ok, why = SR.headroom(plan_dir, now)
    if not ok or account_end_wait(now, plan_dir):
        return "left_open: %d wait (%s)" % (len(waiting_recs), why)
    said = []
    new_gate, looked = None, False
    for r in waiting_recs:
        r = DH.read_record(r["unit"], root) or r
        q = r.get("continue_plan") or {}
        switch = continuation_switch(r, q.get("target"), gates)
        if switch:
            rs = wait_for_ticket_switch(r, q["target"], now, switch, root)
            said.append("left_open: %s waits (%s)" % (r["unit"], rs["why"]))
            continue
        if needs_new_account_gate(q):
            if not looked:
                new_gate, looked = account_end_wait(now, plan_dir, carried=False), True
            hold = new_gate or gate_why(r, q.get("target"), gates)[1]
            if hold:
                said.append("left_open: %s waits (%s)" % (r["unit"], " ".join(str(hold).split())[:160]))  # cut-ok: terminal display
                continue
        kept = r.pop("continue_waits")
        DH.write_record(r, root)
        line = kick(r, r.get("continue_plan") or {}, runner)
        if not kick_started(line):    # tried again at the next pass
            r["continue_waits"] = kept
            DH.write_record(r, root)
        said.append(line)
    return "; ".join(said)


def kick_argv(rec):
    """The continuation step as its own unit (--no-block): finish runs inside the run's TimeoutStopSec and the return
    step after it gives the clone back, so the launch (which waits for that return) cannot run inside finish."""
    me = os.path.basename(os.path.abspath(__file__))
    env = ["--setenv", "RM_DISPATCHER_STATE=" + rec["state"], "--setenv", "RIMFLOW_SEAT=" + rec["seat"],
           "--setenv", "AGENT_SEAT=" + rec["seat"]]
    for k in ("RM_DETACHED_POOL", "RM_CONDUCTOR_LOG", "RM_RUNS_ROOT", "PATH", "WSL_INTEROP"):
        if os.environ.get(k):
            env += ["--setenv", "%s=%s" % (k, os.environ[k])]
    # the step launches the continuation, whose unit takes the machine's settings from this unit's environment: without
    # them a resumed run on SteveDesktop made its check trees on the work disk, not in RM_TREECHECK_KEPT_ROOT (11.4 GB,
    # 2026-12-10, LIVE_RESTORE_RM_POOL_ROOM)
    env += DH.machine_setenv()
    return ["--user", "--quiet", "--collect", "--no-block",     # control.launch_unit names the unit
            "-p", "RuntimeMaxSec=10800", "-p", "WorkingDirectory=/", *env,  # budget: class=launch
            "--", *DH.stop_resolver(candidates(rec, me), ["run", "--unit", rec["unit"]])]


def candidates(rec, me):
    """Where the step's script may run from: the seat clones first, the run's own clone last (its return deletes it
    while the step waits, and the step imports more modules after that wait)."""
    own = rec.get("clone") and os.path.join(os.path.abspath(rec["clone"]), "")
    c = DH.stop_candidates(rec, me, run_clone_last=True)
    return [x for x in c if not (own and os.path.abspath(x).startswith(own))] + \
        [x for x in c if own and os.path.abspath(x).startswith(own)]


def kick(rec, p, runner=subprocess.run):
    """finish's step: start the continuation unit. -> one line."""
    import control as C     # the one admission point: `pipe off family:left_open_continue` stops every kick
    try:
        r = C.launch_unit(kick_argv(rec), {"family": "left_open_continue", "unit": rec["unit"] + "-continue",
                                           "item": p.get("target"), "reuse_name": True},
                          # budget: danger=a hung launch holds the run's end; longest=1.3s (admission to start of 1057 runs,
                          # budget: control.db)
                          runner=runner, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    except Exception as e:  # noqa: BLE001
        return "continue NOT kicked: %s: %s" % (type(e).__name__, e)
    if getattr(r, "refused", False):
        return "continue refused by control: %s" % r.why
    return "continue kicked %s-continue (%s)" % (rec["unit"], p.get("why")) if r.returncode == 0 else \
        "continue NOT kicked: %s" % ((r.stderr or r.stdout or "").strip())


def kick_started(line):
    """-> True when kick's line says the continuation started; a control refusal or a failure is not a start, even
    when its reason holds the word "kicked"."""
    t = str(line or "")
    return "kicked" in t and not t.startswith(("continue NOT kicked", "continue refused"))


def say_handed_over(rec, p, now):
    """The Conductor's one line for a run that ended its own work: why no run started. -> "" or what went unwritten."""
    journal({"at": DH.iso(now), "unit": rec["unit"], "item": rec["item"], "act": "handed_over", "why": p["why"]})
    note = " ".join(p["handed_over"].split())
    try:
        DH.conductor_line("%s on %s: no continuation started, because %s. Its note: %s" % (
            rec["unit"], rec["item"], p["why"], fulltext.clip(note, 300, "rimflow show %s" % rec["item"])),
            now, head=HEAD)
    except Exception as e:  # noqa: BLE001  the finish goes on; the step line says the log line is missing
        return "; conductor log NOT written (%s: %s)" % (type(e).__name__, e)
    return ""


def at_finish(rec, got, clone, now, runner=subprocess.run, continuer=None, states_reader=None, gates=None):
    """finish's whole step: plan, then alarm or kick. -> (plan, step line). gates: a test's fakes for plan."""
    try:
        lane = lane_tickets_of(rec)
        states = (states_reader or read_states)(clone, lane) if lane else {}
    except Exception as e:  # noqa: BLE001
        return {"act": "none", "why": "lane tickets unreadable: %s" % e}, "continue: lane tickets UNMEASURED (%s)" % e
    try:
        p = plan(rec, got, states, now=now, gates=gates)
    except Exception as e:  # noqa: BLE001
        return {"act": "none", "why": "plan failed: %s" % e}, "continue: plan FAILED (%s: %s)" % (type(e).__name__, e)
    fresh = DH.read_record(rec["unit"]) or rec
    fresh["continue_plan"] = p
    DH.write_record(fresh)          # written before the kick: the continuation step reads it
    if p["act"] == "alarm":
        alarm(fresh, p, now)
        return p, "continue: ALARM %s (%s)" % (ALARM_ID, p["why"])
    if p.get("handed_over"):
        return p, "continue: none (%s)%s" % (p["why"], say_handed_over(rec, p, now))
    if p["act"] == "raise":
        r = raise_first(fresh, p, now)
        return p, "continue: RAISE FIRST, the effort ladder's end (%s; %s)" % (p["why"], r.get("act"))
    if p["act"] != "continue":
        return p, "continue: none (%s)" % p["why"]
    if p.get("switch_hold"):
        held = wait_for_ticket_switch(fresh, p["target"], now, p["switch_hold"], None)
        return p, held["why"]
    return p, (continuer or (lambda r, q: kick(r, q, runner)))(fresh, p)


def plan_again(rec, now=None, gates=None, reader=None):
    """`plan --again`: what plan decides for this finished run now, read-only (no record written, nothing launched).
    -> plan, or act none with why it could not plan."""
    if not rec:
        return {"act": "none", "why": "no record"}
    got = (reader or read_target)(rec.get("item"))
    lane = lane_tickets_of(rec)
    return plan(rec, got, read_states(DH.REPO, lane) if lane else {}, now=now, gates=gates)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="the continuation unit's step (finish starts it)")
    r.add_argument("--unit", required=True)
    s = sub.add_parser("plan", help="read-only: what finish would plan for a finished run, from its record alone")
    s.add_argument("--unit", required=True)
    s.add_argument("--again", action="store_true", help="plan it again now with this code, read-only: the item from "
                   "this clone's ledger, the landing from origin/main; writes no record and launches nothing")
    a = ap.parse_args(argv)
    if a.cmd == "run":
        x = run(a.unit)
    elif a.again:
        x = plan_again(DH.read_record(a.unit))
    else:
        rec = DH.read_record(a.unit) or {}
        x = rec.get("continue_plan") or {"act": "none", "why": "no plan on the record (finish wrote none)"}
    print("%s %s: %s" % (x.get("act"), a.unit, x.get("why")))
    return 0 if x.get("act") in ("continued", "none", "continue", "alarmed", "alarm") else 1


if __name__ == "__main__":
    sys.exit(main())
