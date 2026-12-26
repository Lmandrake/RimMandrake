#!/usr/bin/env python3
"""codex_lane.py: whenever Codex has room, test-proven list tickets go to Codex, and only a passing result lands.

Item RIMMANDRAKE_BUILD_CODEX_LANE_WHEN_CLAUDE_ROOM_IS_SHORT; page design/specs/2026-11-27-codex-lane/boundary.md; tests
selftest_codex_lane.py; settings: the `codex_lane` block of list_dispatch.json. A step of `list_dispatch.py tick`:

    plan()     which tickets the Codex lane takes this tick (pure); the Claude lane does not see them
    execute()  start one Codex work unit per sent ticket (family codex_lane), one Sonnet lander per passing result
    work()     the work unit: the gate, a scratch clone, Codex in it (agent_runner, Dispatch's door), the diff, the check

    python3 src/RimMandrake/rimflow/codex_lane.py room              the Codex share (it decides a send) and the Claude
                                                                    room (said on the rows, decides nothing)
    python3 src/RimMandrake/rimflow/codex_lane.py status            each ticket the lane holds, with its state
    python3 src/RimMandrake/rimflow/codex_lane.py work --job DIR    one Codex work unit (the tick starts it)
    python3 src/RimMandrake/rimflow/codex_lane.py review PATH...    a code review by roles/code_review.md through Codex,
                                                                    judged by one Sonnet run
    exit 0 done; 2 could not look; 4 refused (Codex at its leave line)
"""
import argparse
import contextlib
import fcntl
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import control_settings as CS  # noqa: E402
import game_names  # noqa: E402

ITEM = "RIMMANDRAKE_BUILD_CODEX_LANE_WHEN_CLAUDE_ROOM_IS_SHORT"
FAMILY = "codex_lane"
SHORT, AMPLE, COULD_NOT_LOOK = "SHORT", "AMPLE", "COULD_NOT_LOOK"
# account_plan.decide writes this phrase when no other Claude account can take over from the live one
# (selftest t_room_short_sends_a_proven_ticket_to_codex goes red if account_plan.py stops saying it)
NO_TAKEOVER = "no account can take over"
# account_plan.can_use writes "COULD NOT LOOK: codex reads ESTIMATE (...)" when the meter reading is the only blind part
# (selftest t_a_stale_codex_reading_is_refreshed_when_a_ticket_is_ready goes red if account_plan.py stops saying it)
READING_BLIND = "reads ESTIMATE"
# The lander's model and effort live in the control store: ./pipe model codex-lander (role_models.py). Seeded Sonnet
# (Agent_Policy ladder: a test proves the code, so Sonnet reads and lands it).
LANDER_ROLE = "codex-lander"


def __getattr__(name):
    """`LANDER_MODEL`: the lander's model, read from the control store at each access; never a constant."""
    if name == "LANDER_MODEL":
        import role_models as RM
        return RM.model(LANDER_ROLE)
    raise AttributeError("module %r has no attribute %r" % (__name__, name))
SANDBOX_KEYS = ("RM_MATURATION_DISPATCH_DIR", "RM_DISPATCHER_STATE", "RM_LIST_DISPATCH_DIR")
CODE_REVIEW = os.path.join(HERE, "roles", "code_review.md")
DEFAULT_RX = r"^cmd:.*(selftest_|_accept\.py)"
# a blind review ticket of new machinery (new_machinery_review.file_review writes this check): Codex reads the files by
# roles/code_review.md and a Sonnet judge records the read; a build cannot pass it, since no build writes review records
REVIEW_CHECK = "cmd:python3 src/RimMandrake/rimflow/new_machinery_review.py holds "
# Gemini first (item RIMMANDRAKE_MAKE_THE_TICKET_LANE_SEND_EASIER_CODE_TICKETS_AND; the owner's order of 2026-12-05):
# an easy ticket (its check runs a selftest or an acceptance script) and a fresh read go to Gemini while Gemini's
# leave line (`./acct can-use agy`) and its slots have room; else they take today's route. The control store's switch.
GEMINI_FIRST = "ticket_lane.codex_lane.gemini_first"
# The climb of a stuck job (RIMMANDRAKE_BUILD_CLIMB_FOR_STUCK_CODEX_AND_GEMINI_RUNS): the `climb` key of the codex_lane block of
# list_dispatch.json; `"climb": false` turns it off. Ships on (the user's decision of 2026-12-07: "escalation as one
# consequence of certain failure signatures"). A cfg that cannot be read is off, with its cause on the job.
CLIMB = "codex_lane.climb"
# The live retry count is ticket_lane.gemini_tries (`./pipe settings ticket_lane.gemini_tries`).
# A ticket whose checks still fail after that count hands its findings to the next provider.
# budget: danger=memory failure on Archmagi (27.4 GiB; ENOMEM on 2026-11-29 at load 37-50). The 6 to 12.5 GB "memory
# budget: peak" of the rm-gemini-* journal lines (2026-12-02 to 12-05) is mostly page cache, which MemAvailable counts as
# budget: free: a live Gemini unit sampled each second for 221 s on 2026-12-05 about 9:48 PM PST, across its ./publish,
# budget: held at most 0.70 GiB anon and 0.34 GiB kernel while its file cache reached 6.99 GiB (journal: "9.2G memory
# budget: peak"); a pool clone is 75-93 % page cache (infrastructure/state/facts/clone_memory_peak.md). The clone is already
# budget: slim (make_clone --slim) and the door paces every ./publish check by MemAvailable (treecheck_slots.load_cap),
# budget: so no cheap change was left to make. GEMINI_JOB_GIB is that 1.04 GiB rounded up to 2 for the unsampled part of a
# budget: run; GEMINI_LOW_AVAILABLE_GIB is the lowest MemAvailable measured under load (2026-12-02 5:48 PM PST, about 12
# budget: publishes). 16.3 - 4 x 2 = 8.3 GiB stays over the reserve of 4 GiB (treecheck_slots.MEM_RESERVE_GIB);
# budget: evidence=those readings. Ends no work: a ticket over it takes today's route.
# The Work Desktop worker's own slots (gemini_worker.DEFAULT_SLOTS): its jobs run on its machine and hold none of
# Archmagi's ticket_lane.gemini_max_live. Not a limit that ends work: a ticket over it waits for a slot on either machine.
# The Work Desktop worker's claim records, published in git (gemini_worker.CLAIMS_REL).
DESKTOP_CLAIMS = "infrastructure/state/gemini_worker/claims.jsonl"
# budget: danger=a take left by a worker that died never ends and would hold its ticket from the lane forever (five
# budget: such takes on 2026-12-07, from 2026-12-02 to 2026-12-06); evidence=the worker's session hang guard
# budget: (gemini_worker.WHOLE_SESSION_HANG_S, 24 h) ends every live session first, and the longest of 54 ended takes in
# budget: claims.jsonl to 2026-12-07 ran 140 min; longest=8406s (claims.jsonl, measured 2026-12-07).
DESKTOP_TAKE_LIVE_S = 24 * 60 * 60
# A Stage 3 build ticket of the Maturation Pipeline: maturation_dispatch files it ordered to its provider and sends it
# itself (whole_jobs.place with its build_mod), so the lane leaves it.
MATURATION_BUILD_PREFIX = "RIMMANDRAKE_AUTOBUILD_"
# The lane's reasons for these two holds; list_dispatch.lane_hold gives the same text to the router's plan.
STAGE3_WHY = ("a Stage 3 build: maturation_dispatch sends it past the mod's gates when the mod's stage runs; no ticket "
              "lane starts it")
DESKTOP_TAKE_WHY = "the Work Desktop worker holds it (an open take in %s)" % DESKTOP_CLAIMS
# The item maturation_dispatch.file_and_publish files every one of its own items under (`spawn --from`; its ITEM). The
# Dispatch step files each and launches it itself (a steward, a blind judge, an in-game driver, a repair run): a lane that
# starts one races that launch. On 2026-12-10 the router's plan sent the steward item
# RIMMANDRAKE_ROUTE_UTILITYCREATURES_VISIT_ONE_FAILURES_BACK to Gemini 37 s after its filing, with an empty brief, and the
# Dispatch step's own launch was refused as a fault of form (RIMMANDRAKE_REPAIR_UTILITYCREATURES_FORM_REFUSAL_AT_THE_RUN_FOUR).
DISPATCH_ITEM = "RIMMANDRAKE_WIRE_DISPATCH_TO_LAUNCH_BUILDERS_MODS_SAT_IDLE"
DISPATCH_FILED_WHY = ("filed by the Maturation Pipeline's Dispatch step (maturation_dispatch.file_and_publish), which "
                      "launches it itself; no ticket lane starts it")


def dispatch_owned(iid, it):
    """-> why no ticket lane starts this item because the Maturation Pipeline's Dispatch step files and starts it (a Stage
    3 build: STAGE3_WHY; any other item whose caused_by is DISPATCH_ITEM: DISPATCH_FILED_WHY), else None. it: a lane facts
    dict or a model.Item (None reads as no parent)."""
    if str(iid).startswith(MATURATION_BUILD_PREFIX):
        return STAGE3_WHY
    cb = it.get("caused_by") if isinstance(it, dict) else getattr(it, "caused_by", None)
    return DISPATCH_FILED_WHY if cb == DISPATCH_ITEM else None
GEMINI_JOB_GIB = 2.0
GEMINI_LOW_AVAILABLE_GIB = 16.3
GEMINI_KINDS = ("gemini", "gemini-review")
# graphics keep their route (the owner's order of 2026-12-05: "Shift our codex work to Gemini work, except for graphics
# of course"): art generation and image work. A picture path or word in the ticket's check (never its title: graphics()
# says why). A judge of pictures and the code of the art pipeline make no picture; PROGRAM_RX takes programs out first.
PROGRAM_RX = re.compile(r"\S+\.(?:py|sh)\b")
GRAPHICS_RX = re.compile(r"(?:^|[\s/_.:-])(?:art(?:pipe|_eval|board|_[a-z]+)?|sprites?|textures?|images?|imagegen|"
                         r"pictures?|graphics?|canon_check|prereview)(?=[\s/_.:-]|$)", re.I)
GEMINI_REVIEW_BRIEF = """
You are Gemini, the blind reader of this new machinery. You are not the writing run named above, so do not run its
`independent` command. Read src/RimMandrake/rimflow/roles/code_review.md whole first; it is your brief for each file.
- Nothing significant: `python3 src/RimMandrake/Utils/code_review_status.py mark-clean <path>` for each file.
- A significant finding (measured, or a concrete case: this input, this wrong result): write a test and see it fail, fix,
  see it pass, publish the fix, then `python3 src/RimMandrake/Utils/code_review_status.py flag <path> --why "..."`. Do
  not start `fresh_reader.py read --fix` and start no Claude: the flag ends the review of that file.
- A nit goes on the page's polish.md, never a ticket.
Publish the changed review record shard under `infrastructure/state/code_review/`; the lane closes this item when its
check holds on main.
"""
# Claude for mod builds (item RIMMANDRAKE_ROUTE_LIST_TICKETS_TO_GEMINI_CLAUDE_KEEPS_MOD_BUILDS; the owner's answer of
# 2026-12-05 about 10:30 PM PST, relayed by the Conductor: "First three items, NOT \"let it stop Sunday\""). While this
# control-store switch is on, the ticket lane starts a Claude run on a list ticket only when claude_keeps() names why;
# every other list ticket goes to Gemini first (also one with no test: Gemini writes the check first) or waits. The mod
# pipeline is not this lane and is not touched.
MOD_BUILDS_ONLY = "ticket_lane.claude_for_mod_builds_only"
LEAN_HEAD = "Claude for mod builds:"
LEAN_WAIT = LEAN_HEAD + " waits for Gemini room"
GEMINI_LIST_BRIEF = """
The ticket lane keeps Claude for mod builds (the switch ticket_lane.claude_for_mod_builds_only), so this list ticket
came to you, Gemini, first. Its check may be no test, or it may have no check at all. Work it in this order:
1. Read the ticket whole (`python3 src/RimMandrake/rimflow/cli.py show {item}`) and read it against today's code on
   main (CLAUDE.md, "Old work is filtered before any process takes it").
2. If its outcome already holds on main: close it with that evidence (`python3 src/RimMandrake/rimflow/cli.py close
   {item} --no-code "<what holds>" --evidence "<what you ran and its result>" --seat BENCH --why "<why>" --publish`).
3. If it is stale or wrong: drop it with the reason (`python3 src/RimMandrake/rimflow/cli.py drop {item} --reason
   "<why>" --seat BENCH --why "<why>" --publish`). Do not do the work.
4. Else write the check first: a selftest or an acceptance script that is red now for the ticket's reason. Attach it
   (`python3 src/RimMandrake/rimflow/cli.py effect {item} --check "cmd:python3 <path>" --seat BENCH --why "<why>"
   --publish`). Do the work, see the check green, publish with ./publish and explicit paths, and close the ticket with
   the sha that ./publish printed.
{test1}
{test2}
A fix of code gets one fresh read by a run that did not make it: {reader} That reader is not you.
"""
RECEIPT_RX = re.compile(r"\[consult\] receipt job (\S+)")
# Hang guard (the class of call_deadline_lint.py) for one `systemctl --user is-active` read.
SYSTEMCTL_TIMEOUT_S = 60  # budget: class=call
# budget: danger=a probe that cures nothing (Codex down, or its rollout shape changed) would be sent again on every
# budget: 10-min tick, 144 Codex calls a day that spend his share for no reading; evidence: concrete case, the probe
# budget: raises on any Codex failure (agent_runner.codex_probe). A probe that cures the reading keeps it fresh for the
# budget: meter's stale_h (6 h), so this spacing binds only after a probe that did not cure it; a first stale tick
# budget: probes at once (a stale reading costs at most one tick).
PROBE_SPACING_S = 3600
# Hang guard for the scratch clone and the diff (a git call on a 4 GB tree under load).
GIT_TIMEOUT_S = 1800  # budget: class=call
# budget: danger=a work-end step that never ends holds its job unit, and so its lane slot; evidence=4 of 405 Gemini and Codex
# budget: job units (2026-12-02 twice, 12-05, 12-06) had work-end cut at systemd's default TimeoutStopSec of 90 s while it
# budget: ended a job; longest=584s (a stop step that holds a publish, detached_helper.STOP_S); 6000 s is 10.3 times that
WORK_END_STOP_S = 6000


def _one(s, n):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def lane_cfg(cfg):
    return cfg.get("codex_lane") or {}


def check_rx(cfg):
    return re.compile(lane_cfg(cfg).get("check_regex") or cfg.get("sonnet_if_check_regex") or DEFAULT_RX)


# ---- the readings ---------------------------------------------------------------------------------------------------

def room(notice, now):
    """-> (SHORT | AMPLE | COULD_NOT_LOOK, why) from the account plan's notice. Short: the fleet is stopped, the live
    account is at its line, or no other account can take over from it. A missing, stale or blind notice is could not
    look. The reading is said on the lane's rows and decides no send: his order by card of 2026-12-01 ("For CODEX,
    BURN BABY BURN!") sends whenever Codex has room."""
    import account_plan as AP
    if not isinstance(notice, dict) or not notice:
        return COULD_NOT_LOOK, "COULD NOT LOOK: no notice of the account plan could be read"
    at = AP.stamp(notice.get("at"))
    if at is None:
        return COULD_NOT_LOOK, "COULD NOT LOOK: the notice has no readable time"
    if now - at > AP.NOTICE_FRESH_S:
        return COULD_NOT_LOOK, "COULD NOT LOOK: the notice is %d min old" % ((now - at) // 60)
    if notice.get("could_not_look"):
        return COULD_NOT_LOOK, "COULD NOT LOOK: %s" % _one(notice.get("message") or notice.get("why"), 200)
    why = _one(notice.get("why"), 300)
    if notice.get("state") == "stop":
        return SHORT, "the fleet is stopped: %s" % why
    if notice.get("account_end"):
        return SHORT, "%s is at its line: %s" % (notice.get("account") or "the live account", why)
    if NO_TAKEOVER in str(notice.get("why") or ""):
        return SHORT, "%s is the last account: %s" % (notice.get("account") or "the live account", why)
    return AMPLE, "another account can take over: %s" % why


def read_notice():
    import account_plan as AP
    if os.environ.get("RM_UNDER_SELFTEST") and not os.environ.get("RM_SWITCH_PLAN_DIR"):
        return None     # a test child never reads the live machine's notice
    return AP.read_json(os.path.join(str(AP.notice_dir()), "notice.json"))


def share(adv, label="Codex"):
    """-> (ok, why) from codex_advice.advice() (or gemini_lane.advice(), label "Gemini"): the pool is over its leave
    line (his share of its week). A line that could not be read sends nothing: the lane is a bulk sender, and a blind
    meter could spend his share."""
    st = (adv or {}).get("state")
    if st == "OK":
        return True, adv.get("why") or "%s is over its line" % label
    if st == "LINE":
        return False, "%s is at its leave line: %s" % (label, adv.get("why") or "")
    if st == "STOP":      # a Temporary Stop holds Codex for this kind of job (codex_art_only.py): another provider takes it
        return False, "%s is held for another kind of job: %s" % (label, adv.get("why") or "")
    return False, "COULD NOT LOOK at %s's leave line: %s" % (label, (adv or {}).get("why") or "no advice")


def read_advice(kind=None):
    """codex_advice.advice() for an agent job of `kind` (default: the plain leave line, asked for art, which a Codex stop never holds)."""
    import codex_advice
    return codex_advice.advice(kind=kind or "art", door="agent")


def item_kind(item):
    """-> the kind of Codex job a ticket or job is: `art` for graphics work, else `other` (control.JOB_KINDS). Pure."""
    return "art" if graphics(item) else "other"


def read_item_advice(item):
    """The Codex door's answer for this ticket's kind of job: a Codex stop that spares art only (codex_art_only.py) is
    read here, never in the lane's own leave-line reading (read_advice), which keeps running art jobs thawed."""
    return read_advice(item_kind(item))


def reading_stale():
    """-> True when Codex's weekly reading is an ESTIMATE that one fresh Codex call can cure (agent_runner._stale: the
    last rollout reading is older than the meter's stale_h, or a floor); False otherwise. Codex writes its rate-limit
    reading only in the rollout of a call, so with no call the reading only ages."""
    if os.environ.get("RM_UNDER_SELFTEST"):
        return False        # a test child never reads the live machine's meter
    import agent_runner as AR
    return AR._stale(AR._read_meter())


def probe():
    """The one cheapest Codex call that writes a fresh reading (agent_runner.codex_probe). Raises on any failure."""
    if os.environ.get("RM_UNDER_SELFTEST"):
        raise RuntimeError("a test child sends no Codex call")
    import agent_runner as AR
    AR.codex_probe()


def refresh(cst, now, share_r, fx):
    """-> share_r, read again after one probe when the Codex reading is stale (the advice names READING_BLIND, and the
    meter reads stale), at the first applied tick that sees it, whatever the Claude room reads and whether or not a
    ticket is ready. Items RIMMANDRAKE_REFRESH_CODEX_READING_WHEN_STALE_LANE_SENT_NOTHING_NINE_HOURS (2026-11-30: a
    9.2 h old reading held 36 tickets until one hand gpt_consult call) and RIMMANDRAKE_BURN_CODEX_LANE_FULL_RATE_IT_SAT_
    IDLE_SEVEN_HOURS (2026-12-01: the probe waited for a ready ticket, none was ready, and the reading stayed stale from
    1:54 to 9:40 AM PST; the lane's state held no probe record). A probe is one one-word call; a probe that cured the
    reading keeps it fresh for the meter's stale_h, so an idle lane probes a few times a day. A LINE or an OK answer is
    never probed; nor a blind answer whose meter is not stale (no plan, a broken reader): a call cures neither."""
    if share_r[0] or READING_BLIND not in share_r[1]:
        return share_r
    last = cst.get("probe") or {}
    if isinstance(last.get("at"), (int, float)) and now - last["at"] < PROBE_SPACING_S:
        return share_r
    if not (fx["codex_stale"] if "codex_stale" in fx else reading_stale)():
        return share_r
    try:
        (fx["codex_probe"] if "codex_probe" in fx else probe)()
    except Exception as e:  # noqa: BLE001 - a probe that failed sends nothing; its record says why
        cst["probe"] = {"at": now, "ok": False, "why": "the probe failed: %s: %s" % (type(e).__name__, _one(e, 300))}
        return False, "%s; a fresh reading was asked and the probe failed (%s: %s)" % (
            share_r[1], type(e).__name__, _one(e, 200))
    again = share((fx["codex_advice"] if "codex_advice" in fx else read_advice)())
    cst["probe"] = {"at": now, "ok": True, "why": "after the probe: " + _one(again[1], 300)}
    return again


def unit_alive(unit):
    """-> True (active or activating), False (gone), None (could not look)."""
    try:
        r = subprocess.run(["systemctl", "--user", "is-active", unit], capture_output=True, text=True,
                           timeout=SYSTEMCTL_TIMEOUT_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    word = (r.stdout or "").strip()
    if word in ("active", "activating", "reloading", "deactivating"):
        return True
    if word in ("inactive", "failed", "unknown"):
        return False
    return None


# ---- which tickets (pure) -------------------------------------------------------------------------------------------

def parked(it, now):
    """-> why the ticket of tick facts `it` is parked, else None: start_check.check_facts, the one answer of every
    launcher (design/specs/2026-11-30-one-start-check/boundary.md). A private reading of only `blocked` sent two tickets
    blocked on an open item to Codex on 2026-11-30 (RIMMANDRAKE_FILE_TICKET_WITH_ITS_BLOCK_LANE_TOOK_THREE_EARLY)."""
    import start_check as SC
    p = SC.check_facts(it, now, starter="codex")     # an order to Codex is this lane's; an order elsewhere parks it
    return None if p is None else "parked: %s" % p.why


def ordered_here(it):
    """-> True when the ticket of tick facts `it` is ordered to Codex: no Claude starter takes it, so this lane holds it
    out of the Claude lane until the ledger order changes."""
    return str((it or {}).get("provider") or "").strip().lower() == "codex"


def mod_item(it):
    from list_home import is_art_work

    return bool((it.get("mod_work") or {}).get("mod") or it.get("mod") or
                (str(it.get("home") or "").startswith("mod:") and not is_art_work(it)))


def unfinished_check(it, rx):
    """Recognize missing test form without running a mod pipeline's check in Workshop."""
    effect = it.get("effect")
    verdict = it.get("verdict")
    needs_test = effect and not rx.search(effect) and (verdict == "fails" or (verdict is None and mod_item(it)))
    return (ordered_here(it) and kind_of(it) == "build" and
            (not effect or needs_test))


def repair_route(it, rec, now):
    """Choose the check-first route or name the next step for the Claude lane. None leaves the current gate in force."""
    from fresh_reader import is_reader

    mw = it.get("mod_work") or {}
    if (mw.get("unreadable") or it.get("held") or it.get("off") or it.get("off_unreadable") or
            it.get("claimed") or parked(it, now)):
        return None
    if is_reader(it):
        return "its check reads review records; use the fresh-reader brief"
    if rec.get("check_first") and rec.get("state") in ("whole_returned", "failed", "stopped"):
        return "the check-first attempt ended with the work still open; complete its check and verify the outcome"
    if mod_item(it):
        return "it belongs to a mod pipeline; write or repair its check in that pipeline"
    if (it.get("needs") or "offline") != "offline":
        return "it needs %s work; write or repair its check through that route" % it["needs"]
    if it.get("judge") or it.get("route"):
        return "it has a recorded judge or Shape route; continue there and repair its check"
    return "check_first"


def eligible(it, rx, now):
    """-> (ok, why): a ticket of `list_home.py offer` (not parked, not one mod's work) whose outcome check fails now and
    runs a selftest or an acceptance script, and that only needs offline work."""
    import fresh_reader as FR

    if it.get("kind_bundle") and not ordered_here(it):
        return False, "the Workshop Pipeline packs these tickets by kind"
    if mod_item(it) or (it.get("mod_work") or {}).get("unreadable"):
        return False, "one mod's work, or its mod reading could not be made: it waits for that mod's pipeline"
    if FR.is_reader(it):
        return False, "its check reads review records; the Claude lane supplies the fresh-reader brief"
    if it.get("held"):
        return False, it["held"]
    if kind_of(it) != "review" and not rx.search(str(it.get("effect") or "")):
        return False, "its check runs no selftest or acceptance script"
    if it.get("verdict") != "fails":
        return False, "its check does not fail now"
    if it.get("off_unreadable") or (it.get("off") and not review_pause(it)):
        return False, "switched off"
    why = parked(it, now)
    if why:
        return False, why
    if it.get("claimed"):
        return False, "claimed: %s" % it["claimed"]
    if it.get("judge") or it.get("shape_due") or it.get("route"):
        return False, "a judge or a Shape route is its next step"
    if (it.get("needs") or "offline") != "offline":
        return False, "it needs %s, not only offline work" % it["needs"]
    return True, "its check fails and runs a test"


OUTSIDE_READ_PREFIX = "RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_"


def review_read(iid, it):
    """-> True for a ticket whose work is a read of work already made: a blind review of new machinery (kind_of), a
    fresh reader ticket (fresh_reader.is_reader) or an outside-review read (outside_review_lander.TICKET_PREFIX)."""
    from fresh_reader import is_reader

    it = it or {}
    return (kind_of(it) == "review" or is_reader(it) or str(iid).startswith(OUTSIDE_READ_PREFIX)
            or str(it.get("title") or "").startswith("Read outside-review branch"))


def placement_rank(iid, it):
    """-> the order in which one tick places tickets on the lane's slots: 0 a build or a fix, 1 a review read; tickets
    of one rank keep the facts' order. The rule: a fix or a build comes before a review read."""
    return 1 if review_read(iid, it) else 0


def kind_of(it):
    """-> "review" for a blind review ticket of new machinery (its title and its `new_machinery_review.py holds`
    check), else "build"."""
    import new_machinery_review as NMR
    eff = str((it or {}).get("effect") or "")
    return "review" if NMR.is_review(it or {}) and eff.startswith(REVIEW_CHECK) else "build"


def review_pause(it):
    """-> the code review pause's text when it alone switches off this review ticket, else None. His card of 2026-11-29
    ('Pause until the reset') holds reviews so that the Claude account lasts: the Codex read spends no Claude and goes;
    the Sonnet judge, which does, waits until the pause lifts (plan(): codex_built). Item
    RIMMANDRAKE_BURN_CODEX_LANE_FULL_RATE_IT_SAT_IDLE_SEVEN_HOURS."""
    import list_dispatch as LD
    off = str((it or {}).get("off") or "")
    return off if off.startswith(LD.PAUSE_PREFIX) and kind_of(it) == "review" else None


def review_paths(effect):
    """-> the paths that a `new_machinery_review.py holds` check names."""
    try:
        words = shlex.split(str(effect or "")[4:])
    except ValueError:
        return []
    return words[words.index("holds") + 1:] if "holds" in words else []


def result_of(job):
    try:
        with open(os.path.join(job, "result.json"), encoding="utf-8") as f:
            r = json.load(f)
        return r if isinstance(r, dict) else None
    except (OSError, ValueError, TypeError):
        return None


def saved_status():
    """The structured reading printed by status."""
    import list_dispatch as LD
    lane = LD.saved_status("state.json").get("codex_lane") or {}
    if not isinstance(lane, dict) or not isinstance(lane.get("items", {}), dict):
        raise ValueError("the dispatcher state has an invalid Codex lane")
    return lane


def claim_refusal(iid, state=None):
    """A live send or a held result owns this item through the next lane step."""
    if state is None:
        try:
            state = saved_status()
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as exc:
            return "COULD NOT LOOK: the Codex claim for %s: %s" % (iid, exc)
    rec = (state.get("items") or {}).get(iid) or {}
    if rec.get("state") in ("queued", "sent", "built", "unknown"):
        return "%s holds %s (%s)" % (rec.get("unit") or "the Codex lane", iid, rec["state"])
    return None


def _maybe_mark_route_down(machine, provider, account, why, *, canary=None, state=None, outcome=None,
                           refused=False, quota_refusal=False, control_db=None, now=None, alarm_fn=None):
    """If `why`/`canary` is a route failure (never a work failure), mark the route down once in control.db."""
    import control as C
    import probe_result as PR

    prov_key = str(provider or "codex").strip().lower()
    if prov_key not in ("agy", "gemini", "codex", "claude"):
        return PR.empty()
    harness = C.normalize_harness(prov_key)
    kind, cause = C.classify_route_failure(why, harness=harness, canary=canary, state=state,
                                           outcome=outcome, refused=refused, quota_refusal=quota_refusal)
    if not kind:
        return PR.empty()
    try:
        r = C.mark_route_down(machine or "Archmagi", harness, account or ("agy" if harness == "agy" else harness),
                              cause, reason_kind=kind, p=control_db, now=now, alarm_fn=alarm_fn)
        return PR.value(bool(r.get("marked")))
    except Exception as exc:  # noqa: BLE001 - never crash the lane on a mark write failure
        return PR.could_not_look("mark_route_down failed: %s: %s" % (type(exc).__name__, exc))


def _gemini_tries():
    return CS.setting("ticket_lane.gemini_tries")


def plan(cfg, cst, facts, now, room_r, share_r, account, alive, gemini=None, lean=False):
    """Plan sends, landings, and provider returns. Edits only the lane state passed in. gemini: gemini_room()'s reading
    when the Gemini-first switch is on (None: today's routes); an easy ticket goes to Gemini before Codex while it
    reads ok and its slots have room. lean: the switch MOD_BUILDS_ONLY is on: every other list ticket that Gemini can
    take (gemini_list_fit) goes to Gemini with the check-first brief while it has room, else out["lean_waits"] says
    why it waits (list_dispatch._decide holds its Claude run)."""
    c = lane_cfg(cfg)
    out = {"take": [], "send": [], "land": [], "free": [], "rows": [], "check_first": set(), "return_to_claude": [],
           "gemini_handoff": [], "gemini_passed": {}, "list_first": set(), "lean_waits": {}, "journal_ends": []}
    if not c.get("enabled") and not cst.get("items"):
        return out
    recs = cst.setdefault("items", {})
    items = facts.get("items") or {}
    max_live = {"build": int(c.get("max_live", 2)), "review": int(c.get("max_live_reviews", 2))}
    out["kinds"] = {}
    max_voids = int(c.get("max_voids_per_item", 2))
    # the ticket lane's own machine gate (list_dispatch.machine_load): over the line the lane starts no unit and no
    # lander. RIMMANDRAKE_PACE_PUBLISH_CHECKS_BY_MACHINE_LOAD_READ_37: Archmagi at load 37 on 14 cores, 2026-11-30, with
    # Codex units and landers started past the gate that holds the Claude lane
    import list_dispatch as LD
    over, owhy, ocnl = LD.machine_load(cfg, facts.get("load"), facts.get("cores"))
    claude_hold = LD.claude_pause_reason(cfg)
    rx = check_rx(cfg)
    from fresh_reader import is_reader

    def needs_route(item, rec):
        return ordered_here(item) and (unfinished_check(item, rx) or
                (item.get("verdict") == "fails" and (is_reader(item) or rec.get("check_first"))))

    def row(iid, decision, why):
        out["rows"].append(dict({"item": iid, "decision": decision, "why": why},
                                **({"load_could_not_look": ocnl} if ocnl else {})))

    live = {"build": 0, "review": 0}
    landers_placed = {}
    out["landing_hosts"] = {}
    out["send_hosts"] = {}
    codex_placed = {}      # {machine: Codex jobs this tick placed there}: codex_host.place counts them as load
    for iid in sorted(recs):
        r = recs[iid]
        if r.get("state") == "queued":
            out["take"].append(iid)
            row(iid, "queued", r.get("why"))
            continue
        if r.get("state") == "unknown":
            out["take"].append(iid)
            row(iid, "unknown", r.get("unknown_why") or r.get("admission_why")
                or "run %s gives no sign of life; claim stays" % (r.get("unit") or iid))
            continue
        if r.get("state") == "sent" and r.get("request"):
            out["take"].append(iid)
            row(iid, r["request"]["provider"] + "_live", r.get("admission_why") or r.get("why"))
            continue
        if r.get("state") == "sent":
            res = r.get("remote_result") if r.get("host") else result_of(r.get("job") or "")
            if res and res.get("state") in ("built", "failed", "void", "whole_returned"):
                r.update(state=res["state"], why=res.get("why"), at=now)
                if r.get("kind") in GEMINI_KINDS and res["state"] == "whole_returned" and (
                        res.get("outcome") == "fails" or (r.get("list_first") and "outcome" not in res)):
                    # a Gemini try whose check read fails on the published result: ticket_lane.gemini_tries of them hand the
                    # ticket to an Opus run (gemini_fit, gemini_handoff). A check that could not look spends no try.
                    # A list ticket's try with no check to read (MOD_BUILDS_ONLY: Gemini was to write it) counts too:
                    # a ticket that its try closed or gave a holding check leaves the lane by its own check
                    r["gemini_failed"] = int(r.get("gemini_failed") or 0) + 1
                    r["gemini_jobs"] = list(r.get("gemini_jobs") or []) + [r.get("job")]
                if str(r.get("kind") or "").startswith("gemini"):
                    import gemini_lane as GL

                    pool = res.get("account") or GL.pool_of(res.get("model"))
                    quotas = cst.setdefault("agy_quota", {})
                    if res.get("quota_refusal"):
                        msg = res.get("why") or "provider quota refused"
                        quotas[pool] = msg
                        if pool == GL.POOL:
                            cst["gemini_quota"] = msg
                    elif res["state"] == "whole_returned":
                        quotas.pop(pool, None)
                        if pool == GL.POOL:
                            cst.pop("gemini_quota", None)
                if res["state"] == "void":
                    # a refusal at his leave line is no system failure: it spends no try and is no strike
                    r["voids"] = int(r.get("voids") or 0) + (0 if res.get("refused") else 1)
                    if r.get("check_first") and res.get("refused"):
                        r["state"] = "void_seen"
                if r.get("host"):
                    out["journal_ends"].append({
                        "job": iid, "unit": r.get("unit") or r.get("attempt"), "kind": r.get("kind") or "build",
                        "machine": r.get("host"), "provider": res.get("provider") or ("gemini" if str(r.get("kind") or "").startswith("gemini") else "codex"),
                        "model": res.get("model"), "account": res.get("account"), "state": res["state"],
                        "why": res.get("why"), "more": res, "job_dir": r.get("job"),
                        "climb": r.get("climb") or r.get("routes_tried"), "now": now,
                    })
            elif sent_alive(r, alive) is False:
                # a host that refused before pickup ran nothing: a system failure spends no try, and a whole item
                # goes back to the send queue, never to whole_returned
                refused = r.get("remote_refused")
                r.update(state="void", at=now, why=("the host refused before pickup: %s" % refused) if refused
                         else "its unit %s is gone with no result" % r.get("unit"),
                         voids=int(r.get("voids") or 0) + (0 if refused else 1))
                out["journal_ends"].append({
                    "job": iid, "unit": r.get("unit") or r.get("attempt"), "kind": r.get("kind") or "build",
                    "machine": r.get("host") or "Archmagi",
                    "provider": "gemini" if str(r.get("kind") or "").startswith("gemini") else "codex",
                    "state": "void", "why": r.get("why"), "job_dir": r.get("job"),
                    "climb": r.get("climb") or r.get("routes_tried"), "now": now,
                })
                if not r.get("whole"):
                    out["free"].append(r.get("job"))    # a killed split worker did not free its clone
            else:
                k = r.get("kind") or "build"
                live[k] = live.get(k, 0) + 1
                out["take"].append(iid)
                label = "Gemini" if k.startswith("gemini") else "Codex"
                why = r.get("admission_why")
                row(iid, label.lower() + "_live", why or
                    "%s works it in its unit %s" % (label, r.get("unit") or "awaiting host receipt"))
                continue
        if r.get("whole") and r.get("state") == "void" and not r.get("remote_refused"):
            r["state"] = "whole_returned"
            row(iid, "codex_returned", r.get("why"))
            continue
        if r.get("state") in ("void", "void_seen") and int(r.get("voids") or 0) >= max_voids:
            r["state"] = "stopped"      # two system failures in a row: the Claude lane takes it; the record says why
            if not (iid in items and ordered_here(items[iid])):
                row(iid, "codex_stopped", "%d Codex tries in a row ended with no result, the last: %s; the Claude lane "
                    "takes it" % (r["voids"], _one(r.get("why"), 200)))
                continue
        if r.get("state") == "stopped" and iid in items and ordered_here(items[iid]):
            if needs_route(items[iid], r):
                continue
            out["take"].append(iid)     # his order is Codex: it never falls to Claude; it waits, and its row says why
            row(iid, "codex_order_waits", "%d Codex tries in a row ended with no result, the last: %s; it is ordered to "
                "Codex, so no Claude run takes it: it waits for a hand to send it again, or for its order to change "
                "(`rimflow provider %s --to claude`)" % (int(r.get("voids") or 0), _one(r.get("why"), 200), iid))
            continue
        if r.get("state") == "void" and iid in items:
            out["take"].append(iid)       # a void try is sent again by a later tick, not by Claude in the same one
            row(iid, "codex_void", "its Codex try ended with no result (%s); no try is spent" % _one(r.get("why"), 200))
            r["state"] = "void_seen"
            continue
        if r.get("state") == "built" and iid not in items:
            r.update(state="gone", why="the ticket is no longer open with a failing check: no lander", at=now)
            continue
        if r.get("state") == "built":
            out["take"].append(iid)
            pw = parked(items[iid], now)
            rp = review_pause(items[iid])
            host, host_why = None, None
            if not claude_hold and (over or not account[0]) and r.get("kind") != "review":
                host, host_why = LD.host_first(cfg, facts.get("hosts"), landers_placed, items[iid])
            if pw:          # a block or a wait that came after the send: the result waits, built, for the ticket
                row(iid, "codex_parked", "Codex's result passes its check; no lander while the ticket is %s" % pw)
            elif items[iid].get("held"):
                row(iid, "codex_parked", "the lander waits: %s" % items[iid]["held"])
            elif facts.get("paused") or items[iid].get("off_unreadable") or (items[iid].get("off") and not rp):
                why = facts.get("paused") or items[iid].get("off_unreadable") or items[iid]["off"]
                row(iid, "codex_parked", "the lander waits for the ticket switch: %s" % why)
            elif rp:        # his code review pause holds the Claude judge; Codex's read waits, built
                row(iid, "codex_built", "Codex read the files; the Sonnet judge waits for the code review pause "
                    "to lift: %s" % _one(rp, 200))
            elif claude_hold:
                row(iid, "codex_built", "The Sonnet lander waits. %s" % claude_hold)
            elif host:
                landers_placed[host] = landers_placed.get(host, 0) + 1
                out["landing_hosts"][iid] = host
                out["land"].append(iid)
                row(iid, "codex_land", "Codex's patch gets one Sonnet lander on %s" % game_names.show_machine(host))
            elif over:
                row(iid, "codex_built", "Codex's result passes its check; the lander waits: %s" % (host_why or owhy))
            elif account[0]:
                out["land"].append(iid)
                row(iid, "codex_land", "Codex's result passes its check: one Sonnet lander reads and lands it")
            else:
                row(iid, "codex_built", "Codex's result passes its check; the lander waits for the account gate: %s"
                    % _one(account[1], 200))
    if gemini is not None:      # the Gemini units live after this tick's results: each one holds a slot of its machine
        from gemini_lane import WORK_DESKTOP

        gemini["live"], gemini["desktop_live"] = gemini_slots_held(recs, gemini.get("desktop_landed") or {})

    def gemini_place(iid, it):
        """-> (None, None): Archmagi takes it; (WORK_DESKTOP, None): the Work Desktop takes it; (None, why): neither
        machine has room. Archmagi first; the Work Desktop when Archmagi has no room (RIMMANDRAKE_FIND_WHY_ROUTER_SENDS_
        WORK_DESKTOP_NOTHING: 19 tickets waited on Archmagi's load line while the Work Desktop advertised room)."""
        from gemini_lane import WORK_DESKTOP

        if gemini.get("ok") and gemini["live"] < gemini["max_live"]:
            gemini["live"] += 1
            return None, None
        local = _one(gemini.get("why"), 160) if not gemini.get("ok") else "its %d slots are full" % gemini["max_live"]
        desk = (desktop_refuses(iid, it) or (_one(gemini.get("desktop_why"), 160) if not gemini.get("desktop_ok") else
                "its %d slots are full" % gemini.get("desktop_max", 0)
                if gemini.get("desktop_live", 0) >= gemini.get("desktop_max", 0) else None))
        if desk is None:
            gemini["desktop_live"] = gemini.get("desktop_live", 0) + 1
            out["send_hosts"][iid] = WORK_DESKTOP
            return WORK_DESKTOP, None
        return None, local if desk == local else "Archmagi: %s; %s: %s" % (local, WORK_DESKTOP, desk)

    def gemini_slots(host):
        if host:
            return " on the %s (%d of %d of its slots live before it)" % (
                host, gemini["desktop_live"] - 1, gemini["desktop_max"])
        return " (%d of %d Gemini slots live before it)" % (gemini["live"] - 1, gemini["max_live"])
    # Codex's own room decides a send; the Claude room is said and decides nothing (his order by card, 2026-12-01
    # about 9:24 AM PST: "For CODEX, BURN BABY BURN! We should have been using it harder.")
    if not c.get("enabled") or facts.get("paused"):
        return out
    cst["last"] = {"at": now, "sends": share_r[0],
                   "why": "%s; %s" % (room_r[1], share_r[1]) if share_r[0] else share_r[1]}
    runs = facts.get("runs")
    # a build or a fix first, then a review read: a read never takes the last free slot while a fix waits in the same
    # tick (2026-12-08: four outside-review reads held Archmagi's Gemini slots)
    for iid, it in sorted(items.items(), key=lambda kv: placement_rank(kv[0], kv[1])):
        if iid in out["take"]:
            continue
        # a live bundle's member or a live run's item is that run's work, and runs that could not be read may hold it:
        # the Claude lane says which (in_bundle, live, blind). RIMMANDRAKE_KEEP_CODEX_LANE_OFF_LIVE_BUNDLE_MEMBERS: four
        # members of a live bundle went to Codex on 2026-11-27 and two builds of each met on the same files.
        run = (runs or {}).get(iid) or {}
        if runs is None or run.get("bundle") or run.get("live"):
            continue
        # the Work Desktop worker has an open take on it (claims.jsonl): that machine works it, no run starts here
        # (2026-12-07: one ticket ran on both machines, sent here at 00:57 PST and taken there at 01:16)
        if gemini is not None and iid in (gemini.get("desktop_takes") or ()):
            out["take"].append(iid)
            row(iid, "gemini_waits", DESKTOP_TAKE_WHY)
            continue
        if iid in (facts.get("bundle_recovery_items") or ()):
            continue
        if dispatch_owned(iid, it) and not recs.get(iid):
            continue        # the Dispatch step's own item (a Stage 3 build, a steward, ...): the lane starts none, ordered or not
        if facts.get("router_routes") is not None:
            continue        # router.binds: the plan gives each ready ticket its route (list_dispatch.router_check)
        # The provider order otherwise masks the ticket's own park in the Claude starter's reading.
        if ordered_here(it) and it.get("verdict") != "holds" and (why := parked(it, now)):
            out["take"].append(iid)
            row(iid, "codex_parked", why)
            continue
        r = recs.get(iid) or {}
        kind = kind_of(it)
        repair = None
        if needs_route(it, r) and r.get("state") != "landing":
            repair = repair_route(it, r, now)
            if repair is None:
                continue
            if repair != "check_first":
                out["take"].append(iid)
                out["return_to_claude"].append(iid)
                row(iid, "codex_return_to_claude", "Codex lane returns this ticket to Claude: " + repair)
                continue
        handed_back = gemini is not None and iid in (gemini.get("desktop_handed_back") or ())
        if (gemini is not None and not repair and (not gemini.get("desktop_ok") or handed_back)
                and ordered_gemini_with_check(it) and gemini_order_fit(iid, it, r, now, with_check=True)):
            # ordered to Gemini WITH a check: only the Work Desktop worker's marked-ticket pass takes it, and that
            # machine cannot take a whole job now (stale, refused or marked down), so Archmagi's own Gemini does
            # (2026-12-07: five such tickets waited while Archmagi held 0 of 4 slots). An open take there is skipped
            # above, so no second worker starts. A ticket that the Work Desktop handed back (its last end in
            # claims.jsonl) goes to Archmagi the same way (2026-12-08: the router fix waited from 4:42 AM PST after
            # the worker handed it back, "asks for the account plan").
            out["take"].append(iid)
            desk_no = ("the Work Desktop handed it back" if handed_back and gemini.get("desktop_ok") else
                       "the Work Desktop takes none now (%s)" % _one(gemini.get("desktop_why"), 160))
            if not gemini.get("ok") or gemini["live"] >= gemini["max_live"]:
                local = (_one(gemini.get("why"), 160) if not gemini.get("ok")
                         else "its %d slots are full" % gemini["max_live"])
                row(iid, "gemini_waits", "it is ordered to Gemini; %s and Archmagi waits for Gemini room (%s)"
                    % (desk_no, local))
                continue
            gemini["live"] += 1
            out["send"].append(iid)
            out["kinds"][iid] = "gemini"
            row(iid, "gemini_send", "ordered to Gemini, and %s: Archmagi's Gemini builds it; the lane lands it only "
                "when its check holds on the published result (%s)%s"
                % (desk_no, _one(gemini.get("why"), 100), gemini_slots(None)))
            continue
        if gemini is not None and not repair and gemini_order_fit(iid, it, r, now):
            # ordered to Gemini with no outcome check: the Work Desktop worker's marked-ticket pass hands such a ticket
            # back ("no outcome check on marked ticket"), so a whole Gemini job takes it and writes its check first
            host, wait = gemini_place(iid, it)
            out["take"].append(iid)
            if wait:
                row(iid, "gemini_waits", "it is ordered to Gemini and has no check: it waits for Gemini room (%s)"
                    % _one(wait, 300))
                continue
            out["send"].append(iid)
            out["kinds"][iid] = "gemini"
            out["list_first"].add(iid)
            row(iid, "gemini_send", "ordered to Gemini, with no check: a whole Gemini job reads it against today's code "
                "and closes, drops, or writes its check first (%s)%s" % (_one(gemini.get("why"), 160), gemini_slots(host)))
            continue
        if gemini is not None and not repair and gemini_fit(it, r, kind, rx, now):
            host, wait = gemini_place(iid, it)
            if not wait:
                out["take"].append(iid)
                out["send"].append(iid)
                out["kinds"][iid] = "gemini-review" if kind == "review" else "gemini"
                row(iid, "gemini_send", "Gemini first: %s (%s)%s; the lane lands it only when its check holds on the "
                    "published result"
                    % ("Gemini reads the new machinery by roles/code_review.md" if kind == "review" else
                       "its check runs a test, so Gemini builds it", _one(gemini.get("why"), 160), gemini_slots(host)))
                continue
            out["gemini_passed"][iid] = _one(wait, 300)
        elif lean and not repair and gemini_list_fit(iid, it, r, now):
            # MOD_BUILDS_ONLY: a list ticket with no test goes to Gemini as a whole job that writes its check first;
            # with no Gemini room it waits (lean_waits), and the Claude lane says why on its row
            host, wait = gemini_place(iid, it) if gemini is not None else (None, None)
            if gemini is not None and not wait:
                out["take"].append(iid)
                out["send"].append(iid)
                out["kinds"][iid] = "gemini"
                out["list_first"].add(iid)
                row(iid, "gemini_send", "%s Gemini first, also with no test: Gemini reads it against today's code and "
                    "closes, drops, or writes its check first (%s)%s"
                    % (LEAN_HEAD, _one(gemini.get("why"), 160), gemini_slots(host)))
                continue
            out["lean_waits"][iid] = ("the Gemini-first rule is off (%s)" % _one(cst.get("gemini_first", {}).get(
                "why") or "the lane has no Gemini", 200) if gemini is None else _one(wait, 300))
        if (gemini is not None and int(r.get("gemini_failed") or 0) >= _gemini_tries() and not r.get("handoff_noted")
                and not ordered_here(it) and kind == "build" and (
                    it.get("verdict") == "fails" or (r.get("list_first") and it.get("verdict") != "holds"))):
            out["gemini_handoff"].append(iid)
        if not share_r[0]:
            if ordered_here(it):
                out["take"].append(iid)
                row(iid, "codex_waits" if repair else "codex_order_waits", share_r[1])
            continue
        # one try: failed, stopped and landing are final here; the Claude lane or the lander carries it. A review
        # ticket whose one try went by the build route (failed: no build writes review records) gets its review try.
        # A review whose Gemini tries returned with its check unheld takes its route of before: Codex's review.
        if not repair and r.get("state") not in (None, "void_seen") and not (
                kind == "review" and r.get("state") == "failed" and r.get("kind") != "review") and not (
                kind == "review" and r.get("state") == "whole_returned" and r.get("kind") == "gemini-review"):
            if r.get("state") == "failed" and ordered_here(it):
                out["take"].append(iid)
                row(iid, "codex_order_waits", "the Codex try failed: %s. The ticket is still ordered to Codex"
                    % (_one(r.get("why"), 200) or "no reason recorded"))
            continue
        ok, why = (True, "") if repair else eligible(it, rx, now)
        if not ok:
            if ordered_here(it):    # ordered to Codex: no Claude run takes it; the row says what Codex lacks to take it
                out["take"].append(iid)
                row(iid, "codex_order_waits", "it is ordered to Codex, and the Codex lane cannot send it: %s" % why)
            continue
        from work_router import workshop_host

        host, placement = workshop_host("codex", cfg, facts, it, codex_placed) if kind == "build" else (None, "")
        # Older configurations keep waiting. The shipped router allows compatible
        # Codex-first work to use Claude when its preferred provider cannot take it.
        may_fallback = c.get("whole_first") and not ordered_here(it) and not picture_product(it)
        if over and not host:
            if not may_fallback:
                out["take"].append(iid)
                row(iid, "codex_waits", "Codex has room; it waits: %s; %s" % (owhy, placement))
            continue
        if live[kind] >= max_live[kind]:
            if not may_fallback:
                out["take"].append(iid)
                row(iid, "codex_waits", "Codex has room; it waits for a Codex %s slot (%d of %d live)"
                    % (kind, live[kind], max_live[kind]))
            continue
        out["take"].append(iid)
        if host:
            out["send_hosts"][iid] = host
        codex_placed[host or "Archmagi"] = codex_placed.get(host or "Archmagi", 0) + 1     # codex_host.place counts it
        live[kind] += 1
        out["send"].append(iid)
        out["kinds"][iid] = kind
        if repair:
            out["check_first"].add(iid)
            row(iid, "codex_send", "Codex takes the whole item to write its check first"
                + (" on %s: %s" % (game_names.show_machine(host), placement) if host else ""))
            continue
        row(iid, "codex_send", "Codex has room (%s); Claude room: %s: Codex %s; %s"
            % (_one(share_r[1], 100), _one(room_r[1], 100),
               "builds it" if kind == "build" else "reviews its files by roles/code_review.md",
               ("on %s: %s" % (game_names.show_machine(host), placement) if host else "its check decides")
               if kind == "build" else "one Sonnet judge records the read"))
    for r_ in out["rows"]:      # an easy ticket that Gemini could not take says why on the row of its route
        if r_["item"] in out["gemini_passed"]:
            r_["why"] = "Gemini cannot take it now (%s); %s" % (out["gemini_passed"][r_["item"]], r_["why"])
    return out


def graphics(item):
    """-> True for graphics work, which keeps its route and never goes to Gemini first and is reserved to Codex: a picture
    product or an image-generation title (picture_product), the art group (list_home.is_art_work), an art home
    (game:art-*), or a picture path or word in its check. A ticket whose title or id asks for a judgement and for no
    picture (codex_art_only.judging), or whose check names only a program of the art pipeline (a .py file), makes no
    picture: it is not graphics (his order of 2026-12-22, S20261222T175228Z-733c: "PleasE ONLY use Codex for art, ok?").
    A word in the TITLE is not enough: the title of a
    control-store ticket that names the key `art_eval.regen_rounds_before_escalate` or the role "art image call" made
    the router refuse it for ever (2026-12-10: two tickets ordered to Claude waited 2 hours, reservation graphics ->
    codex). The danger a title word would guard, a picture made by a provider the owner did not reserve it to, is
    guarded by picture_product (title verbs that draw) and by the ticket's home and group."""
    from list_home import is_art_work

    from codex_art_only import judging

    it = item or {}
    if judging(it.get("title")) or judging(it.get("item") or it.get("id")):
        return False
    return bool(picture_product(it) or is_art_work(it) or str(it.get("home") or "").startswith("game:art")
                or GRAPHICS_RX.search(PROGRAM_RX.sub(" ", str(it.get("effect") or ""))))


def picture_product(item):
    """A positive product marker or an image-generation title blocks Claude fallback."""
    product = str(item.get("product") or "").strip().lower()
    if product in ("image", "picture", "sprite", "sprite sheet"):
        return True
    text = str(item.get("title") or "")
    return bool(re.search(r"\b(?:imagegen|(?:draw|redraw|paint|render|generate|create|produce)"
                          r" (?:an? |the )?(?:sprites?|pictures?|images?))\b", text, re.I))


# A Work Desktop send whose job folder is not on origin/main this long after the send never reached the worker's queue.
# budget: danger=a send still on its way is voided and sent twice; evidence=the send publishes its folder before it
# budget: records `sent` (gemini_lane.desktop_send), so the folder is on origin/main within one publish; two sends of
# budget: 2026-12-07 whose folder never landed held Work Desktop slots for 25 h; longest=one ./publish (LD.LAUNCH_TIMEOUT_S).
DESKTOP_NO_FOLDER_S = 30 * 60
# Longest measured gap between consecutive active Work Desktop worker passes (STATUS.md / advertise commits in git
# history: 8841 s = 147.3 min, 2026-12-07 23:35:45 PST to 2026-12-08 02:03:06 PST while a whole job ran; on 2026-12-08
# daytime: 4860 s = 81 min, 09:07 to 10:28 PST; morning advertise commits 10:30..12:00 PST were 15 to 36 min apart).
# budget: danger=if the Work Desktop worker stops making passes altogether, waiting forever for a pass later than the
# budget: send hides a dead worker, while ringing before a pass goes by (2026-12-08: alarm rang 8 min after send while
# budget: last pass was 11:59 AM before the 12:13 PM send) wakes the Conductor prematurely.
# budget: evidence=git log of infrastructure/agents/gemini_worker/{STATUS.md,whole_job_room.json} measured 2026-12-09;
# budget: longest=8841s; 10 times that is 88410 s (~24.6 h). Ends no work: only paces the unknown_run alarm.
DESKTOP_NO_PASS_ALARM_S = 10 * 8841


def desktop_awaiting_pass(rec, now):
    """-> True when a Work Desktop job has no receipt on origin/main, no worker pass later than the send has gone by
    yet, and less than DESKTOP_NO_PASS_ALARM_S (10x the longest measured pass gap) has elapsed since the send."""
    from gemini_lane import WORK_DESKTOP

    if rec.get("host") != WORK_DESKTOP or not rec.get("no_receipt"):
        return False
    sent_at = rec.get("at") if rec.get("at") is not None else rec.get("queued_at")
    if sent_at is None:
        return False
    sent_at = float(sent_at)
    last_pass = rec.get("worker_last_pass")
    if last_pass is not None and float(last_pass) > sent_at:
        return False
    return float(now) - sent_at < DESKTOP_NO_PASS_ALARM_S


def sync_host_results(cst, reader=None, now=None):
    """Read each remote attempt by its key. A failed lookup never frees it. A Work Desktop send whose job folder is not
    on origin/main DESKTOP_NO_FOLDER_S after the send reads as refused before pickup: it spends no try and is sent
    again (boundary: a work desktop send whose folder never reached origin is sent again)."""
    from codex_host import read
    from gemini_lane import WORK_DESKTOP, desktop_read

    now = time.time() if now is None else now
    for rec in (cst.get("items") or {}).values():
        if rec.get("state") not in ("sent", "unknown") or not rec.get("host"):
            continue
        get = desktop_read if rec["host"] == WORK_DESKTOP else read
        reply = (reader or get)(rec["host"], rec["attempt"])
        if (reply and reply.get("no_folder") and reply.get("alive") is None
                and now - float(rec.get("at") or now) >= DESKTOP_NO_FOLDER_S):
            reply = dict(reply, alive=False, refused=True,
                         why="its job folder never reached origin/main: the Work Desktop worker never saw the send")
        rec["remote_alive"] = None if reply is None else reply.get("alive")
        if rec.get("direct") and rec["remote_alive"] is None:
            rec["admission_why"] = (reply or {}).get("why") or f"COULD NOT LOOK: {game_names.show_machine(rec['host'])} has no attempt reply"
        else:
            rec.pop("admission_why", None)
        rec["remote_missing"] = bool(reply and reply.get("missing"))
        rec["no_receipt"] = bool(reply and reply.get("no_receipt"))
        if reply and "worker_last_pass" in reply:
            rec["worker_last_pass"] = reply.get("worker_last_pass")
        else:
            rec.pop("worker_last_pass", None)
        if reply and reply.get("unit"):
            rec["unit"] = reply["unit"]
        if reply and reply.get("refused") and rec["remote_alive"] is False:
            rec["remote_refused"] = reply.get("why") or "the host refused before pickup"
        if reply and reply.get("end"):
            rec["remote_end"] = reply["end"]
        if reply and reply.get("started_at"):
            rec["remote_started_at"] = reply["started_at"]
        if reply and reply.get("result"):
            rec["remote_result"] = reply["result"]
            rec["remote_finished_at"] = reply.get("finished_at")


def sent_alive(rec, alive=unit_alive):
    if rec.get("host"):
        return rec.get("remote_alive")
    if rec.get("direct") and alive is unit_alive:
        from whole_jobs import admitted_alive
        reading = admitted_alive(rec["unit"])
        if not reading.ok:
            rec["admission_why"] = str(reading)
            return None
        rec.pop("admission_why", None)
        return reading.value
    return alive(rec.get("unit"))


def lean_marks(facts, waits):
    """-> facts where each ticket that waits for Gemini room under MOD_BUILDS_ONLY carries `gemini_wait`: why Gemini
    did not take it this tick (list_dispatch._decide says it on the ticket's row)."""
    items = facts.get("items")
    if not waits or items is None:
        return facts
    f = dict(facts)
    f["items"] = {i: (dict(v, gemini_wait=waits[i]) if i in waits else v) for i, v in items.items()}
    return f


def take_out(facts, ids):
    """-> facts with the Codex lane's tickets left out, so the Claude lane neither launches nor bundles them."""
    if not ids:
        return facts
    ids = set(ids)
    f = dict(facts)
    items = facts.get("items")
    if items is not None:
        f["items"] = {i: v for i, v in items.items() if i not in ids}
    if isinstance(facts.get("systems"), dict):
        f["systems"] = {i: v for i, v in facts["systems"].items() if i not in ids}
    if isinstance(facts.get("join"), dict):
        f["join"] = {i: v for i, v in facts["join"].items() if i not in ids}
    return f


# ---- the acts -------------------------------------------------------------------------------------------------------

def lane_dir():
    import list_dispatch as LD
    d = os.path.join(LD.sdir(), "codex_lane")
    os.makedirs(d, exist_ok=True)
    return d


def _queued_order_verified(iid, request):
    """True when the Workshop tick (rm-list-dispatch.service) is launching a persisted direct job whose stored request
    carries this exact ordered_fix (authorized at `work_router.py send` via `detached_helper.hand_order_pass`)."""
    import list_dispatch as LD
    if not (request.get("direct") and request.get("ordered_fix")):
        return False
    if (os.environ.get("RM_ROLE_UNIT") or "").strip() != LD.UNIT:
        return False
    try:
        rec = (saved_status().get("items") or {}).get(iid) or {}
    except (OSError, ValueError):
        return False
    return (rec.get("direct") is True and rec.get("state") == "sent"
            and bool(rec.get("attempt")) and rec.get("attempt") == request.get("attempt")
            and (rec.get("request") or {}).get("ordered_fix") == request.get("ordered_fix"))


def launch_work(iid, job, unit=None):
    """One Codex work unit through control's one door. -> (rc, text, unit)."""
    import control as C
    with open(os.path.join(job, "job.json"), encoding="utf-8") as f:
        request = json.load(f)
    if request.get("direct"):
        from whole_jobs import unit_of
        unit = unit_of(request)
    unit = unit or "rm-codex-lane-%s-%d" % (re.sub(r"[^a-z0-9]+", "-", iid.lower())[:40].strip("-"), int(time.time()))
    args = ["--user", "--quiet", "--collect", "--working-directory", REPO]
    model = request.get("model") if request.get("provider") == "gemini" else "codex"
    spec = {"family": FAMILY, "unit": unit, "item": iid, "model": model}
    if item_kind(request) == "art":     # the art-only Codex stop (codex_art_only.py) lets only a job of work art launch
        spec["work"] = "art"
    from detached_helper import machine_setenv
    # every unit: a ./publish in any Codex job keeps the machine's one kept check tree (page: every codex unit carries
    # the machine settings; 2026-12-02, two kept trees of 11 GB on SteveDesktop from rm-codex-host-* units)
    args.extend(machine_setenv())
    args.append("--setenv=RM_ROLE_UNIT=" + unit)
    if request.get("direct"):
        title = " ".join((request.get("title") or "").split())
        label = f"{iid} — {title}" if title else iid
        with open(os.path.join(job, "item.txt"), "w", encoding="utf-8") as f:
            f.write(label + "\n")
        args.append("--description=" + label)
        path = os.pathsep.join((os.path.expanduser("~/.local/bin"), os.environ.get("PATH", os.defpath)))
        args.append("--setenv=PATH=" + path)
        finish = shlex.join([sys.executable, os.path.abspath(__file__), "work-end", "--job", job])
        args.extend(("-p", "ExecStopPost=-" + finish))
        args.extend(("-p", "TimeoutStopSec=%d" % WORK_END_STOP_S))
        spec["mod"] = request.get("mod")
        if request.get("ordered_fix"):
            spec["ordered_fix"] = request["ordered_fix"]
    args += ["--", sys.executable, os.path.abspath(__file__), "work", "--job", job]
    replay_order = _queued_order_verified(iid, request)
    prev_role_unit = os.environ.pop("RM_ROLE_UNIT", None) if replay_order else None
    try:
        r = C.launch_unit(args, spec,
                          capture_output=True, text=True, timeout=GIT_TIMEOUT_S, stdin=subprocess.DEVNULL)
    finally:
        if replay_order and prev_role_unit is not None:
            os.environ["RM_ROLE_UNIT"] = prev_role_unit
    if getattr(r, "refused", False):
        return 75, r.why or "refused by control", None
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip(), unit if r.returncode == 0 else None


def launch_lander(iid, brief, cfg=None, host=None, account=None):
    import list_dispatch as LD
    cfg = cfg or LD.load_cfg()
    import role_models as RM
    cur = RM.read(LANDER_ROLE)
    cap = cfg.get("%s_cap_usd" % cur["model"]) or LD._shipped().get("%s_cap_usd" % cur["model"])
    import start_check as SC

    env = {SC.ROUTE_ENV: "%s: codex" % iid}
    if account:
        env["RM_PICKED_ACCOUNT"] = account
    return LD.launch(iid, cur["model"], cap, brief, cfg.get("seat", "BENCH"), None, host=host, env=env,
                     effort=cur["effort"])


def patch_check(patch):
    """Check against the fetched main tree with a private index. None means the check could not look."""
    try:
        with open(patch, "rb") as f:
            if not f.read(1):
                return None, "the saved patch is empty"
        with tempfile.TemporaryDirectory(prefix="codex-apply-") as temporary:
            env = dict(os.environ, GIT_INDEX_FILE=os.path.join(temporary, "index"))
            for args in (["fetch", "--quiet", "origin", "main"], ["read-tree", "origin/main"]):
                r = subprocess.run(["git", *args], cwd=REPO, env=env, capture_output=True, text=True,
                                   timeout=GIT_TIMEOUT_S, stdin=subprocess.DEVNULL)
                if r.returncode:
                    return None, _one(r.stderr, 300) or "git %s failed" % args[0]
            r = subprocess.run(["git", "apply", "--check", "--cached", patch], cwd=REPO, env=env,
                               capture_output=True, text=True, timeout=GIT_TIMEOUT_S, stdin=subprocess.DEVNULL)
            return not r.returncode, _one(r.stderr, 300)
    except (OSError, subprocess.SubprocessError) as exc:
        return None, str(exc)


LANDER = """Land a Codex result for list item {item} (the Codex lane, codex_lane.py; page
design/specs/2026-11-27-codex-lane/boundary.md). Codex built it in its own scratch clone. You are the Claude run
that reads it, judges it and lands it. You are Sonnet because a test proves the code.

Title: {title}
Its outcome check, which failed before Codex:   {check}
The check held in Codex's clone after its change: {out}
Codex's change, as one patch:  {patch}
Codex's own last words:        {answer}

Steps:
0. Start the item: python3 src/RimMandrake/rimflow/cli.py start {item} --seat BENCH --why "Codex lane lander" --publish
1. Apply the patch in YOUR clone: git apply {patch_q}
   If main changed and it no longer applies, leave the item open and report the conflict for a Codex rebuild.
2. Run the check in your clone until it reads holds:
   python3 src/RimMandrake/rimflow/list_effect.py check {check_q}
   If it does not hold and you cannot make it hold, land NOTHING: end with a note on the item that starts
   `LEFT OPEN: Codex lane: the check does not hold in the lander's clone:` and names what you saw.
3. Read each file that the patch changes, with its boundary page and its tests, by
   src/RimMandrake/rimflow/roles/code_review.md. Judge each change of Codex's by its significance rule: a Problem is
   a broken promise or a failure with a concrete case. Fix each Problem test first (red, then green). A finding that is
   not significant is polish of a file you changed: do it now. Codex calls rare inputs Problems; you judge them.
4. Check that the change does what the item asks, not only what the check reads. A check that passes while the need
   stays unmet is wrong: say so in a note and do not close.
5. Land with ./publish -m "{item}: <what> (built by Codex, read by Sonnet)" <explicit paths>, then close:
   python3 src/RimMandrake/rimflow/cli.py close {item} --sha <published sha> --seat BENCH --why "Codex lane: the check holds at <sha>" --publish
6. File the fresh reader of the fix: python3 src/RimMandrake/rimflow/fresh_reader.py file --fix <sha> <paths>
"""


REVIEW_LANDER = """Judge a Codex review of new machinery for list item {item} and land its result (the Codex lane,
codex_lane.py; page design/specs/2026-11-27-codex-lane/boundary.md). Codex, which did not write the files, read them
by src/RimMandrake/rimflow/roles/code_review.md. You are Sonnet: each fix you make is proven by a test. Do not read the
writing run's diff, notes or findings.

Title: {title}
Its outcome check (each file has a review record): {check}
Files Codex read, with their boundary pages: {files}
Codex's findings, one JSON object per line:     {findings}
The gpt_consult job that read them:             {gpt_job} (its receipt hashes the bytes Codex read)

Steps:
0. Start the item: python3 src/RimMandrake/rimflow/cli.py start {item} --seat BENCH --why "Codex lane review judge" --publish
1. Read src/RimMandrake/rimflow/roles/code_review.md. Codex does not apply its significance rule by itself: it calls
   rare inputs Problems. Judge each finding by that rule, against the page and the code of now.
2. Each file of the check with no Problem: record the read by Codex's job:
   python3 src/RimMandrake/Utils/code_review_status.py mark-clean <path> --gpt-job {gpt_job}
   A refusal because the bytes changed since Codex read them: leave that file and name it in step 5. Where Codex says
   it could not judge a file (code or tests it was not shown), that is no clean read: do not mark it; name it in step 5.
3. Each Problem: a test first (red), then the fix (green); polish each file you change. Publish the fix with
   ./publish -m "{item}: <what> (reviewed by Codex, judged by Sonnet)" <explicit paths>, then file its fresh reader:
   python3 src/RimMandrake/rimflow/fresh_reader.py file --fix <sha> <paths>
   The fresh reader records that file. Block this item on each reader ticket that is still open. Each other finding
   is one line on the polish.md beside the page, or dropped with its reason.
4. Publish the review record shard: ./publish -m "{item}: review records (read by Codex, judged by Sonnet)"
   infrastructure/state/code_review/<the shard mark-clean wrote>
5. Run the check: python3 src/RimMandrake/rimflow/list_effect.py check {check_q}
   When it holds, close: python3 src/RimMandrake/rimflow/cli.py close {item} --sha <published sha> --seat BENCH --why "Codex lane review: the check holds at <sha>" --publish
   Else end with a note on the item that starts `LEFT OPEN: Codex lane review:` and names each file that lacks its
   record and why (a reader ticket, a refused mark).
"""


def lander_brief(iid, rec, it, patch=None):
    job = rec.get("job") or ""
    res = result_of(job) or {}
    if rec.get("kind") == "review" or res.get("kind") == "review":
        eff = res.get("effect") or (it or {}).get("effect") or ""
        return REVIEW_LANDER.format(item=iid, title=(it or {}).get("title") or res.get("title") or "-", check=eff,
                                    check_q=shlex.quote(eff), files=", ".join(res.get("files") or ()) or "-",
                                    findings=res.get("findings") or "-", gpt_job=res.get("gpt_job") or "-")
    patch = patch or os.path.join(job, "patch.diff")
    return LANDER.format(item=iid, title=(it or {}).get("title") or res.get("title") or "-",
                         check=res.get("effect") or (it or {}).get("effect"),
                         check_q=shlex.quote(res.get("effect") or (it or {}).get("effect") or ""),
                         out=_one(res.get("out"), 400) or "(nothing)", patch=patch, patch_q=shlex.quote(patch),
                         answer=_one(res.get("answer"), 600) or "(none)")


CHECK_FIRST_BRIEF = """Write the check first. Read the full ledger item and any evidence it names.
Write its brief boundary page and a selftest or acceptance script for the requested outcome. Run the
check on today's code and see it fail for the reported reason before you fix the cause. If the item
asks for measurements or a review, make its check verify the required evidence. Keep any existing
outcome criterion and record the runnable check on the ticket. Then own the fix, verification,
required review, publication and closure of the whole item."""


def return_to_claude(iid, reason):
    """Record the fallback and its reason in the ledger, through its existing publication door."""
    r = subprocess.run(
        [sys.executable, os.path.join(HERE, "cli.py"), "provider", iid, "--from", "codex", "--to", "claude",
         "--reason", reason, "--seat", "BENCH", "--publish"], cwd=REPO, capture_output=True, text=True,
        timeout=GIT_TIMEOUT_S, stdin=subprocess.DEVNULL,
    )
    return r.returncode, (r.stdout + r.stderr).strip()


def execute(cfg, cst, out, facts, now, fx=None):
    """Start what plan() chose; edits out["rows"] and cst. Never raises for one ticket's failure."""
    fx = fx or {}
    do_work = fx.get("codex_launch", launch_work)
    do_land = fx.get("codex_lander") or (lambda iid, brief: launch_lander(iid, brief, cfg))
    recs = cst.setdefault("items", {})
    items = facts.get("items") or {}
    rows = {r["item"]: r for r in out["rows"]}
    for iid in out.get("return_to_claude", ()):
        entry = rows[iid]
        try:
            rc, detail = (fx.get("codex_return_to_claude") or return_to_claude)(iid, entry["why"])
        except (OSError, subprocess.SubprocessError) as exc:
            rc, detail = 2, str(exc)
        if rc == 0:
            entry["decision"] = "codex_returned_to_claude"
        else:
            entry.update(decision="codex_return_retry", why=entry["why"] + " (ledger: %s)" % _one(detail, 300))
    for iid in out["send"]:
        it = items.get(iid) or {}
        attempt = "%s-%s" % (iid, uuid.uuid4().hex)
        job = os.path.join(lane_dir(), "jobs", attempt)
        os.makedirs(job, exist_ok=True)
        kind = (out.get("kinds") or {}).get(iid) or "build"
        host = (out.get("send_hosts") or {}).get(iid)
        hand = out.get("hand") or {}
        check_first = iid in out.get("check_first", ())
        if check_first:
            hand = dict(hand, whole=True, brief=CHECK_FIRST_BRIEF)
        whole = bool(hand.get("whole") or kind.startswith("gemini") or
                     (kind == "build" and (host or lane_cfg(cfg).get("whole_first"))))
        if kind.startswith("gemini") and not hand.get("provider"):
            import gemini_lane as GL     # the lane's own Gemini send (Gemini first, a fresh read): the default model

            hand = dict(hand, provider="gemini", model=GL.DEFAULT_MODEL, account=GL.POOL)
        if kind == "gemini-read":
            from fresh_reader import brief_block

            hand = dict(hand, brief=brief_block(it) + "\n" + (hand.get("brief") or ""))
        if kind == "gemini-review":
            import new_machinery_review as NMR

            hand = dict(hand, brief=NMR.brief_text(iid, it) + GEMINI_REVIEW_BRIEF + (hand.get("brief") or ""))
        list_first = iid in (out.get("list_first") or ())
        if list_first:      # MOD_BUILDS_ONLY: read it against today's code; close, drop, or write the check first
            hand = dict(hand, brief=list_brief(iid) + (hand.get("brief") or ""))
        packet = dict(item=iid, effect=it.get("effect"), title=it.get("title"), out=_one(it.get("out"), 2000),
                      kind=kind, at=now, attempt=attempt, brief="", **{k: v for k, v in hand.items() if k != "brief"})
        packet.update(whole=whole, brief=hand.get("brief", ""))
        if check_first:
            packet["check_first"] = True
        if list_first:
            packet["list_first"] = True
        if packet.get("direct"):
            packet["route_reason"] = rows[iid]["why"]
            rows[iid]["attempt"] = attempt
        if host and packet.get("provider") != "gemini":
            import account_plan

            policy, why = (fx.get("codex_policy") or account_plan.plan_in_force)()
            if policy is None:
                rows[iid].update(decision="codex_waits", why=why)
                continue
            packet["policy"] = policy
        with open(os.path.join(job, "job.json"), "w", encoding="utf-8") as f:
            json.dump(packet, f, indent=1)
        previous = recs.get(iid) or {}
        unit = None
        if packet.get("direct") and not host:
            from whole_jobs import unit_of
            unit = unit_of(packet)
        attempt_record = dict(state="sent", job=job, unit=unit, at=now, kind=kind, whole=whole, host=host,
                              attempt=attempt, direct=bool(packet.get("direct")), voids=int(previous.get("voids") or 0))
        for key in ("gemini_failed", "gemini_jobs", "routes_tried", "climb"):     # the Gemini tries and the climb's routes span the attempts
            if previous.get(key):
                attempt_record[key] = previous[key]
        if check_first:
            attempt_record["check_first"] = True
        if list_first:
            attempt_record["list_first"] = True
        if packet.get("direct"):
            attempt_record.update(request=previous["request"], queued_at=previous["queued_at"],
                                  why=rows[iid]["why"])
        if host or packet.get("direct"):
            # Keep the retry count but leave the last attempt's receipts with it.
            recs[iid] = attempt_record
            if fx.get("persist_lane"):
                fx["persist_lane"]()
        ambiguous = False
        try:
            if host:
                from codex_host import start
                from gemini_lane import WORK_DESKTOP, desktop_send
                launch = desktop_send if host == WORK_DESKTOP else start
                rc, text, unit = (fx.get("codex_remote_launch") or launch)(host, packet)
            else:
                rc, text, unit = do_work(iid, job)
        except Exception as e:  # noqa: BLE001 - one launch that broke is said on its row
            ambiguous = True
            rc, text, unit = 99, "%s: %s" % (type(e).__name__, e), None
        if rc == 0 and unit:
            recs[iid] = dict(attempt_record, unit=unit)
            rows[iid].update(decision="gemini_sent" if kind.startswith("gemini") else "codex_sent",
                             unit=unit, host=host)
            try:
                import effort as EF
                import gemini_lane as GL
                import route_journal as RJ
                prov = packet.get("provider") or ("gemini" if kind.startswith("gemini") else "codex")
                jmodel = packet.get("model") or (GL.DEFAULT_MODEL if prov == "gemini" else EF.RUNGS[1]["codex"]["model"])
                jacct = packet.get("account") or (GL.pool_of(jmodel) if prov == "gemini" else "codex")
                jstep = (previous.get("climb") or {}).get("step") if isinstance(previous.get("climb"), dict) else None
                if not jstep and previous.get("routes_tried"):
                    jstep = len(previous["routes_tried"])
                RJ.safe_record_start(
                    job=iid,
                    kind=kind,
                    machine=host or "Archmagi",
                    harness="agy" if prov == "gemini" else prov,
                    provider=prov,
                    model=jmodel,
                    effort=packet.get("effort"),
                    account=jacct,
                    unit=unit,
                    why_chosen=rows[iid].get("why") or packet.get("route_reason") or "codex_lane",
                    climb_step=jstep or 0,
                    launch_source="codex_lane",
                    now=now,
                )
            except Exception as exc:  # noqa: BLE001
                print("route_journal: codex_lane start failed for %s: %s" % (unit, exc), file=sys.stderr)
        elif host or (packet.get("direct") and ambiguous):
            rows[iid].update(decision="gemini_live" if kind.startswith("gemini") else "codex_live",
                             host=host, why="awaiting launch receipt: " + _one(text, 300))
        else:
            recs[iid] = dict(attempt_record, state="queued" if packet.get("direct") else "void_seen",
                             why="never started: " + _one(text, 300),
                             voids=attempt_record["voids"] + 1)
            rows[iid].update(decision="codex_launch_failed", why=_one(text, 300) or "rc %s" % rc)
            prov = packet.get("provider") or ("gemini" if kind.startswith("gemini") else "codex")
            acct = packet.get("account") or ("agy" if prov == "gemini" else "codex")
            _maybe_mark_route_down(host or "Archmagi", prov, acct, text, state="void",
                                   control_db=fx.get("control_db"), now=now, alarm_fn=fx.get("alarm_fn"))
    for je in out.get("journal_ends") or ():
        try:
            import route_journal as RJ
            oc, cause, sha = RJ.classify_lane_end(je, je.get("state"), je.get("why"), more=je.get("more"))
            prov = je.get("provider") or "codex"
            RJ.safe_record_end(
                unit=je.get("unit"), job=je.get("job"), kind=je.get("kind") or "build",
                machine=je.get("machine") or "Archmagi", harness="agy" if prov == "gemini" else prov,
                provider=prov, model=je.get("model"), account=je.get("account"),
                climb_step=je.get("climb") or 0, outcome=oc, cause=cause, landed_sha=sha,
                usage=RJ.read_job_usage(je.get("job_dir")), launch_source="codex_lane", now=je.get("now") or now,
            )
        except Exception as exc:  # noqa: BLE001
            print("route_journal: codex_lane end failed for %s: %s" % (je.get("unit") or je.get("job"), exc), file=sys.stderr)
    for iid in out.get("gemini_handoff") or ():
        rec = recs.get(iid) or {}
        jobs = [j for j in rec.get("gemini_jobs") or () if j]
        text = ("GEMINI LANE: %d Gemini tries did not make this ticket's check hold on the published result (the last: "
                "%s). An Opus run takes it now. What Gemini tried: the answer.md and result.json of each job: %s"
                % (int(rec.get("gemini_failed") or 0), _one(rec.get("why"), 300), "; ".join(jobs) or "no job recorded"))
        try:
            rc = (fx.get("note") or note)(iid, text)
        except (OSError, subprocess.SubprocessError) as exc:
            rc = "%s: %s" % (type(exc).__name__, exc)
        if rc == 0:
            rec["handoff_noted"] = True
        else:       # the note is tried again at the next tick; the Opus run takes the ticket either way
            out["rows"].append(dict(item=iid, decision="gemini_handoff_note_failed",
                                    why="the note of Gemini's tries could not be written (%s)" % rc))
    for job in out.get("free") or ():
        (fx.get("codex_free_job") or free_job_clone)(job)
    for iid in out["land"]:
        rec = recs[iid]
        host = (out.get("landing_hosts") or {}).get(iid)
        patch = None
        if rec.get("kind") != "review" and (result_of(rec.get("job")) or {}).get("kind") != "review":
            patch = os.path.join(rec["job"], "patch.diff")
            applies, why = (fx.get("patch_check") or patch_check)(patch)
            if applies is False:
                rec.update(state="void_seen", why="patch no longer applies: " + why, at=now)
                rows[iid].update(decision="codex_rebuild", why=rec["why"])
                continue
            if applies is None:
                rows[iid].update(decision="codex_built", why="patch check could not look: " + why)
                continue
        try:
            if host:
                import run_host
                with open(patch, encoding="utf-8") as f:
                    patch, why = (fx.get("put_file") or run_host.put_file)(
                        host, os.path.basename(rec["job"]) + ".diff", f.read())
                if not patch:
                    rows[iid].update(decision="codex_built", why=why)
                    continue
                account = (facts.get("hosts", {}).get(host) or {}).get("account")
                remote_land = fx.get("codex_remote_lander") or (
                    lambda item, brief, machine, acct: launch_lander(item, brief, cfg, machine, acct))
                rc, text, unit = remote_land(iid, lander_brief(iid, rec, items.get(iid), patch), host, account)
            else:
                rc, text, unit = do_land(iid, lander_brief(iid, rec, items.get(iid), patch))
        except Exception as e:  # noqa: BLE001
            rc, text, unit = 99, "%s: %s" % (type(e).__name__, e), None
        if rc == 0 and unit:
            rec.update(state="landing", lander=unit, at=now, landing_host=host)
            rows[iid].update(decision="codex_landing", unit=unit)
        else:
            rows[iid].update(decision="codex_lander_failed", why=_one(text, 300) or "rc %s" % rc)


DRY = {"codex_send": "would_codex", "codex_land": "would_land", "gemini_send": "would_gemini",
       "codex_return_to_claude": "would_return_to_claude"}


def dispatch_queued(cfg, cst, iid, facts, now, fx):
    """Try one queued request while holding the Workshop tick lock."""
    from list_dispatch import run_mod
    from whole_jobs import ARCH, change_file_block, fleet_runs, place, read_room, refusal

    rec = cst["items"][iid]
    request = rec["request"]
    provider = request["provider"]
    model = request.get("model")
    preferred = request.get("preferred")
    paths = request.get("paths") or []
    files = fx.get("routed_files") or change_file_block
    item = (facts.get("items") or {}).get(iid)
    if not item:
        files(iid, paths, False)
        rec.update(state="whole_returned", why="no open ledger item", at=now)
        return
    if paths and not request.get("files_ready"):
        files(iid, paths, True)
        request["files_ready"] = True
    why = refusal(facts, iid, provider, now, model=model, host=preferred, build_mod=request.get("build_mod"))
    if not why:
        records, _ = (fx.get("whole_records") or fleet_runs)()
        if any(r["item"] == iid and r["status"] == "running" for r in records):
            why = "another whole job is running this ticket"
    if not why and provider == "codex":
        allowed, reason = share((fx.get("codex_advice") or (lambda: read_item_advice(item)))())
        if not allowed:
            why = reason
    elif not why and provider == "gemini":
        import gemini_lane as GL
        from whole_jobs import BRIDGE_NEEDS

        pools = (fx.get("agy_pools") or GL.read_augur_pools)(now)
        if request.get("game") or (item.get("needs") or "offline") in BRIDGE_NEEDS:
            why = GL.agy_bridge_pool_wait(pools, now, control_db=fx.get("control_db"))
        else:
            why = GL.pool_room_refusal(GL.pool_of(model), pools, now)
    if not why:
        import control as C
        import gemini_lane as GL

        harness = "agy" if provider == "gemini" else provider
        acct = GL.pool_of(model) if provider == "gemini" else "codex"
        marks = C.route_marks(p=fx.get("control_db"), only_down=True) if C.route_marks_enabled(p=fx.get("control_db"))[0] else []
        base_room = fx.get("whole_room") or read_room

        def marked_room(host_name, prov):
            mk = C.route_down_mark(host_name, harness, acct, marks=marks)
            if mk:
                return {"why": mk["cause"]}
            return base_room(host_name, prov)

        host, why = place(cfg, item, provider, preferred, marked_room, model=model,
                          build_mod=request.get("build_mod"))
        if host:
            from fresh_reader import is_reader

            row = {"item": iid, "why": why}
            kinds = {iid: "gemini-read" if is_reader(item) else "gemini"} if provider == "gemini" else {}
            hand = dict(request, direct=True, whole=True, mod=run_mod(item), route_protocol=1)
            execute(cfg, cst, {"send": [iid], "land": [], "rows": [row], "kinds": kinds,
                              "hand": hand, "send_hosts": {iid: host} if host != ARCH else {}}, facts, now, fx)
            why = row["why"]
    cst["items"][iid]["why"] = why


def _ledger_state(iid):
    import start_check as SC

    it = SC.read_items().get(iid)
    return None if it is None else it.state


def retire_closed_unpicked(cst, iid, now, fx=None):
    """A Work Desktop job that has no receipt on origin/main (the worker never picked it up) and whose ticket closed
    in the ledger (done by another route, dropped, superseded) is no run: it leaves the lane with a `withdrawn` row,
    its unknown-run alarm clears, and its owned files return. A job with a receipt, or whose receipt could not be
    read, or whose ticket is open keeps its record. -> True when retired."""
    import control as C
    import list_dispatch as LD
    from whole_jobs import change_file_block

    fx = fx or {}
    rec = (cst.get("items") or {}).get(iid) or {}
    if rec.get("state") not in ("sent", "unknown") or not rec.get("host") or not rec.get("no_receipt"):
        return False
    state = (fx.get("ledger_state") or _ledger_state)(iid)
    if state not in LD.CLOSED:
        return False
    request = rec.get("request") or {}
    paths = list(request.get("paths") or [])
    why = (f"the ticket is {state} in the ledger and {game_names.show_machine(rec['host'])} has no receipt for attempt "
           f"{rec.get('attempt') or '-'}: the worker never picked the job up, so no run is lost")
    # the alarm and the files first: a failure there leaves the record for the next tick
    alarm_unit = rec.get("unknown_unit") or rec.get("unit") or rec.get("attempt") or iid
    C.clear_run_unknown(alarm_unit, why=why, now=now,
                        clear_fn=fx.get("clear_alarm_fn"))
    if paths:
        (fx.get("routed_files") or change_file_block)(iid, paths, False)
    cst["items"].pop(iid)
    cst.setdefault("withdrawn", []).append({
        "item": iid, "at": now, "why": why, "provider": request.get("provider") or "codex",
        "preferred": request.get("preferred"), "queued_at": rec.get("queued_at"), "prior_why": rec.get("why"),
        "paths_returned": paths})
    return True


def reconcile_routed(cst, iid, now, fx, alive=unit_alive):
    """One confirmed end either permits another pickup or returns the work.

    A run that started and gives no sign of life (`sent_alive` returns `None`) becomes `unknown`, keeps its claim,
    and rings ONE alarm; silence alone never kills a run and never starts a second run.
    """
    import control as C
    from whole_jobs import change_file_block, unit_end

    fx = fx or {}
    rec = cst["items"][iid]
    if not (rec.get("request") and rec.get("state") in ("sent", "unknown")):
        return
    if rec.get("remote_missing") and rec.get("state") == "sent":
        from codex_host import start

        packet_path = os.path.join(rec["job"], "job.json")
        with open(packet_path, encoding="utf-8") as source:
            packet = json.load(source)
        _, why, unit = (fx.get("codex_remote_launch") or start)(rec["host"], packet)
        if unit:
            rec["unit"] = unit
        rec["admission_why"] = why or "awaiting the same attempt's pickup"
        return
    life = sent_alive(rec, alive)
    if life is True:
        if rec.get("state") == "unknown":
            rec["state"] = "sent"
            rec.pop("unknown_why", None)
            alarm_unit = rec.pop("unknown_unit", None) or rec.get("unit") or rec.get("attempt") or iid
            C.clear_run_unknown(alarm_unit, why="run sign of life confirmed", now=now,
                                clear_fn=fx.get("clear_alarm_fn"))
        return
    if life is None:
        if desktop_awaiting_pass(rec, now):
            return
        on, _ = C.route_marks_enabled(p=fx.get("control_db"))
        if on:
            cause = rec.get("admission_why") or "no sign of life from unit %s" % (rec.get("unit") or iid)
            rec["state"] = "unknown"
            rec.setdefault("unknown_at", now)
            rec["unknown_why"] = cause
            unit = rec.get("unknown_unit") or rec.get("unit") or rec.get("attempt") or iid
            rec["unknown_unit"] = unit
            C.mark_run_unknown(unit, iid, rec.get("host") or "Archmagi", cause,
                               p=fx.get("control_db"), now=now, alarm_fn=fx.get("alarm_fn"))
            try:
                import route_journal as RJ
                req = rec.get("request") or {}
                prov = req.get("provider") or "codex"
                RJ.safe_record_end(
                    unit=unit, job=iid, kind=rec.get("kind") or ("gemini" if prov == "gemini" else "build"),
                    machine=rec.get("host") or "Archmagi", harness="agy" if prov == "gemini" else prov,
                    provider=prov, model=req.get("model"), effort=req.get("effort"),
                    outcome=RJ.OUTCOME_UNKNOWN, cause=cause, usage=RJ.UNMEASURED,
                    launch_source="codex_lane", now=now,
                )
            except Exception as exc:  # noqa: BLE001
                print("route_journal: unknown end failed for %s: %s" % (unit, exc), file=sys.stderr)
        return
    if rec.get("state") == "unknown":
        alarm_unit = rec.pop("unknown_unit", None) or rec.get("unit") or rec.get("attempt") or iid
        C.clear_run_unknown(alarm_unit, why="owning machine confirmed run end", now=now,
                            clear_fn=fx.get("clear_alarm_fn"))
    result = rec.get("remote_result") if rec.get("host") else result_of(rec["job"])
    end = (rec.get("remote_end") or {}) if rec.get("host") else (fx.get("whole_unit_end") or unit_end)(rec["unit"])
    import waiting_starts as WS
    if WS.restart_frozen(cst, iid, rec, result, end, now, files=fx.get("routed_files") or change_file_block):
        return
    settle_and_climb(cst, iid, result, end, now, fx)


def settle_and_climb(cst, iid, result, end, now, fx=None):
    """settle_routed, then the climb of a job whose end shows a failure signature of the work. The outcome check is read
    once here, after the run (end_check), and the writer of the end's hand-off record states it."""
    fx = fx or {}
    ended = settle_routed(cst, iid, result, end, now, fx.get("routed_files"),
                          check_reader=lambda: end_check(iid, now, fx), fx=fx)
    if ended and ended.get("handoff"):
        try:
            climb_routed(cst, iid, ended, now, fx)
        except Exception as exc:  # noqa: BLE001 - a climb that broke never loses the end: the job keeps it, by name
            cst["items"][iid]["climb_waits"] = {"at": now, "why": "COULD NOT CLIMB: %s: %s" % (type(exc).__name__, _one(exc, 300))}
    return ended


def level_dispatch_clone(repo, fx=None):
    """-> (True, line) when the dispatch clone is level with origin/main, else (False, why): a job lands on origin/main
    before it ends, so a clone that is level holds the job's landed commit. By seat_sync.py (the present sync tool);
    a clone that cannot be brought level is never read as if it were (a check read on old code fails by mistake)."""
    if "sync" in (fx or {}):
        return fx["sync"]()
    try:
        r = subprocess.run([sys.executable, os.path.join(UTILS, "seat_sync.py"), "--repo", repo], capture_output=True,
                           text=True, timeout=GIT_TIMEOUT_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, "seat_sync could not run: %s: %s" % (type(exc).__name__, _one(exc, 200))
    lines = (r.stdout.strip() or r.stderr.strip()).splitlines()
    last = lines[-1] if lines else "seat_sync exited %d and said nothing" % r.returncode
    return (r.returncode == 0 and last.startswith(("SYNCED", "IN SYNC"))), _one(last, 300)


def end_check(iid, now, fx):
    """-> (verdict, detail) of the item's outcome check read now, in the dispatch clone after the clone is level with
    origin/main (level_dispatch_clone), or None when it was not read (the item is closed or has no check). A check that
    could not be read, or that could not be read on the landed code, is "unmeasured": never a failed check."""
    if "end_check" in fx:
        return fx["end_check"](iid)
    try:
        import list_dispatch as LD
        it = ((hand_facts(iid, now).get("items") or {}).get(iid)) or {}
        if not it.get("effect"):
            return None
        level, why = level_dispatch_clone(LD.REPO, fx)
        if not level:
            return ("unmeasured", "the dispatch clone could not be brought level with origin/main, so the job's landed "
                                  "commit is not known to be in it (%s)" % why)
        return run_check(it["effect"], LD.REPO)
    except Exception as exc:  # noqa: BLE001
        return ("unmeasured", "%s: %s" % (type(exc).__name__, _one(exc, 200)))


def settle_routed(cst, iid, result, end, now, files=None, check_reader=None, fx=None):
    from whole_jobs import change_file_block, record_end

    fx = fx or {}
    rec = cst["items"][iid]
    if (result or {}).get("state") == "queued" or (not result and rec.get("remote_refused")):
        cst["items"][iid] = {**{key: rec[key] for key in ("request", "queued_at", "direct", "whole", "routes_tried")
                                if key in rec},
                             "state": "queued", "at": now, "voids": rec.get("voids", 0),
                             "why": result["why"] if result else rec["remote_refused"]}
        return None
    if isinstance(result, dict) and result.get("state") == "void":
        req = rec.get("request") or {}
        prov = req.get("provider") or "codex"
        import gemini_lane as GL
        acct = GL.pool_of(req.get("model")) if prov == "gemini" else "codex"
        _maybe_mark_route_down(rec.get("host") or "Archmagi", prov, acct, result.get("why"),
                               canary=result.get("canary"), state=result.get("state"),
                               outcome=result.get("outcome"), refused=bool(result.get("refused")),
                               quota_refusal=bool(result.get("quota_refusal")),
                               control_db=fx.get("control_db"), now=now, alarm_fn=fx.get("alarm_fn"))
    ended = record_end(iid, rec, result, end, now, check=check_reader() if check_reader else None)
    (files or change_file_block)(iid, rec["request"].get("paths") or [], False)
    if any(row.get("copy_retry") for row in ended["outside_paths"]):
        cst.setdefault("showing_retries", {})[rec["attempt"]] = {"item": iid, "paths": ended["outside_paths"]}
    rec.update(ended, state="whole_returned")
    return ended


# ---- the climb of a stuck job (design/specs/2026-12-07-one-decider/climb_boundary.md) -----------------------------------

def climb_reading(fx=None):
    """-> a probe_result Answer: value(True | False) for the climb's switch (the `climb` key of list_dispatch.json's
    codex_lane block; absent: on), or could_not_look(cause) when the cfg cannot be read (the job then keeps its end, with
    the cause on its record)."""
    import probe_result as PR

    fx = fx or {}
    try:
        if "enabled" in fx:
            return PR.value(bool(fx["enabled"]()))
        import list_dispatch as LD
        return PR.value(lane_cfg(LD.load_cfg()).get("climb", True) is not False)
    except Exception as exc:  # noqa: BLE001
        return PR.could_not_look("the climb switch %s could not be read (%s: %s)" % (CLIMB, type(exc).__name__, _one(exc, 200)))


def climb_order(iid, frm, to, why):
    """Order the ticket to the provider that the climb goes to (`rimflow provider`, as return_to_claude does)."""
    argv = [sys.executable, os.path.join(HERE, "cli.py"), "provider", iid, "--to", to, "--reason", why,
            "--seat", "BENCH", "--publish"]
    if frm:
        argv[4:4] = ["--from", frm]
    r = subprocess.run(argv, cwd=REPO, capture_output=True, text=True, timeout=GIT_TIMEOUT_S, stdin=subprocess.DEVNULL)
    return r.returncode, (r.stdout + r.stderr).strip()


def climb_routed(cst, iid, ended, now, fx=None):
    """The job's end shows a failure signature of the work: it climbs one step (left_open_continue.climb_for_end).
    A Codex or Gemini step is the same ticket queued again as a fresh whole job on the next route; a Claude step is the
    ticket handed back to the Claude lane with the route in its reason (the lane picks the model: climb_boundary.md).
    The job's list of routes tried rides on its lane record (routes_tried). -> the decision (act none | climb | waits |
    conductor); a decision that is not made leaves the job as it ended, with the reason on its record."""
    import left_open_continue as LOC

    fx = fx or {}
    on = climb_reading(fx)
    if on.kind != "value" or not on.value:
        return {"act": "none", "why": "the climb switch %s is off" % CLIMB if on.kind == "value" else on.cause}
    rec = cst["items"][iid]
    request = rec.get("request") or {}
    run = {"unit": rec.get("unit"), "item": iid, "provider": request.get("provider") or "codex",
           "model": request.get("model"), "effort": request.get("effort"), "env": {}}
    d = LOC.climb_for_end(ended.get("handoff"), run, tried=rec.get("routes_tried"), usable=fx.get("usable"))
    if d["act"] == "none":
        return d
    tell = fx.get("conductor") or (lambda r, last, t: LOC.climb_conductor(r, last, t))
    if d["act"] == "conductor":
        rec["routes_tried"] = d["tried"]
        rec["climb_ended"] = {"at": now, "tried": d["tried"]}
        tell(run, d, now)
        return d
    reason = "climb (%s): %s; next route %s; tried: %s" % (d["signature"], d["why"], EF_KEY(d), ", ".join(d["tried"]))
    reason = _one(reason, 900)
    order = fx.get("to_claude") if d["provider"] == "claude" and fx.get("to_claude") else None
    if order:
        rc, out = order(iid, reason)
    else:
        rc, out = (fx.get("provider_order") or climb_order)(iid, None, d["provider"], reason)
    if rc != 0:
        waits = dict(d, act="waits", why="the climb to %s could not be done: %s" % (EF_KEY(d), _one(out, 300)))
        rec["climb_waits"] = {"at": now, "why": waits["why"], "route": EF_KEY(d)}
        tell(run, waits, now)
        return waits
    rec["routes_tried"] = d["tried"]
    rec["climb"] = {"at": now, "step": d["step"], "to": EF_KEY(d), "why": d["why"]}
    rec.pop("climb_waits", None)
    if d["provider"] != "claude":
        queue_routed(cst, iid, d["provider"], d["model"], None, now, brief=request.get("brief") or "",
                     sandbox=request.get("sandbox"), paths=request.get("paths"), build_mod=request.get("build_mod"),
                     effort=d["effort"], sealed_steward=request.get("sealed_steward"),
                     game=request.get("game"), wake_on_end=bool(request.get("wake_on_end")))
        cst["items"][iid].update(routes_tried=d["tried"], climb=rec["climb"], voids=rec.get("voids", 0))
        cst["items"][iid]["why"] = "climbed: " + d["why"]
    else:
        rec["why"] = "climbed to the Claude lane: " + d["why"]
    return d


def EF_KEY(d):
    import effort as EF
    return EF.route_key(d["provider"], d["model"], d["effort"])


def receive_routed_end(packet, now=None):
    """Only an end from the recorded attempt and machine can return the item."""
    import list_dispatch as LD
    from whole_jobs import ARCH, local_host

    if local_host() != ARCH:
        raise ValueError("only Archmagi can settle a routed job")
    now = time.time() if now is None else now
    directory = LD.sdir()
    with open(os.path.join(directory, "tick.lock"), "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        st = LD.saved_status("state.json")
        lane = st["codex_lane"]
        iid = packet["item"]
        rec = lane["items"].get(iid)
        if (not rec or rec.get("state") != "sent" or not rec.get("request") or
                rec.get("attempt") != packet["attempt"] or (rec.get("host") or ARCH) != packet["host"]):
            return {"settled": False}
        settle_and_climb(lane, iid, packet["result"], packet["end"], now)
        LD._write(os.path.join(directory, "state.json"), st)
        return {"settled": True}


def work_end(job_dir):
    from whole_jobs import ARCH, local_host, request

    with open(os.path.join(job_dir, "job.json"), encoding="utf-8") as source:
        job = json.load(source)
    raw = "/".join(os.environ.get(field, "?") for field in ("SERVICE_RESULT", "EXIT_CODE", "EXIT_STATUS"))
    end = {"result": raw, "ended_at": time.time()}
    host = local_host()
    packet = dict(item=job["item"], attempt=job["attempt"], host=host, result=result_of(job_dir), end=end)
    return receive_routed_end(packet) if host == ARCH else request(ARCH, "end", packet)


def retry_routed_showings(cst):
    from whole_jobs import return_showings

    pending = cst.get("showing_retries") or {}
    for attempt, retry in list(pending.items()):
        paths = retry["paths"]
        return_showings(paths)
        rec = cst["items"].get(retry["item"]) or {}
        if rec.get("attempt") == attempt:
            rec["outside_paths"] = paths
        if not any(row.get("copy_retry") for row in paths):
            del pending[attempt]


# ---- running Codex jobs stop at the line ----------------------------------------------------------------------------
# Page: design/specs/2026-11-27-codex-lane/boundary.md ## Running Codex jobs stop at the line. The user, 11:26 AM PST
# 2026-12-13: "Please do not allow CODEX to be fully consumed like this when other resources remain."

HOLD_PREFIXES = ("rm-codex-job-", "rm-codex-host-", "rm-codex-lane-")
# share() writes this head for a LINE answer of codex_advice (label "Codex"); a blind answer has another head
AT_LINE_HEAD = "Codex is at its leave line"
LIVE_STATES = ("active", "activating", "reloading")


def line_answer(share_r):
    """-> "OK" (over the line), "LINE" (at or under it) or "BLIND" (could not look) of a share() reading."""
    if share_r[0]:
        return "OK"
    return "LINE" if str(share_r[1]).startswith(AT_LINE_HEAD) else "BLIND"


def job_provider(path):
    """-> the provider that the job folder's job.json names, or None when it cannot be read."""
    try:
        with open(os.path.join(path, "job.json"), encoding="utf-8") as f:
            return (json.load(f) or {}).get("provider")
    except (OSError, ValueError, AttributeError):
        return None


def parse_units(text, local, provider_of=job_provider):
    """`systemctl --user show rm-codex-* -p Id,ActiveState,FreezerState,ExecStart` -> {unit: "running" | "frozen"} of the
    live Codex units. A lane or host unit whose job folder (read on this machine only) names Gemini is no Codex unit."""
    out = {}
    for section in text.strip().split("\n\n"):
        props = dict(line.split("=", 1) for line in section.splitlines() if "=" in line)
        unit = props.get("Id", "").removesuffix(".service")
        if not unit.startswith(HOLD_PREFIXES) or props.get("ActiveState") not in LIVE_STATES:
            continue
        job = re.search(r"codex_lane\.py work --job (\S+)", props.get("ExecStart", ""))
        if local and job and not unit.startswith("rm-codex-job-") and provider_of(job[1]) == "gemini":
            continue
        out[unit] = "frozen" if props.get("FreezerState") in ("frozen", "freezing") else "running"
    return out


def codex_units(machine):
    """-> {unit: "running" | "frozen"} of the live Codex units on `machine`. Raises when they cannot be read."""
    if os.environ.get("RM_UNDER_SELFTEST"):
        raise RuntimeError("a test child reads no live unit")
    import machine_route as MR
    cmd = ["systemctl", "--user", "show", "rm-codex-*", "-p", "Id,ActiveState,FreezerState,ExecStart", "--no-pager"]
    local = MR.canonical_machine(machine) == MR.this_machine()
    if not local:
        cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", MR.PROBE_TARGET[machine], shlex.join(cmd)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=SYSTEMCTL_TIMEOUT_S, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise RuntimeError("the Codex units of %s could not be read: %s" % (game_names.show_machine(machine), _one(r.stderr or r.stdout, 200)))
    return parse_units(r.stdout, local)


def hold_at_line(cst, share_r, now, fx, persist=None):
    """At LINE freeze each running Codex unit of both machines; at OK thaw each unit that this lane froze; a blind
    answer changes nothing. The record (cst["line_frozen"]) is written before each freeze, so a crash after it still
    leaves a unit that the lane thaws. -> the rows of the tick."""
    import machine_route as MR
    import waiting_starts as WS
    answer = line_answer(share_r)
    held = cst.setdefault("line_frozen", {})
    effect = fx.get("unit_effect") or WS.systemctl
    lister = fx.get("codex_units") or codex_units
    persist = persist or (lambda: None)
    rows = []
    if answer == "BLIND":
        if held:
            rows.append({"item": "-codex-line", "decision": "line_hold_blind",
                         "why": "%d Codex unit(s) stay frozen: %s" % (len(held), _one(share_r[1], 200))})
        return rows
    if answer == "LINE":
        for machine in fx.get("machines") or sorted(MR.PROBE_TARGET):
            try:
                units = lister(machine)
            except Exception as e:  # noqa: BLE001 - a machine that cannot be read is said; the other is still held
                rows.append({"item": "-codex-line", "decision": "line_freeze_blind",
                             "why": "COULD NOT LOOK at the Codex units of %s: %s" % (game_names.show_machine(machine), _one(e, 200))})
                continue
            for unit, state in sorted(units.items()):
                if state != "running" or unit in held:
                    continue
                held[unit] = {"at": now, "machine": machine, "ok": None}
                persist()
                try:
                    ok, why = effect("freeze", unit, machine)
                except Exception as e:  # noqa: BLE001
                    ok, why = False, "%s: %s" % (type(e).__name__, e)
                if ok:
                    held[unit]["ok"] = True
                else:
                    held.pop(unit, None)
                persist()
                rows.append({"item": unit, "decision": "line_freeze" if ok else "line_freeze_failed",
                             "why": "%s on %s: %s" % ("frozen" if ok else "NOT frozen (%s)" % _one(why, 120), game_names.show_machine(machine),
                                                      _one(share_r[1], 200))})
        return rows
    for unit, rec in sorted(held.items()):
        try:
            ok, why = effect("thaw", unit, rec.get("machine"))
        except Exception as e:  # noqa: BLE001
            ok, why = False, "%s: %s" % (type(e).__name__, e)
        if ok or WS.unit_gone(why):
            held.pop(unit, None)
            persist()
        rows.append({"item": unit, "decision": "line_thaw" if ok else "line_thaw_gone" if WS.unit_gone(why)
                     else "line_thaw_failed", "why": "%s on %s: %s" % ("thawed" if ok else _one(why, 120),
                                                                      game_names.show_machine(rec.get("machine")), _one(share_r[1], 200))})
    return rows


def step(cfg, st, facts, now, fx, apply, account):
    """The tick's call. -> (facts for the Claude lane, the lane's rows). A lane that broke never stops the Claude lane:
    its row says so and every ticket stays with Claude."""
    fx = fx or {}
    try:
        cst = st.setdefault("codex_lane", {})
        share_r = share((fx["codex_advice"] if "codex_advice" in fx else read_advice)())
        if apply and ((lane_cfg(cfg).get("enabled") and not facts.get("paused")) or cst.get("line_frozen")):
            share_r = refresh(cst, now, share_r, fx)    # a frozen fleet calls no Codex: its reading only ages
        hold_rows = []
        if apply:
            import list_dispatch as LD
            hold_rows = hold_at_line(cst, share_r, now, fx,
                                     persist=lambda: LD._write(os.path.join(LD.sdir(), "state.json"), st))
        if not lane_cfg(cfg).get("enabled") and not cst.get("items"):
            return facts, hold_rows
        sync_host_results(cst, fx.get("codex_remote_read"), now=now)
        room_r = room((fx["codex_notice"] if "codex_notice" in fx else read_notice)(), now)
        alive = fx.get("codex_alive", unit_alive)
        if apply:
            import control as C
            import list_dispatch as LD

            try:
                C.probe_marked_routes(p=fx.get("control_db"), now=now,
                                      probe_fn=fx.get("route_probe"), clear_fn=fx.get("clear_alarm_fn"))
            except Exception:  # noqa: BLE001 - a failed probe pass never stops the lane tick
                pass
            retry_routed_showings(cst)
            persist = lambda: LD._write(os.path.join(LD.sdir(), "state.json"), st)
            for iid, rec in sorted(cst.get("items", {}).items(), key=lambda pair: pair[1].get("queued_at", now)):
                try:
                    if retire_closed_unpicked(cst, iid, now, fx):
                        continue
                    reconcile_routed(cst, iid, now, fx, alive)
                    if cst["items"][iid].get("state") == "queued":
                        request = cst["items"][iid].get("request") or {}
                        hand = fx["facts"](st) if "facts" in fx else mod_facts(
                            iid, now, request.get("build_mod"), provider=request.get("provider") or "codex",
                            model=request.get("model"),
                            **({"ordered_fix": request["ordered_fix"]} if request.get("ordered_fix") else {}))
                        dispatch_queued(cfg, cst, iid, hand, now, dict(fx, persist_lane=persist))
                except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                    cst["items"][iid]["why"] = f"COULD NOT LOOK: routed job reconciliation: {exc}"
        from work_router import gemini_account
        available = fx.get("gemini_available") or (lambda: gemini_account().kind == "value")
        gemini = gemini_room(cfg, cst, facts, now, fx, available)
        lean = bool(facts.get("claude_lean"))
        out = plan(cfg, cst, facts, now, room_r, share_r, account, alive, gemini=gemini, lean=lean)
        offer_gemini(cfg, cst, out, facts, now, available, gemini=gemini)
        if apply:
            import list_dispatch as LD
            persist = lambda: LD._write(os.path.join(LD.sdir(), "state.json"), st)
            execute(cfg, cst, out, facts, now, dict(fx, persist_lane=persist))
        else:
            for r in out["rows"]:
                r["decision"] = DRY.get(r["decision"], r["decision"])
        return lean_marks(after_gemini(take_out(facts, out["take"]), cst), out.get("lean_waits")), hold_rows + out["rows"]
    except Exception as e:  # noqa: BLE001
        claimed = [iid for iid, rec in (st.get("codex_lane", {}).get("items") or {}).items()
                   if rec.get("direct") and rec.get("state") in ("queued", "sent", "built", "unknown")]
        cause = "the Codex lane raised %s: %s" % (type(e).__name__, _one(e, 300))
        return take_out(facts, claimed), [{"item": "-codex-lane", "decision": "blind",
                        "could_not_look": cause,
                        "why": f"Could not look: {cause}. Existing routed claims stay in place."}]


def gemini_park(item, now, manual=False):
    import fresh_reader as FR
    import list_dispatch as LD
    import start_check as SC

    off = item.get("off")
    if off and str(off).startswith(LD.PAUSE_PREFIX) and (FR.is_reader(item) or (manual and kind_of(item) == "review")):
        off = None
    park = SC.check_facts(item, now, starter="gemini")
    return (item.get("off_unreadable") or item.get("held") or off or (park.why if park else None))


def gemini_first_on(fx=None):
    """-> (on, why): the control store's switch ticket_lane.codex_lane.gemini_first (`./pipe settings`; its first row
    comes from list_dispatch.json, default on). A switch that cannot be read is off, with its cause: the lane keeps
    today's routes."""
    fx = fx or {}
    try:
        if "gemini_first" in fx:
            value = fx["gemini_first"]()
        else:
            import control_settings as S
            value = S.setting(GEMINI_FIRST)
    except Exception as e:  # noqa: BLE001 - an unread switch keeps today's routes, by name
        return False, "COULD NOT LOOK at the switch %s (%s: %s): today's routes" % (
            GEMINI_FIRST, type(e).__name__, _one(e, 200))
    if value is True:
        return True, "on"
    return False, "the switch %s is off: today's routes" % GEMINI_FIRST


def gemini_room(cfg, cst, facts, now, fx, available):
    """-> None when the Gemini-first rule is off (today's routes), else {ok, why, max_live, live}: may the lane send a
    new Gemini job now. Gemini's pacing is its leave line in the account plan (gemini_lane.advice, `./acct can-use
    agy`), read by share() as Codex's is; then the sign-in, a quota refusal, a closed 5-hour window and the machine's
    load line. The slots (max_live) are counted by plan()."""
    lane = lane_cfg(cfg)
    if not lane.get("gemini"):
        return None
    on, why = gemini_first_on(fx)
    cst["gemini_first"] = {"at": now, "on": on, "why": why}
    if not on:
        return None
    import gemini_lane as GL
    import list_dispatch as LD

    room = {"ok": False, "why": "", "max_live": CS.setting("ticket_lane.gemini_max_live"), "live": 0,
            "desktop_ok": False, "desktop_why": "",
            "desktop_max": CS.setting("ticket_lane.gemini_desktop_max_live"), "desktop_live": 0}
    ok, why = share((fx["gemini_advice"] if "gemini_advice" in fx else GL.advice)(), "Gemini")
    account_why = None if ok else why      # the account's refusal holds both machines; the rest is each machine's own
    if ok:
        over, owhy, unread = LD.machine_load(cfg, facts.get("load"), facts.get("cores"))
        try:
            pools = (fx["agy_pools"] if "agy_pools" in fx else GL.read_augur_pools)(now)
            closed = GL.pool_room_refusal(GL.POOL, pools, now)
        except (OSError, ValueError) as e:
            closed = "COULD NOT LOOK at the Antigravity pools: %s" % _one(e, 200)
        if cst.get("gemini_quota"):
            account_why = "the shared Gemini account reported quota exhaustion: %s" % _one(cst["gemini_quota"], 200)
        elif closed:
            account_why = closed
        elif facts.get("runs") is None:
            account_why = "the run records could not be read"
        if not available():
            ok, why = False, "Archmagi has no Gemini sign-in"
        elif account_why:
            ok, why = False, account_why
        elif over or unread:
            ok, why = False, owhy
    if account_why:
        desk_ok, desk_why = False, account_why
    else:
        try:
            desk_why = desktop_room_refusal(cfg, fx, now)
        except Exception as e:  # noqa: BLE001 - a room that could not be read is could not look, by name
            desk_why = "COULD NOT LOOK at the Work Desktop's room: %s: %s" % (type(e).__name__, _one(e, 200))
        desk_ok = not desk_why
    try:
        takes = (fx["gemini_desktop_takes"]() if "gemini_desktop_takes" in fx else desktop_takes())
    except (OSError, ValueError) as e:      # unread: the lane sends as before, and says so
        takes, cst["gemini_takes_why"] = set(), "COULD NOT LOOK at %s: %s" % (DESKTOP_CLAIMS, _one(e, 200))
    import control as C
    arch_mark = C.route_down_mark("Archmagi", "agy", GL.POOL, p=(fx or {}).get("control_db"))
    desk_mark = C.route_down_mark(GL.WORK_DESKTOP, "agy", GL.POOL, p=(fx or {}).get("control_db"))
    if arch_mark:
        ok, why = False, arch_mark["cause"]
    if desk_mark:
        desk_ok, desk_why = False, desk_mark["cause"]
    try:
        landed = (fx["gemini_desktop_landed"]() if "gemini_desktop_landed" in fx else desktop_landed())
    except (OSError, ValueError) as e:      # unread: every sent job counts, as before, and says so
        landed, cst["gemini_landed_why"] = {}, "COULD NOT LOOK at %s: %s" % (DESKTOP_CLAIMS, _one(e, 200))
    try:
        handed = (fx["gemini_desktop_handed_back"]() if "gemini_desktop_handed_back" in fx else desktop_handed_back())
    except (OSError, ValueError) as e:      # unread: the lane leaves such a ticket to the Work Desktop, as before
        handed, cst["gemini_handed_why"] = set(), "COULD NOT LOOK at %s: %s" % (DESKTOP_CLAIMS, _one(e, 200))
    room.update(ok=ok, why=why, desktop_ok=desk_ok, desktop_why=desk_why or "", desktop_takes=set(takes),
                desktop_landed=landed, desktop_handed_back=set(handed))
    cst["gemini_last"] = {"at": now, "ok": ok, "why": why, "desktop_ok": desk_ok, "desktop_why": desk_why or ""}
    return room


def desktop_takes(path=None, now=None):
    """-> the ledger items that the Work Desktop worker has an open take on: a `take` line of its claims file with no
    `end` of the same claim (a whole job's key whole_job:<ITEM>-<hex> names its item), taken within DESKTOP_TAKE_LIVE_S.
    A selftest reads none."""
    from datetime import datetime
    import list_dispatch as LD
    import test_process

    now = time.time() if now is None else now
    if path is None:
        if test_process.under_test():
            return set()
        path = os.path.join(LD.REPO, DESKTOP_CLAIMS)
    if not os.path.exists(path):
        return set()
    open_takes = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            ticket, cid = rec.get("ticket"), rec.get("claim_id")
            if not ticket:
                continue
            if rec.get("event") == "take":
                try:
                    at = datetime.fromisoformat(str(rec.get("time")).replace("Z", "+00:00")).timestamp()
                except ValueError:
                    at = None       # a take with no readable time counts: it may be live
                if at is not None and now - at > DESKTOP_TAKE_LIVE_S:
                    continue
                open_takes.setdefault(ticket, set()).add(cid)
            elif rec.get("event") == "end":
                held = open_takes.get(ticket) or set()
                if cid:
                    held.discard(cid)
                elif rec.get("outcome") != "handed_back" and held:
                    held.pop()
                if not held:
                    open_takes.pop(ticket, None)
    out = set()
    for ticket in open_takes:
        name = ticket[len("whole_job:"):] if ticket.startswith("whole_job:") else None
        out.add(name.rsplit("-", 1)[0] if name else ticket)
    return out


def desktop_handed_back(path=None):
    """-> the ledger items whose last end of the Work Desktop worker in its claims file is `handed_back` (a whole job's
    key whole_job:<ITEM>-<hex> names its item): the worker asked for something that only Archmagi has (the account
    plan, the control store, a systemd unit). A selftest reads none."""
    import list_dispatch as LD
    import test_process

    if path is None:
        if test_process.under_test():
            return set()
        path = os.path.join(LD.REPO, DESKTOP_CLAIMS)
    if not os.path.exists(path):
        return set()
    st = os.stat(path)
    key = (path, st.st_mtime_ns, st.st_size)       # the router asks once per offer: one read per change of the file
    if _HANDED_BACK_CACHE.get("key") == key:
        return set(_HANDED_BACK_CACHE["value"])
    last = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            ticket = rec.get("ticket")
            if not ticket or rec.get("event") != "end":
                continue
            name = ticket[len("whole_job:"):] if ticket.startswith("whole_job:") else None
            last[name.rsplit("-", 1)[0] if name else ticket] = rec.get("outcome")
    value = {iid for iid, outcome in last.items() if outcome == "handed_back"}
    _HANDED_BACK_CACHE.update(key=key, value=frozenset(value))
    return value


_HANDED_BACK_CACHE = {}


def desktop_landed(path=None):
    """-> {key: epoch of its landing or None} for each ticket or whole job whose last claim of the Work Desktop worker
    ended `landed` (its work is on origin/main): the key is the whole job's attempt (a `whole_job:<attempt>` ticket) or
    the ticket's own id. A later `take` of the key opens it again. A selftest reads none."""
    from datetime import datetime
    import list_dispatch as LD
    import test_process

    if path is None:
        if test_process.under_test():
            return {}
        path = os.path.join(LD.REPO, DESKTOP_CLAIMS)
    if not os.path.exists(path):
        return {}
    landed = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            ticket = rec.get("ticket")
            if not ticket:
                continue
            key = ticket[len("whole_job:"):] if ticket.startswith("whole_job:") else ticket
            if rec.get("event") == "take":
                landed.pop(key, None)
            elif rec.get("event") == "end" and rec.get("outcome") == "landed":
                try:
                    landed[key] = datetime.fromisoformat(str(rec.get("time")).replace("Z", "+00:00")).timestamp()
                except ValueError:
                    landed[key] = None
    return landed


def landed_on_desktop(iid, rec, landed):
    """-> True when the Work Desktop worker landed this sent job's work: its whole job's attempt landed (the attempt is
    unique to the send), or its ticket landed after the send."""
    if rec.get("attempt") in landed and rec.get("attempt"):
        return True
    at = landed.get(iid)
    return at is not None and at >= float(rec.get("at") or 0)


def gemini_slots_held(recs, landed=None):
    """-> (Archmagi's, the Work Desktop's) count of Gemini slots held by `sent` records. A job on the Work Desktop never
    holds an Archmagi slot; one that its worker landed holds none of its own machine's either."""
    from gemini_lane import WORK_DESKTOP

    arch = desk = 0
    for iid, x in (recs or {}).items():
        if x.get("state") != "sent" or not str(x.get("kind") or "").startswith("gemini"):
            continue
        if not x.get("host"):
            arch += 1
        elif x.get("host") == WORK_DESKTOP and not landed_on_desktop(iid, x, landed or {}):
            desk += 1
    return arch, desk


def gemini_guardian_held(recs):
    """-> the count of `sent` Gemini records that run on Guardian (stored host `SteveDesktop`): each holds one of
    Guardian's own slots (`ticket_lane.gemini_guardian_max_live`), none of Archmagi's."""
    from whole_jobs import STEVE

    return sum(1 for x in (recs or {}).values() if x.get("state") == "sent" and x.get("host") == STEVE
               and str(x.get("kind") or "").startswith("gemini"))


def gemini_holds_doc(lane=None, now=None, binds=None):
    """-> {"schema": 1, "at", "holds": [ticket ids], "router_binds", "router_why"}: the lane's Gemini jobs that run on
    Archmagi now (state sent, a Gemini kind, no host), and whether the router's plan binds the lanes (router.binds;
    binds: a reader of the switch, default the control store). The Work Desktop worker reads it through
    `work_desktop_door.sh gemini-holds`, takes none of the holds, and while the router binds takes no ticket by its own
    pick, marked or unmarked. Raises when the lane state cannot be read (the door then says COULD NOT LOOK)."""
    import list_dispatch as LD

    lane = saved_status() if lane is None else lane
    holds = sorted(iid for iid, r in (lane.get("items") or {}).items()
                   if r.get("state") == "sent" and str(r.get("kind") or "").startswith("gemini") and not r.get("host"))
    on, why = LD.router_binds_on({"router_binds": binds} if binds is not None else None)
    return {"schema": 1, "at": time.time() if now is None else now, "holds": holds, "router_binds": on,
            "router_why": why}


def desktop_room_refusal(cfg, fx, now):
    """-> why the Work Desktop's Gemini worker takes no whole job now, else None: its published room
    (gemini_worker.py writes whole_job_room.json every 15 minutes; gemini_lane.desktop_room) and its load line
    (whole_jobs.room_refusal). A selftest reads fx["gemini_desktop_room"], else no room."""
    import gemini_lane as GL
    import list_dispatch as LD
    import test_process
    from whole_jobs import room_refusal

    if "gemini_desktop_room" in fx:
        reading = fx["gemini_desktop_room"]()
    elif test_process.under_test():
        return "a selftest reads no Work Desktop room"
    else:
        reading = GL.desktop_room(LD.REPO, now)
    return room_refusal(cfg or {}, reading)


def desktop_refuses(iid, it):
    """-> why the Work Desktop takes no whole job of this ticket, else None. Its worker has no game and works pipeline
    files offline (whole_jobs.place, LD.switch_refuses): no mod's work, no mod's files, no game home, no reading that
    could not be made, nothing beyond offline work, and no Stage 3 build (two came back 'asks for a live game',
    2026-12-06)."""
    it = it or {}
    mw = it.get("mod_work") or {}
    if (it.get("needs") or "offline") != "offline":
        return "it takes offline work only (this ticket needs %s)" % it.get("needs")
    if str(iid).startswith(MATURATION_BUILD_PREFIX):
        return "it takes no Stage 3 build"
    if dispatch_owned(iid, it):
        return "it takes no item the Maturation Pipeline's Dispatch step filed (that step starts it)"
    if mw.get("unreadable"):
        return "it takes no ticket whose mod could not be read"
    if mod_item(it) or mw.get("names") or str(it.get("home") or "").startswith("game:"):
        return "it takes offline pipeline work, never a mod's or a game's"
    try:
        handed = desktop_handed_back()
    except (OSError, ValueError):       # unread: the Work Desktop is not refused for it, as before
        handed = set()
    if iid in handed:
        return ("its worker handed this ticket back (it asked for what only Archmagi has: the account plan, the "
                "control store, a systemd unit)")
    return None


def gemini_order_fit(iid, it, rec, now, with_check=False):
    """-> True for a ticket ordered to Gemini that no Gemini starter takes today: no outcome check (the Work Desktop
    worker's marked-ticket pass takes a ticket with a check, and hands back one without), offline work, not a Stage 3
    build (maturation_dispatch sends those), not claimed or parked or in a live run's hands, and no try yet, a void
    try, or fewer than ticket_lane.gemini_tries Gemini tries that left it open. with_check: the ticket has a check that fails now
    instead (plan() asks this only while the Work Desktop cannot take such a ticket)."""
    it = it or {}
    if str(it.get("provider") or "").strip().lower() != "gemini":
        return False
    if with_check:
        if not it.get("effect") or it.get("verdict") != "fails":
            return False
    elif it.get("effect"):
        return False
    if dispatch_owned(iid, it) or (it.get("needs") or "offline") != "offline":
        return False
    if it.get("claimed") or gemini_park(it, now):
        return False
    state = (rec or {}).get("state")
    if state in (None, "void_seen"):
        return True
    return (state == "whole_returned" and rec.get("kind") == "gemini"
            and int(rec.get("gemini_failed") or 0) < CS.setting("ticket_lane.gemini_tries"))


def ordered_gemini_with_check(it):
    """-> True for a ticket ordered to Gemini that has an outcome check."""
    return str((it or {}).get("provider") or "").strip().lower() == "gemini" and bool((it or {}).get("effect"))


def gemini_fit(it, rec, kind, rx, now):
    """-> True for a ticket that Gemini first takes: every ticket that the lane gives Codex (eligible(): a build whose
    check runs a selftest or an acceptance script, or a blind review of new machinery whose title names its files; its
    check fails now, offline work, not parked), with no provider order and no graphics, and no try yet, a void try, or
    fewer than ticket_lane.gemini_tries Gemini tries that did not make its check hold. The owner's order of 2026-12-05: "Shift our
    codex work to Gemini work, except for graphics of course." """
    if str((it or {}).get("provider") or "").strip() or kind not in ("build", "review") or graphics(it):
        return False
    if kind == "review":
        import new_machinery_review as NMR
        if not NMR.parse_title(str((it or {}).get("title") or ""))[0]:
            return False
    if not eligible(it, rx, now)[0]:
        return False
    state = rec.get("state")
    if state in (None, "void_seen"):
        return True
    return (state == "whole_returned" and rec.get("kind") == ("gemini-review" if kind == "review" else "gemini")
            and int(rec.get("gemini_failed") or 0) < CS.setting("ticket_lane.gemini_tries"))


def mod_builds_only_on(fx=None):
    """-> (on, why): the control store's switch MOD_BUILDS_ONLY (`./pipe settings`; its first row ships on). A switch
    that cannot be read is off, with its cause: the lane keeps today's routes, as gemini_first_on does."""
    fx = fx or {}
    try:
        if "claude_for_mod_builds" in fx:
            value = fx["claude_for_mod_builds"]()
        else:
            import control_settings as S
            value = S.setting(MOD_BUILDS_ONLY)
    except Exception as e:  # noqa: BLE001 - an unread switch keeps today's routes, by name
        return False, "COULD NOT LOOK at the switch %s (%s: %s): today's routes" % (
            MOD_BUILDS_ONLY, type(e).__name__, _one(e, 200))
    if value is True:
        return True, "on"
    return False, "the switch %s is off: today's routes" % MOD_BUILDS_ONLY


def claude_keeps(iid, it):
    """-> why a Claude run may start on this list ticket while MOD_BUILDS_ONLY is on, else None. Pure. The cases of the
    order: the readiness list of an advancing mod marks it BLOCKS; an operations alarm; a broken live promise; a
    provider order; Gemini's tries failed (after_gemini); live work (it needs more than offline work); graphics. A live
    game that a judge or a live check takes is the caller's (list_dispatch._decide: game)."""
    import work_bundle as WB

    it = it or {}
    if it.get("blocks"):
        return "the readiness list of the advancing mod %s marks it BLOCKS" % it["blocks"]
    if WB.URGENT_OPS_RX.match(str(iid or "")):
        return "an operations alarm"
    if it.get("live_broken"):
        return "its live promise is broken (%s)" % _one(it["live_broken"], 120)
    provider = str(it.get("provider") or "").strip().lower()
    if provider:
        return "it is ordered to %s" % provider
    if it.get("after_gemini"):
        return it["after_gemini"]
    needs = it.get("needs") or "offline"
    if needs != "offline":
        return "it needs %s; Gemini takes offline work only" % needs
    if graphics(it):
        return "graphics keep their route"
    return None


def gemini_list_fit(iid, it, rec, now):
    """-> True for a list ticket that Gemini takes first while MOD_BUILDS_ONLY is on and gemini_fit() does not: no case
    of claude_keeps(), not a mod's work, not a fresh-reader ticket (offer_gemini) or a machinery review (its own
    routes), its check fails or cannot look or it has no check, no route, judge or lane cause as its next step, not
    parked, held, off, claimed or its filer's own; and no try yet, a void try, or fewer than ticket_lane.gemini_tries Gemini
    tries that left the ticket open."""
    import fresh_reader as FR
    import list_shape as LS

    it = it or {}
    if claude_keeps(iid, it) or mod_item(it) or (it.get("mod_work") or {}).get("unreadable") or FR.is_reader(it):
        return False
    if kind_of(it) == "review" or it.get("verdict") == "holds":
        return False
    if it.get("claimed") or it.get("route") or it.get("judge") or it.get("lane_cause") is not None:
        return False
    if gemini_park(it, now) or LS.filer_owns(it):
        return False
    state = (rec or {}).get("state")
    if state in (None, "void_seen"):
        return True
    return (state == "whole_returned" and rec.get("kind") == "gemini"
            and int(rec.get("gemini_failed") or 0) < CS.setting("ticket_lane.gemini_tries"))


def list_brief(iid):
    """-> the brief of a Gemini job on a list ticket under MOD_BUILDS_ONLY: GEMINI_LIST_BRIEF with the two tests of
    CLAUDE.md, Touching code has a cost (brief_new.LINES test1, fixer_rule.text) and the fresh-reader line."""
    import brief_new as BN
    import fixer_rule as FRULE

    return GEMINI_LIST_BRIEF.format(item=iid, test1=BN.LINES["test1"], test2=FRULE.text(), reader=FRULE.READER_LINE)


def after_gemini(facts, cst):
    """-> facts where each ticket with ticket_lane.gemini_tries failed Gemini tries carries `after_gemini`: the Claude lane gives
    it an Opus run (list_dispatch.decide), never the Sonnet run that its test check would pick."""
    items = facts.get("items")
    recs = (cst or {}).get("items") or {}
    marked = {iid: rec for iid, rec in recs.items()       # a review's tries go to Codex's review route instead
              if int(rec.get("gemini_failed") or 0) >= CS.setting("ticket_lane.gemini_tries") and items and iid in items
              and kind_of(items[iid]) != "review"}
    if not marked:
        return facts
    f = dict(facts)
    f["items"] = dict(items)
    for iid, rec in marked.items():
        f["items"][iid] = dict(items[iid], after_gemini="%d Gemini tries did not make its check hold (the last: %s): "
                               "an Opus run takes it with what Gemini tried (the ticket's GEMINI LANE note)"
                               % (int(rec["gemini_failed"]), _one(rec.get("why"), 200)))
    return f


def offer_gemini(cfg, cst, out, facts, now, available, gemini=None):
    """Send fresh reads to Gemini. gemini: gemini_room()'s reading when the Gemini-first rule is on: a read then also
    needs Gemini's leave line and a Gemini slot. None: today's offer."""
    import fresh_reader as FR
    import list_dispatch as LD

    lane = lane_cfg(cfg)
    if not lane.get("gemini") or facts.get("paused") or facts.get("router_routes") is not None or not available():
        return      # router.binds: a fresh read goes where the plan gives it
    over, _, unread = LD.machine_load(cfg, facts.get("load"), facts.get("cores"))
    if over or unread or facts.get("runs") is None:
        return
    records = cst.get("items") or {}
    live = sum(r.get("state") == "sent" for r in records.values()) + len(out["send"])
    for iid, item in (facts.get("items") or {}).items():
        if live >= int(lane.get("max_live", 2)):
            break
        if iid in out["take"] or iid in records or not FR.is_reader(item) or gemini_park(item, now):
            continue
        if iid in (facts.get("bundle_recovery_items") or ()):
            continue
        run = facts["runs"].get(iid) or {}
        if item.get("claimed") or run.get("live") or run.get("bundle") or item.get("needs") not in (None, "offline"):
            continue
        if item.get("verdict") != "fails":
            continue
        if cst.get("gemini_quota"):
            out["take"].append(iid)
            out["rows"].append({"item": iid, "decision": "gemini_waits",
                                "why": "the shared Gemini account reported quota exhaustion"})
            continue
        if gemini is not None:      # the rule's pacing and slots: a read that Gemini cannot take stays with Claude
            if not gemini.get("ok") or gemini["live"] >= gemini["max_live"]:
                continue
            gemini["live"] += 1
        live += 1
        out["take"].append(iid)
        out["send"].append(iid)
        out["kinds"][iid] = "gemini-read"
        out["rows"].append({"item": iid, "decision": "gemini_send", "why": "Archmagi has room for a fresh Gemini read"
                            + ("; %s" % _one(gemini.get("why"), 160) if gemini is not None else "")})


def mod_facts(iid, now, build_mod, *, provider="codex", model=None, ordered_fix=None):
    """-> hand_facts of `iid` for a queued job's dispatch, pickup or run. Mod work that the Maturation tick sent
    (build_mod) is not a ticket launch: the ticket lane's family switch does not decide it, as at send (a50812467b93).
    Without this the send was taken and the job then sat `queued for room (OFF (family:list_dispatch ...))`
    (ExplosiveKnockback and WreckedMachines, 11:39 AM PST 2026-12-11). The mod's own switch, the detached family and
    the pauses still decide."""
    import list_dispatch as LD

    order_kw = {"ordered_fix": ordered_fix} if ordered_fix else {}
    facts = hand_facts(iid, now, provider=provider, model=model, **order_kw)
    item = (facts.get("items") or {}).get(iid)
    if build_mod and item and ("family:%s" % LD.FAMILY) in str(item.get("off") or ""):
        facts = hand_facts(iid, now, families=("detached",), provider=provider, model=model, **order_kw)
    return facts


def hand_facts(iid, now, families=None, *, provider="codex", model=None, ordered_fix=None):
    """The hand door needs one item, even if it has no automatic lane check. families: see list_dispatch._off."""
    import detached_helper as DH
    import list_dispatch as LD
    import model as ledger_model
    import mod_work as MW
    import start_check as SC
    import work_bundle as WB

    items = SC.read_items()
    it = items.get(iid)
    if it is None or it.state in LD.CLOSED:
        return {"items": {}, "runs": {}}
    known = MW.mods() | set(LD._mods())
    mw = MW.reading(it, known, ledger_model.ITEMS)
    mod = mw.get("mod")
    work = LD.work_of(it, mw)
    order_kw = {"ordered_fix": ordered_fix} if ordered_fix else {}
    off, unreadable = LD._off(iid, mod, work, families=families, provider=provider, model=model, **order_kw)
    held = LD.held_work(it, known, ledger_model.ITEMS, **order_kw)
    def unit_live(unit):
        rec = DH.read_record(unit)
        return rec is None or DH.live_status(rec) in ("launching", "running")

    bundle = WB.overlay({}, {iid: {}}, WB.all_bundles(), live=unit_live)
    run = bundle.get(iid) or {}
    load = LD.load_now()
    return {"items": {iid: dict(SC.facts(items, it, now), title=it.title, effect=it.effect, mod=mod,
                                off=off or LD._paused(now), off_unreadable=unreadable, held=held,
                                needs=it.needs, home=work["home"], group=work["group"], mod_work=mw,
                                provider=getattr(it, "provider", None), claimed=ledger_model.lease_status(it, now) == "live")},
            "runs": {iid: dict(run, live=DH.item_held(iid) or run.get("live"))},
            "load": load.value if load.ok else None, "cores": os.cpu_count()}


def send(iid, brief="", sandbox=None, *, provider="codex", model=None, effort=None, cfg=None, fx=None, now=None,
         routed=False, host=None, build_mod=None, sealed_steward=None, game=None, wake_on_end=False, ordered_fix=None):
    """Share the applied tick's lock and persist the same lane record."""
    import list_dispatch as LD

    fx = fx or {}
    cfg = cfg if cfg is not None else LD.load_cfg()
    now = time.time() if now is None else now
    path = os.path.join(LD.sdir(), "state.json")

    def refuse(why):
        return {"item": iid, "decision": "refused", "why": why}

    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", iid):
        return refuse("give a ledger item ID")
    if sandbox and sandbox not in SANDBOXES:
        return refuse("sandbox must be one of " + ", ".join(SANDBOXES))
    import effort as EF
    import gemini_lane as GL
    if provider not in ("codex", "gemini"):
        return refuse("choose codex or gemini")
    if provider == "gemini":
        if model and GL.is_claude_model(model):
            if not GL.usable_model(model):
                return refuse("agy work requires a gemini- or claude- model listed by 'agy models' (effort.py gemini names: %s)"
                              % EF.valid_model_names("gemini"))
        else:
            rm, reff, rerr = EF.resolve_model("gemini", model, effort)
            if rerr and (not model or not GL.usable_model(model)):
                return refuse(rerr)
            if not rerr:
                model, effort = rm, reff
            elif not GL.usable_model(model):
                return refuse("agy work requires a gemini- or claude- model listed by 'agy models' (effort.py gemini names: %s)"
                              % EF.valid_model_names("gemini"))
    elif model is not None or effort is not None:
        rm, reff, rerr = EF.resolve_model("codex", model, effort)
        if rerr:
            return refuse(rerr)
        model, effort = rm, reff
    with open(os.path.join(LD.sdir(), "tick.lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            st = LD.saved_status("state.json") if routed else LD._read(path, {})
        except FileNotFoundError:
            st = {}
        cst = st.setdefault("codex_lane", {})
        recs = cst.setdefault("items", {})
        rec = recs.get(iid) or {}
        if routed and rec.get("direct") and rec.get("state") == "sent" and not rec.get("request"):
            if rec.get("host"):
                sync_host_results({"items": {iid: rec}}, fx.get("codex_remote_read"), now=now)
            if sent_alive(rec, fx.get("codex_alive") or unit_alive) is False:
                rec.update(state="whole_returned", why="the host confirmed the unit ended or never started")
                LD._write(path, st)
        if rec.get("state") in ("queued", "sent", "built", "landing"):
            return refuse("the lane already holds this item (%s)" % rec["state"])
        order_kw = {"ordered_fix": ordered_fix} if ordered_fix else {}
        facts = fx["facts"](st) if "facts" in fx else hand_facts(iid, now, provider=provider, model=model, **order_kw)
        item = (facts.get("items") or {}).get(iid)
        if (build_mod and "facts" not in fx and item
                and ("family:%s" % LD.FAMILY) in str(item.get("off") or "")):
            # mod work that the Maturation tick sends: the ticket lane's family switch does not decide it
            facts = hand_facts(iid, now, families=("detached",), provider=provider, model=model, **order_kw)
            item = (facts.get("items") or {}).get(iid)
        if not item:
            return refuse("no open ledger item")
        order = item.get("provider")
        if order and order != provider:
            return refuse("the ticket is ordered to %s" % order)
        if routed:
            from whole_jobs import refusal
            reason = refusal(facts, iid, provider, now, model=model, host=host, build_mod=build_mod)
        elif provider == "gemini":
            reason = gemini_park(item, now, manual=True)
        else:
            reason = item.get("held") or item.get("off_unreadable") or item.get("off") or parked(item, now)
        if reason or item.get("claimed"):
            return refuse(reason or "the ticket has a live lease")
        runs = facts.get("runs")
        if runs is None or any((runs.get(iid) or {}).get(k) for k in ("live", "bundle")):
            return refuse("the item is in a live run or the run records could not be read")
        if routed:
            from whole_jobs import ARCH, STEVE, fleet_runs, missing_provider_refusal, owned_paths, read_room
            if host not in (None, ARCH, STEVE) and (provider != "gemini" or host != GL.WORK_DESKTOP):
                return refuse("choose Archmagi or Guardian, or Work Desktop for Gemini")
            records, _ = (fx.get("whole_records") or fleet_runs)()
            if any(r["item"] == iid and r["status"] == "running" for r in records):
                return refuse("another whole job is running this ticket")
            room_fn = fx.get("whole_room") or read_room
            dispatch_fx = dict(fx)
            if host is not None:
                try:
                    reading = room_fn(host, provider)
                except (OSError, ValueError, subprocess.SubprocessError):
                    reading = None
                else:
                    perm = missing_provider_refusal(host, provider, reading, needs=item.get("needs") or "offline")
                    if perm:
                        return refuse(perm)
                    dispatch_fx["whole_room"] = (
                        lambda h, p, _h=host, _p=provider, _r=reading, _f=room_fn: _r if (h, p) == (_h, _p) else _f(h, p)
                    )
            try:
                paths = owned_paths(iid, brief)
            except ValueError as exc:
                return refuse(str(exc))
            queue_routed(cst, iid, provider, model, host, now, brief=brief, sandbox=sandbox, paths=paths,
                         build_mod=build_mod, effort=effort, sealed_steward=sealed_steward,
                         game=game, wake_on_end=wake_on_end, **order_kw)
            persist = lambda: LD._write(path, st)
            persist()
            try:
                dispatch_queued(cfg, cst, iid, facts, now, dict(dispatch_fx, persist_lane=persist))
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                recs[iid]["why"] = f"COULD NOT LOOK: routed job pickup: {exc}"
            persist()
            rec = recs[iid]
            pending = rec["state"] == "sent"
            detail = "the selected machine confirms pickup" if pending else "a permitted machine has room"
            return dict(item=iid, decision="queued", why=f"queued, starts when {detail}. {rec['why']}",
                        host=(rec.get("host") or ARCH) if pending else host,
                        attempt=rec.get("attempt"), unit=rec.get("unit"))
        else:
            over, why, _ = LD.machine_load(cfg, facts.get("load"), facts.get("cores"))
            if over:
                return refuse(why)
        if provider == "codex":
            allowed, share_why = share((fx.get("codex_advice") or (lambda: read_item_advice(item)))())
            if not allowed:
                return refuse(share_why)
        out = {"send": [iid], "land": [], "rows": [{"item": iid, "why": "whole item sent by hand"}],
               "hand": {"whole": True, "brief": brief, "sandbox": sandbox, "provider": provider, "model": model,
                        **({"effort": effort} if effort else {}),
                        **({"account": GL.pool_of(model)} if provider == "gemini" else {})}}
        if provider == "gemini":
            from fresh_reader import is_reader
            out["kinds"] = {iid: "gemini-read" if is_reader(item) else "gemini"}

        execute(cfg, cst, out, facts, now, dict(fx, persist_lane=lambda: LD._write(path, st)))
        LD._write(path, st)
        return out["rows"][0]


def queue_routed(cst, iid, provider, model, host, now, *, brief="", sandbox=None, paths=None, build_mod=None,
                 effort=None, sealed_steward=None, game=None, wake_on_end=False, ordered_fix=None):
    """Write one routed whole-job request in the lane state (`queued`, waiting for pickup): the record that `send`
    (`work_router.py send`) writes, and that the ticket lane writes for a ticket the router's plan gave to Gemini or
    Codex (list_dispatch.router_sends). dispatch_queued picks it up; every applied tick tries it again. -> the record."""
    import effort as EF
    import gemini_lane as GL

    if provider == "gemini":
        if not (model and GL.is_claude_model(model) and GL.usable_model(model)):
            rm, reff, rerr = EF.resolve_model("gemini", model, effort)
            if rerr is None:
                model, effort = rm, reff
            elif model is None:
                model, effort = EF.route_start("gemini", 1)
    elif provider == "codex":
        rm, reff, rerr = EF.resolve_model("codex", model, effort)
        if rerr is None:
            model, effort = rm, reff
    pool = GL.pool_of(model) if provider == "gemini" else "codex"
    request = dict(brief=brief, sandbox=sandbox, provider=provider, model=model, account=pool,
                   preferred=host, paths=list(paths or ()))
    if ordered_fix:
        request["ordered_fix"] = ordered_fix
    if build_mod:       # a Stage 3 build of this mod: never placed on the Work Desktop (whole_jobs.place)
        request["build_mod"] = build_mod
    if effort:          # named effort from router or climb (Codex: model_reasoning_effort; Gemini's is in its model id)
        request["effort"] = effort
    if sealed_steward:  # blind cycle's sealed Steward's decisions (written to {job}/steward_decisions.sealed.md, never prompt.md)
        request["sealed_steward"] = sealed_steward
    if game:            # Archmagi game instance claimed via game_lock.py for an in-game/bridge whole job
        request["game"] = game
    if wake_on_end:     # post run_end_wake on job end (same as Claude drivers)
        request["wake_on_end"] = True
    recs = cst.setdefault("items", {})
    recs[iid] = dict(state="queued", why="waiting for pickup", at=now, queued_at=now, direct=True,
                     whole=True, request=request)
    return recs[iid]


def withdraw(iid, why="", *, dry_run=False, fx=None, now=None):
    """Remove a queued routed whole-job request that has no attempt, under tick.lock."""
    import list_dispatch as LD
    from whole_jobs import ARCH, change_file_block

    fx = fx or {}
    now = time.time() if now is None else now
    directory = LD.sdir()
    path = os.path.join(directory, "state.json")

    def refuse(reason):
        return {"item": iid, "decision": "refused", "why": reason}

    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", iid or ""):
        return refuse("give a ledger item ID")
    with open(os.path.join(directory, "tick.lock"), "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            st = LD.saved_status("state.json")
        except FileNotFoundError:
            return refuse("no queued whole-job request for this item")
        cst = st.get("codex_lane")
        if cst is None:
            return refuse("no queued whole-job request for this item")
        if not isinstance(cst, dict) or not isinstance(cst.get("items", {}), dict):
            raise ValueError("the dispatcher state has an invalid Codex lane")
        recs = cst.setdefault("items", {})
        rec = recs.get(iid)
        if not isinstance(rec, dict):
            return refuse("no queued whole-job request for this item")
        state = rec.get("state")
        if state != "queued":
            if state == "sent":
                host = rec.get("host") or ARCH
                ref = rec.get("attempt") or rec.get("unit") or "unknown attempt"
                return refuse(f"cannot withdraw: item is in state 'sent' ({ref} on {game_names.show_machine(host)}), not queued")
            return refuse(f"cannot withdraw: item is in state '{state}', not queued")
        request = rec.get("request")
        if not (rec.get("direct") and isinstance(request, dict)):
            return refuse("cannot withdraw: lane record is not a queued whole-job request")
        if rec.get("attempt") or rec.get("unit"):
            ref = rec.get("attempt") or rec.get("unit")
            return refuse(f"cannot withdraw: queued item already has an attempt ({ref})")
        provider = request.get("provider") or "codex"
        preferred = request.get("preferred")
        paths = list(request.get("paths") or [])
        reason = (why or "").strip() or "withdrawn by hand"
        if dry_run:
            host_note = f" (host {preferred})" if preferred else ""
            files_note = f" and return {len(paths)} owned file(s)" if paths else ""
            return dict(
                item=iid,
                decision="would_withdraw",
                why=f"would withdraw queued {provider} request{host_note}{files_note}",
                provider=provider,
                host=preferred,
                paths=paths,
            )
        if paths:
            (fx.get("routed_files") or change_file_block)(iid, paths, False)
        recs.pop(iid)
        entry = {
            "item": iid,
            "at": now,
            "why": reason,
            "provider": provider,
            "preferred": preferred,
            "queued_at": rec.get("queued_at"),
            "prior_why": rec.get("why"),
            "paths_returned": paths,
        }
        cst.setdefault("withdrawn", []).append(entry)
        LD._write(path, st)
        return dict(
            item=iid,
            decision="withdrawn",
            why=reason,
            provider=provider,
            host=preferred,
            paths_returned=paths,
        )


# ---- the work unit --------------------------------------------------------------------------------------------------

PROMPT = """You are a Codex builder for RimMandrake, in a scratch clone that is yours alone ({clone}).
Make this list ticket's outcome check hold, by a real fix of what the ticket asks.

Ticket: {item}
Title: {title}
Its outcome check (run from the clone's root): {check}
What the check prints now (it fails): {out}

Rules:
- Read the check first, then the code it exercises, and the boundary page under design/specs/ that names that code.
- Tests first: if the check's test is missing a case the ticket names, add it and see it fail before you fix.
- Fix the cause in the code. Never weaken, skip or delete a test or a check to make it pass.
- Run the check until it passes: {check_cmd}
- Never run ./publish, git commit, git push or any rimflow / cli.py command, and never write the ledger
  (infrastructure/state/). The Claude run that reads your work lands it.
- Never touch real pipeline state: work only inside this clone. The state paths in your environment point at a sandbox.
- End with a short plain summary: what you changed, why, and the check's last line.
"""


def codex_prompt(job, clone, job_dir=None):
    if job.get("whole"):
        return ("You are Codex and own the whole RimMandrake item {item} in {clone}.\n"
                "{title}\nOutcome check: {effect}\n\n{brief}\n\n"
                "Read CLAUDE.md first. Plan the work, see your tests fail before the fix, run the checks, "
                "and land each finished unit with ./publish -m <subject> <explicit paths>. Use rimflow "
                "note or close --sha for this item and file any faults and required fresh reviews. "
                "Never start Claude or use force push, stash, merge or rebase. Honor owner holds, "
                "./pipe stops and the owner's acts. Keep the game out of fullscreen and focus. "
                "Before a new unit or publication run python3 src/RimMandrake/rimflow/control.py hook "
                "and follow its stop order. "
                "After each publication append local time, the change and its sha to {job_dir}/progress.md. "
                "Return a short summary of what landed, what is left, and anything you could not read."
                ).format(clone=clone, job_dir=job_dir, **job)

    eff = job.get("effect") or ""
    return PROMPT.format(clone=clone, item=job.get("item"), title=job.get("title") or "-", check=eff,
                         out=_one(job.get("out"), 1500) or "(nothing)",
                         check_cmd=eff[4:] if eff.startswith("cmd:") else eff)


def clone_name(iid, job, now=None):
    """-> the `cx-` scratch clone name of one job: the ticket id's first 30 characters, a short hash of the whole id and
    its job, and the second. The hash keeps apart two sends of one tick whose ids share the first 30 characters (the
    outside-review reads of 2026-12-08 shared one name and all but one ended void at each tick)."""
    import hashlib
    tag = hashlib.sha1(("%s|%s" % (iid, job)).encode("utf-8")).hexdigest()[:8]
    return "cx-%s-%s-%d" % (re.sub(r"[^a-z0-9]+", "-", iid.lower())[:30].strip("-"), tag,
                            int(time.time() if now is None else now))


def make_clone(iid, job, *, fetch=False):
    name = clone_name(iid, job)
    argv = [sys.executable, os.path.join(UTILS, "scratch_clone.py"), "clone", "codex lane " + iid,
            "--name", name, "--slim"]
    if fetch:
        argv.append("--fetch")
    r = subprocess.run(argv, capture_output=True, text=True, timeout=GIT_TIMEOUT_S,
                       stdin=subprocess.DEVNULL, cwd=REPO, env=dict(os.environ, RM_SEAT=os.environ.get("RM_SEAT") or "BENCH"))
    path = (r.stdout or "").strip().splitlines()[-1:] if r.returncode == 0 else []
    if not path or not os.path.isdir(path[0]):
        raise RuntimeError("scratch_clone.py clone exit %s: %s" % (r.returncode, _one(r.stderr or r.stdout, 300)))
    return path[0]


def clone_of(job_dir):
    """-> the scratch clone path that work() wrote in the job folder (file `clone`), else None."""
    try:
        with open(os.path.join(job_dir or "", "clone"), encoding="utf-8") as f:
            return f.read().strip() or None
    except OSError:
        return None


def free_job_clone(job_dir):
    """Free the clone of a try whose unit was killed before its result (work() never reached its own free_clone).
    The clone's changes go to <job>/patch.diff first, unless a patch is there already; a diff that cannot be made is
    said in <job>/free.txt, and the clone is freed all the same: the try is void, and its job folder keeps the answer
    and the events. Never raises."""
    clone = clone_of(job_dir)
    if not clone or not os.path.isdir(clone):
        return
    why = "freed"
    try:
        patch = os.path.join(job_dir, "patch.diff")
        if not os.path.exists(patch):
            make_diff(clone, patch)
    except Exception as e:  # noqa: BLE001 - the clone goes all the same; the folder says why no patch
        why = "freed with no patch: %s: %s" % (type(e).__name__, _one(e, 300))
    free_clone(clone)
    try:
        with open(os.path.join(job_dir, "free.txt"), "w", encoding="utf-8") as f:
            f.write("%s %s\n" % (why, clone))
    except OSError:
        pass


def free_clone(clone):
    """Delete a Codex scratch clone (a `cx-` folder under a scratch root). The patch and the answer live in the job
    folder, so the clone is dead weight; left behind, its staged files read as stranded work to the pool alarm."""
    if clone and os.path.basename(clone.rstrip("/")).startswith("cx-") and os.path.isdir(os.path.join(clone, ".git")):
        shutil.rmtree(clone, ignore_errors=True)


def return_whole_clone(clone, job_dir, iid, returner=None):
    """A whole run's clone goes back when the run ends, its work saved first: job_clone_return.return_clone bundles
    every commit no remote has and every changed, untracked or ignored file into the run store, then deletes the clone,
    and keeps it, with the reason, on any doubt (a live process, a job unit, a Git operation, a failed save). A kept
    clone waits for the pool reaper. -> its receipt; never raises, so the result is still written. Before this, every
    whole run kept its clone for the reaper's 24 h: on 2026-12-03 five ended whole jobs held 13.5 GB of SteveDesktop's
    80 GB work disk and its pool read SHORT (LIVE_RESTORE_RM_POOL_ROOM)."""
    try:
        if returner is None:
            import job_clone_return as JCR
            from pathlib import Path

            return JCR.return_clone(clone, Path(job_dir).resolve(), item=iid)
        return returner(clone, job_dir, iid)
    except Exception as e:  # noqa: BLE001 - the result must be written; the clone stays for the reaper
        return {"status": "kept", "reason": "the return failed: %s: %s" % (type(e).__name__, _one(e, 300))}


def make_diff(clone, path):
    """-> the patch text (also written to path): every change in the clone against its HEAD, new files included."""
    subprocess.run(["git", "-C", clone, "add", "-A", "--", ".", ":!**/__pycache__/**"], check=True,
                   capture_output=True, timeout=GIT_TIMEOUT_S)
    r = subprocess.run(["git", "-C", clone, "diff", "--cached", "--binary", "HEAD"], check=True, capture_output=True,
                       text=True, errors="replace", timeout=GIT_TIMEOUT_S)
    with open(path, "w", encoding="utf-8") as f:
        f.write(r.stdout)
    return r.stdout


SANDBOXES = ("read-only", "workspace-write", "danger-full-access")


def job_sandbox(job_dir):
    """-> the sandbox that a job folder names in sandbox.txt, or None when it names none. A Conductor's Codex job that
    must drive the GPU names danger-full-access: workspace-write hides /dev/dxg. An unknown name raises ValueError."""
    p = os.path.join(job_dir, "sandbox.txt")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        name = f.read().strip()
    if name not in SANDBOXES:
        raise ValueError("%s names sandbox %r; it takes one of %s" % (p, name, ", ".join(SANDBOXES)))
    return name


@contextlib.contextmanager
def kind_env(kind):
    """$RM_CODEX_KIND is `kind` inside the block: the Codex stop that spares art only reads the job's kind there
    (codex_art_only.kind_of), from the door's callers that take no kind argument."""
    old = os.environ.get("RM_CODEX_KIND")
    os.environ["RM_CODEX_KIND"] = kind
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("RM_CODEX_KIND", None)
        else:
            os.environ["RM_CODEX_KIND"] = old


def run_codex(cwd, prompt, result, events, spend, sandbox=None, **options):
    import agent_runner as AR
    effort = options.pop("effort", None) or "high"      # a climb's step names its effort (effort.py)
    # the job's kind rides in $RM_CODEX_KIND (work() sets it): a Codex stop that spares art only reads it in AR.quota_gate
    return AR.run(cwd, prompt, result, events, spend, sandbox=sandbox or "workspace-write", effort=effort, **options)


def run_check(effect, root):
    import list_effect as LE
    return LE.run(effect, root)


def note(iid, text):
    r = subprocess.run([sys.executable, os.path.join(HERE, "cli.py"), "note", iid, "--text", text, "--seat", "BENCH",
                        "--why", "pipeline act (codex_lane work unit)", "--publish"], cwd=REPO, capture_output=True,
                       text=True, timeout=GIT_TIMEOUT_S, stdin=subprocess.DEVNULL,
                       env=dict(os.environ, RIMFLOW_SEAT="BENCH",
                                RM_ROLE_UNIT=os.environ.get("RM_ROLE_UNIT") or "rm-codex-lane"))
    return r.returncode


def gate(kind=None):
    """0 = go. Codex over its leave line goes; at the line the plan's gate refuses and records it (exit 4); a line that
    cannot be read sends nothing here (exit 2): the lane is a bulk sender, and a blind meter could spend his share.
    kind: the job's kind (item_kind): a Codex stop that spares art only refuses any other (exit 4)."""
    import codex_advice
    adv = codex_advice.advice(kind=kind, door="agent") if kind else codex_advice.advice()
    if adv["state"] == "OK":
        return 0
    if adv["state"] in ("LINE", "STOP"):
        return codex_advice.gate("codex_lane", adv=adv)
    print("[codex_lane] %s: no Codex job is sent" % adv.get("why"), file=sys.stderr)
    return 2


def work(job_dir, fx=None):
    """One Codex try of one ticket. Writes <job>/result.json last: {"state": built | failed | void, "why", ...}."""
    fx = fx or {}
    with open(os.path.join(job_dir, "job.json"), encoding="utf-8") as f:
        job = json.load(f)
    iid = job["item"]
    res = {"item": iid, "effect": job.get("effect"), "title": job.get("title"), "at": time.time()}

    def done(state, why, **more):
        res.update(state=state, why=why, **more)
        if job.get("whole") and res.get("clone"):  # before the result, so result.json says where the work went
            res["clone_return"] = return_whole_clone(res["clone"], job_dir, iid, fx.get("return_clone"))
        with open(os.path.join(job_dir, "result.json.tmp"), "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1)
        os.replace(os.path.join(job_dir, "result.json.tmp"), os.path.join(job_dir, "result.json"))
        if not job.get("whole"):
            (fx.get("free") or free_clone)(res.get("clone"))
        if state == "failed":
            try:
                (fx.get("note") or note)(iid, "CODEX LANE: Codex's try is not landed: %s. The Claude lane takes the "
                                              "item again. Job: %s" % (why, job_dir))
            except Exception as e:  # noqa: BLE001 - the result stands; the note is said in it
                res["note_failed"] = "%s: %s" % (type(e).__name__, e)
        if not job.get("direct"):
            try:
                import effort as EF
                import gemini_lane as GL
                import job_result as JR
                import route_journal as RJ
                prov = job.get("provider") or ("gemini" if str(job.get("kind") or "").startswith("gemini") else "codex")
                jmodel = res.get("model") or job.get("model") or (
                    GL.DEFAULT_MODEL if prov == "gemini" else EF.RUNGS[1]["codex"]["model"])
                jacct = res.get("account") or job.get("account") or (
                    GL.pool_of(jmodel) if prov == "gemini" else "codex")
                rf = JR.read_for_end(job_dir=job_dir)
                oc, cause, sha = RJ.classify_lane_end(job, state, why, more=more, result_fields=rf)
                RJ.safe_record_end(
                    unit=os.environ.get("RM_ROLE_UNIT") or job.get("unit") or job.get("attempt"),
                    job=iid, kind=job.get("kind") or "build", machine=job.get("host") or "Archmagi",
                    harness="agy" if prov == "gemini" else prov, provider=prov, model=jmodel,
                    effort=job.get("effort"), account=jacct, outcome=oc, cause=cause, landed_sha=sha,
                    usage=RJ.read_job_usage(job_dir), launch_source="codex_lane", now=res.get("at"),
                )
            except Exception as exc:  # noqa: BLE001
                print("route_journal: codex_lane work end failed for %s: %s" % (iid, exc), file=sys.stderr)
        return res

    if job.get("policy"):
        from pathlib import Path
        import account_plan

        os.environ["RM_ACCOUNT_PLAN_DIR"] = os.path.join(job_dir, "account-plan")
        account_plan.write_atomic(Path(os.environ["RM_ACCOUNT_PLAN_DIR"], "plan.json"), job["policy"])
    if job.get("provider") != "gemini" and (fx.get("gate") or (lambda: gate(item_kind(job))))():
        return done("queued" if job.get("direct") else "void",
                    "refused before Codex ran: Codex is at its leave line (his share of the week) or held for art only",
                    refused=True)
    if job.get("check_first"):
        from whole_jobs import refusal

        now = time.time()
        facts = (fx.get("hand_facts") or hand_facts)(iid, now)
        why = refusal(facts, iid, "codex", now)
        if not why and not ordered_here(facts["items"][iid]):
            why = "the Codex order changed before pickup"
        if why:
            return done("void", "refused before pickup: " + why, refused=True)
    if job.get("direct"):
        from whole_jobs import run
        prov = job.get("provider") or "codex"
        import gemini_lane as GL
        acct = GL.pool_of(job.get("model")) if prov == "gemini" else "codex"
        try:
            record = run(job)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            _maybe_mark_route_down(job.get("host") or "Archmagi", prov, acct, str(exc), state="void",
                                   control_db=fx.get("control_db"), alarm_fn=fx.get("alarm_fn"))
            return done("void", f"whole runner: {exc}")
        if record.get("state") == "void":
            _maybe_mark_route_down(job.get("host") or "Archmagi", prov, acct, record.get("reason"),
                                   state="void", outcome=record.get("outcome"),
                                   control_db=fx.get("control_db"), alarm_fn=fx.get("alarm_fn"))
        if record["state"] != "queued":
            record.setdefault("result_path", os.path.join(job_dir, "result.json"))
        return done(record["state"], record["reason"],
                    **{key: record[key] for key in ("outcome", "result_path", "outside_paths") if key in record})
    if job.get("kind") == "review":
        res["kind"] = "review"
        rels = review_paths(job.get("effect"))
        if not rels:
            return done("failed", "its check names no file to review: %s" % _one(job.get("effect"), 200))
        rc, text, out, files, gpt_job = consult_review(rels, job_dir, fx.get("consult") or consult)
        res.update(files=files, findings=out)
        if rc != 0 or not os.path.isfile(out):
            return done("void", "gpt_consult exit %s: %s" % (rc, _one(last_line(text), 300)))
        if not gpt_job:
            return done("void", "gpt_consult answered but printed no receipt job: no file can be marked by it")
        return done("built", "Codex read the files; one Sonnet judge records the read", gpt_job=gpt_job)
    try:
        clone = (fx.get("clone") or make_clone)(iid, job_dir)
    except Exception as e:  # noqa: BLE001 - no clone is a system failure, not the ticket's
        return done("void", "no scratch clone: %s: %s" % (type(e).__name__, _one(e, 300)))
    res["clone"] = clone
    with open(os.path.join(job_dir, "clone"), "w", encoding="utf-8") as f:
        f.write(clone)      # a tick frees it if this unit is killed before done() (free_job_clone)
    # the Codex child has full file access: its state paths point at a sandbox of this job (lesson of 2026-11-17)
    from start_check import ROUTE_ENV

    sandbox = os.path.join(job_dir, "sandbox")
    saved = {k: os.environ.get(k) for k in (*SANDBOX_KEYS, ROUTE_ENV)}
    for k in SANDBOX_KEYS:
        os.makedirs(os.path.join(sandbox, k.lower()), exist_ok=True)
        os.environ[k] = os.path.join(sandbox, k.lower())
    try:
        if job.get("check_first"):
            os.environ[ROUTE_ENV] = "%s: codex" % iid
        if job.get("provider") == "gemini":
            import gemini_lane as GL

            prompt = codex_prompt(job, clone, job_dir).replace("You are Codex and own", "You are Gemini and own", 1)
            if "gemini" in fx:
                record = fx["gemini"](clone, prompt, job.get("model"), job_dir, job.get("effect"))
                if isinstance(record, dict) and record.get("state") == "void":
                    _maybe_mark_route_down(job.get("host") or "Archmagi", "gemini",
                                           record.get("account") or GL.pool_of(job.get("model")),
                                           record.get("why"), canary=record.get("canary"), state="void",
                                           quota_refusal=bool(record.get("quota_refusal")),
                                           control_db=fx.get("control_db"), alarm_fn=fx.get("alarm_fn"))
            else:
                record = GL.run(clone, prompt, job.get("model"), job_dir, job.get("effect"),
                                effort=job.get("effort"),
                                machine=job.get("host") or "Archmagi", control_db=fx.get("control_db"),
                                alarm_fn=fx.get("alarm_fn"))
            return done(**record)
        options = {"sandbox": job.get("sandbox") or "danger-full-access"} if job.get("whole") else {}
        if job.get("model"):
            options["model"] = job["model"]
        if job.get("effort"):
            options["effort"] = job["effort"]
        try:
            with kind_env(item_kind(job)):
                r = (fx.get("codex") or run_codex)(clone, codex_prompt(job, clone, job_dir), os.path.join(job_dir, "answer.md"),
                                                   os.path.join(job_dir, "events.jsonl"), os.path.join(job_dir, "spend.json"),
                                                   **options)
        except (OSError, subprocess.SubprocessError) as exc:
            _maybe_mark_route_down(job.get("host") or "Archmagi", "codex", "codex", str(exc), state="void",
                                   control_db=fx.get("control_db"), alarm_fn=fx.get("alarm_fn"))
            return done("void", "Codex could not start: %s" % _one(exc, 300))
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    res["answer"] = _one((r or {}).get("result"), 2000)
    if not r or r.get("is_error"):
        err_why = _one((r or {}).get("result"), 300)
        _maybe_mark_route_down(job.get("host") or "Archmagi", "codex", "codex", err_why, state="void",
                               control_db=fx.get("control_db"), alarm_fn=fx.get("alarm_fn"))
        return done("void", "Codex gave no answer: %s" % err_why)
    if job.get("whole"):
        return done("whole_returned", "whole-item run ended; use its check and publication record to verify closure")
    try:
        diff = (fx.get("diff") or make_diff)(clone, os.path.join(job_dir, "patch.diff"))
    except Exception as e:  # noqa: BLE001
        return done("void", "the diff could not be made: %s: %s" % (type(e).__name__, _one(e, 300)))
    if not diff.strip():
        return done("failed", "Codex changed nothing in its clone")
    verdict, out = (fx.get("check") or run_check)(job.get("effect"), clone)
    res["out"] = _one(out, 2000)
    if verdict != "holds":
        return done("failed", "its check reads %s in Codex's clone: %s" % (verdict, _one(out, 300)))
    return done("built", "the check holds in Codex's clone")


# ---- the review route -----------------------------------------------------------------------------------------------

REVIEW_ASK = """Review the code files below against their boundary page, by the brief that follows. Return one JSON
object per finding, one per line, as the brief's "What you return" says. You cannot write the clone: return your
Problems, and the run that launched you fixes them.

"""

JUDGE = """Judge a Codex code review (the Codex lane's review route, codex_lane.py review; page
design/specs/2026-11-27-codex-lane/boundary.md). You are Sonnet: each fix you make is proven by a test.

Files reviewed: {files}
Codex's findings, one JSON object per line: {out}

Steps:
1. Read src/RimMandrake/rimflow/roles/code_review.md. Codex does not apply its significance rule by itself: it calls
   rare inputs Problems. Judge each finding that Codex calls a problem by that rule, against the page and the code
   of now.
2. Fix each finding that is a Problem: a test first (red), then the fix (green). Do the polish of each file you
   change. Write each other finding as one line on the polish.md beside the page, or drop it with its reason.
3. Land with ./publish -m "codex lane review: <what>" <explicit paths>. For each file with no Problem left, record
   the read: python3 src/RimMandrake/Utils/code_review_status.py mark-clean <path> --gpt-job {job}
4. File the fresh reader of each fix: python3 src/RimMandrake/rimflow/fresh_reader.py file --fix <sha> <paths>
"""


def page_of(rel):
    """-> the boundary pages whose Code: sentence names rel (code_review_status.code_files), in order."""
    import glob
    import code_review_status as CRS
    out = []
    for page in sorted(glob.glob(os.path.join(REPO, "design", "specs", "*", "boundary.md"))):
        try:
            if rel in CRS.code_files(page):
                out.append(os.path.relpath(page, REPO).replace(os.sep, "/"))
        except Exception:  # noqa: BLE001 - an unreadable page names nothing here
            continue
    return out


def consult(argv):
    """-> (rc, gpt_consult's stderr): its last line says the outcome, and a line names the receipt's job id."""
    r = subprocess.run(argv, capture_output=True, text=True, cwd=REPO, stdin=subprocess.DEVNULL,
                       timeout=GIT_TIMEOUT_S)
    return r.returncode, (r.stderr or "").strip()


def last_line(text):
    return (str(text or "").strip().splitlines() or [""])[-1]


def review_files(rels):
    """-> the files one review inlines, in order: each file under review; for a boundary page, the code its Code: line
    names; for a code file, its pages; and each such page's tests file. A page alone cannot be judged against code
    that is not shown: on 2026-12-01 a review of one page answered "Please inline model.py, cli.py, and
    selftest_true_reading_ring.py"."""
    import code_review_status as CRS
    files = []

    def add(p):
        if p and p not in files and os.path.isfile(os.path.join(REPO, p)):
            files.append(p)
    for rel in rels:
        add(rel)
        is_page = rel.startswith("design/specs/") and rel.endswith("/boundary.md")
        for pg in [rel] if is_page else page_of(rel):
            add(pg)
            if pg == rel:
                try:
                    for c in sorted(CRS.code_files(os.path.join(REPO, pg))):
                        add(c)
                except Exception:  # noqa: BLE001 - a page whose Code: line cannot be read is sent as it is
                    pass
            add(CRS.PAGES.get(pg))
    return files


def consult_review(rels, job, do_consult):
    """One review of `rels` and their boundary pages by roles/code_review.md through gpt_consult (Codex, Dispatch's
    door), in the folder `job`. -> (rc, text, findings path, files sent, the receipt's job id or None). The receipt
    id is what `code_review_status.py mark-clean --gpt-job` reads; the folder's own name is no receipt."""
    files = review_files(rels)
    os.makedirs(job, exist_ok=True)
    ask = os.path.join(job, "ask.md")
    with open(CODE_REVIEW, encoding="utf-8") as f:
        brief = f.read()
    with open(ask, "w", encoding="utf-8") as f:
        f.write(REVIEW_ASK + brief)
    out = os.path.join(job, "findings.jsonl")
    argv = [sys.executable, os.path.join(UTILS, "gpt_consult.py"), "--prompt-file", ask, "--out", out,
            "--round", "codex-lane-review-%s" % _one(os.path.basename(job.rstrip("/")), 50).replace("…", ""),
            "--lockdown"]
    for p in files:
        argv += ["-f", p]
    rc, text = do_consult(argv)
    m = RECEIPT_RX.findall(str(text or ""))
    return rc, text, out, files, (m[-1] if m else None)


def review(paths, fx=None):
    """Send one review of `paths` by roles/code_review.md to Codex (gpt_consult.py), then one Sonnet judge on its
    answer. -> {"state": refused | failed | judging, ...}."""
    fx = fx or {}
    if (fx.get("gate") or gate)():
        return {"state": "refused", "why": "Codex is at its leave line (his share of the week): no review is sent"}
    rels = [os.path.relpath(os.path.abspath(p), REPO).replace(os.sep, "/") if os.path.isabs(p) else p for p in paths]
    jobs = fx.get("jobs") or os.path.join(lane_dir(), "reviews")
    job = os.path.join(jobs, "review-%d" % int(time.time() * 1000))
    rc, text, out, _files, gpt_job = consult_review(rels, job, fx.get("consult") or consult)
    if rc != 0 or not os.path.isfile(out):
        return {"state": "failed", "why": "gpt_consult exit %s: %s" % (rc, last_line(text)), "job": job}
    if not gpt_job:
        return {"state": "failed", "why": "gpt_consult answered but printed no receipt job: no file can be marked "
                "by it", "job": job, "out": out}
    brief = JUDGE.format(files=", ".join(rels), out=out, job=gpt_job)
    rc, text, unit = (fx.get("lander") or (lambda iid, b: launch_lander(iid, b)))(fx.get("item") or ITEM, brief)
    if rc != 0 or not unit:
        return {"state": "failed", "why": "the Sonnet judge did not start: %s" % _one(text, 300), "out": out}
    return {"state": "judging", "out": out, "unit": unit, "job": job}


# ---- the commands ---------------------------------------------------------------------------------------------------

def host_job(attempt):
    from codex_host import valid_attempt

    if not valid_attempt(attempt):
        raise ValueError("invalid Codex attempt")
    return os.path.join(lane_dir(), "host-jobs", attempt)


def host_read(attempt):
    import list_dispatch as LD

    job = host_job(attempt)
    try:
        with open(os.path.join(job, "start.lock"), encoding="utf-8") as lock:
            fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
            receipt = LD._read(os.path.join(job, "receipt.json"), None)
            packet = LD._read(os.path.join(job, "job.json"), {})
    except FileNotFoundError:
        return {"alive": None, "missing": True, "why": "host has no receipt yet"}
    except BlockingIOError:
        return {"alive": None, "why": "host is still admitting the attempt"}
    if receipt is None:
        return {"alive": None, "missing": True, "why": "host has no receipt yet"}
    unit = receipt.get("unit")
    result = result_of(job)
    if unit and packet.get("direct"):
        from whole_jobs import admitted_alive
        reading = admitted_alive(unit)
        alive = reading.value if reading.ok else None
        if not reading.ok:
            receipt = dict(receipt, why=str(reading))
    else:
        alive = unit_alive(unit) if unit else False
    reply = dict(receipt, alive=alive, result=result)
    if packet.get("direct") and unit and alive is False:
        from whole_jobs import unit_end
        reply["end"] = unit_end(unit)
        if reply.get("why") == "prepared" and not result and not reply["end"]:
            reply["refused"] = True
            reply["why"] = "the host prepared the attempt but did not create its unit"
    if result:
        reply["finished_at"] = os.path.getmtime(os.path.join(job, "result.json"))
        patch = os.path.join(job, "patch.diff")
        if os.path.isfile(patch):
            with open(patch, encoding="utf-8") as f:
                reply["patch"] = f.read()
    return reply


def host_start(attempt, packet):
    import list_dispatch as LD

    iid = packet.get("item") or ""
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", iid) or packet.get("attempt") != attempt:
        raise ValueError("item and attempt must match the sent job")
    if packet.get("direct") and packet.get("provider") not in ("codex", "gemini"):
        raise ValueError("choose codex or gemini")
    job = host_job(attempt)
    os.makedirs(job, exist_ok=True)
    path = os.path.join(job, "receipt.json")
    with open(os.path.join(job, "start.lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        receipt = LD._read(path, None)
        if receipt is not None:
            return receipt
        now = time.time()
        build_mod = packet.get("build_mod")
        identity = {"provider": packet.get("provider") or "codex", "model": packet.get("model")}
        if packet.get("direct") and packet.get("ordered_fix"):
            identity["ordered_fix"] = packet["ordered_fix"]
        f = mod_facts(iid, now, build_mod, **identity) if packet.get("direct") else hand_facts(iid, now, **identity)
        it = f["items"].get(iid)
        if packet.get("direct"):
            from whole_jobs import local_host, local_room, place, refusal, unit_of
            cfg = LD.load_cfg()
            provider = packet["provider"]
            model = packet.get("model")
            why = refusal(f, iid, provider, now, model=model, host=local_host(), build_mod=build_mod)
            if not why:
                host, reason = place(cfg, it, provider, local_host(), lambda h, p: local_room(p),
                                     model=model, build_mod=build_mod)
                why = None if host else reason
            unit = unit_of(packet)
        else:
            why = ("no open item on this host" if it is None else
                   it.get("off") or it.get("off_unreadable") or it.get("held") or parked(it, now))
            if not why and (it.get("claimed") or (f["runs"].get(iid) or {}).get("live")):
                why = "another run holds this item"
            if not why:
                cfg = LD.load_cfg()
                over, load_why, unread = LD.machine_load(cfg, f["load"], f["cores"])
                why = load_why if over else unread
                why = why or LD._pool()
            unit = "rm-codex-host-" + attempt.rsplit("-", 1)[-1]
        if why:
            receipt = {"unit": None, "why": why, "refused": True}
            LD._write(path, receipt)
            return receipt
        # Same key always maps to the same systemd name, even if the sending SSH call loses its reply.
        LD._write(os.path.join(job, "job.json"), packet)
        LD._write(path, {"unit": unit, "why": "prepared"})
        rc, why, ack = launch_work(iid, job, unit)
        receipt = {"unit": ack, "why": why, "refused": ack is None}
        LD._write(path, receipt)
        return receipt


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("room")
    sub.add_parser("status")
    for command in ("host-start", "host-read"):
        host_cmd = sub.add_parser(command)
        host_cmd.add_argument("attempt")
    h = sub.add_parser("send")
    h.add_argument("item")
    h.add_argument("--brief", type=argparse.FileType("r"))
    h.add_argument("--sandbox", choices=SANDBOXES)
    h.add_argument("--provider", choices=("codex", "gemini"), default="codex")
    h.add_argument("--model", help="the pinned Gemini model")
    w = sub.add_parser("work")
    w.add_argument("--job", required=True)
    finish = sub.add_parser("work-end")
    finish.add_argument("--job", required=True)
    r = sub.add_parser("review")
    r.add_argument("paths", nargs="+")
    r.add_argument("--item", help="the ledger item the judge run works under (default: this lane's item)")
    a = ap.parse_args(argv)
    if a.cmd == "room":
        rr = room(read_notice(), time.time())
        sr = share(read_advice())
        print("room: %s: %s" % rr)
        print("Codex share: %s: %s" % ("left" if sr[0] else "not sent", sr[1]))
        print("the lane sends: %s (the Codex share decides; the Claude room decides nothing)" % ("yes" if sr[0] else "no"))
        if not sr[0] and READING_BLIND in sr[1]:
            print("a fresh reading: the next applied tick sends one Codex probe (at most one each %d min after a probe "
                  "that did not cure it) and reads the line again" % (PROBE_SPACING_S // 60))
        return 0
    if a.cmd == "status":
        import list_dispatch as LD
        try:
            cst = saved_status()
        except (OSError, ValueError):
            print("COULD NOT LOOK: no state file of the ticket lane at %s" % LD.sdir(create=False))
            return 2
        recs = cst.get("items") or {}
        print("the Codex lane holds %d tickets; last tick: %s" % (len(recs), json.dumps(cst.get("last"))))
        for iid in sorted(recs):
            x = recs[iid]
            print("    %-64s %-10s %-6s %s" % (iid, x.get("state"), x.get("kind") or "build",
                                             _one(x.get("why") or x.get("unit"), 120)))
        return 0
    if a.cmd in ("host-start", "host-read"):
        result = host_start(a.attempt, json.load(sys.stdin)) if a.cmd == "host-start" else host_read(a.attempt)
        print(json.dumps(result))
        return 0
    if a.cmd == "send":
        try:
            result = send(a.item, a.brief.read() if a.brief else "", a.sandbox, provider=a.provider, model=a.model)
        except (OSError, ValueError) as exc:
            print("COULD NOT LOOK: %s" % exc, file=sys.stderr)
            return 2
        print(json.dumps(result))
        return 0 if result["decision"] in ("codex_sent", "gemini_sent") else 4
    if a.cmd == "work":
        res = work(a.job)
        print(json.dumps({k: res.get(k) for k in ("item", "state", "why")}))
        return 0
    if a.cmd == "work-end":
        print(json.dumps(work_end(a.job)))
        return 0
    res = review(a.paths, {"item": a.item} if a.item else None)
    print(json.dumps(res))
    return {"refused": 4, "failed": 1}.get(res["state"], 0)


if __name__ == "__main__":
    sys.exit(main())
