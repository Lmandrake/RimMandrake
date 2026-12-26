#!/usr/bin/env python3
"""Selftest of conductor_acts.py (owner 2026-11-19: only the user's acts stay his; the Conductor may do the rest, mindfully).
Page: design/specs/2026-11-19-conductor-acts/boundary.md; each promise is a test of its own name. Pure: no ledger."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import conductor_acts as CA  # noqa: E402

FAILS = []
WINDOW = {"AGENT_SEAT": "BENCH"}
HELPER = {"AGENT_SEAT": "BENCH", "RM_ROLE_UNIT": "rm-detached-bench-x-1"}
OTHER_SEAT = {"AGENT_SEAT": "OPERATIONS"}
WHY = "certify Pyrelands first touch: the spec reads clear and the Designer pass is complete"
MINDFUL_WHY = ("he left the game held for a staged look; lost: his staged look may be cut short; undo: re-stage the "
               "saved look when he sits down")


def check(ok, msg):
    print("%s %s" % ("ok  " if ok else "FAIL", msg))
    if not ok:
        FAILS.append(msg)


def t_four_acts_refused():
    expected = {"kept art", "walk pass", "spending money", "public publishing"}
    check(set(CA.KEPT) == expected, "the owner-only acts match the ruling")
    ok, _ = CA.check("faction work", "resume because checks passed", env=WINDOW)
    check(ok, "the Conductor window may resume faction work after the owner lifted the hold")
    for act in sorted(expected):
        ok, txt = CA.check(act, WHY + " " + MINDFUL_WHY, env=WINDOW)
        check(not ok and "stays his" in txt and "replacing art I kept" in txt and '(owner 2026-11-19: "")' not in txt,
              "the Conductor window is refused the kept act %r with his quoted words (%r)" % (act, txt))
        ok, ev_txt = CA.is_conductor_event(_event(), act=act)
        check(not ok and "replacing art I kept" in ev_txt and '(owner 2026-11-19: "")' not in ev_txt,
              "a recorded Conductor act never stands for the kept act %r (%r)" % (act, ev_txt))


def t_only_the_window():
    for env, label in ((HELPER, "a launched helper"), (OTHER_SEAT, "another seat"), ({}, "no seat")):
        ok, _ = CA.check("first-touch certify", WHY, env=env)
        check(not ok, "%s is refused a Conductor act" % label)
        ok, _ = CA.cli_gate(WHY, env=env)
        check(not ok, "%s is refused --per-ruling %s at the cli" % (label, CA.RULING))
    ok, txt = CA.check("first-touch certify", WHY, env=WINDOW)
    check(ok, "the Conductor window may certify a first touch (%s)" % txt)
    sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
    import broadcast as B
    benv = {"RIMFLOW_PER_RULING": CA.RULING, "RIMFLOW_WHY": "the game is up after the reboot I ran myself"}
    check(B.conductor_broadcast(dict(WINDOW, **benv)), "broadcast: the Conductor window may message windows")
    check(not B.conductor_broadcast(dict(HELPER, **benv)), "broadcast: a launched helper stays stamp-only")
    check(not B.conductor_broadcast(dict(WINDOW, RIMFLOW_WHY=benv["RIMFLOW_WHY"])),
          "broadcast: the Conductor without the ruling stays stamp-only")


def t_why_states_act_and_reason():
    for why in ("", "   ", "ok", "certify it now"):
        ok, _ = CA.check("first-touch certify", why, env=WINDOW)
        check(not ok, "a why of %r is refused" % why)
        ok, _ = CA.cli_gate(why, env=WINDOW)
        check(not ok, "a why of %r is refused at the cli" % why)
    four_words = "certify because checks passed"
    ok, _ = CA.check("first-touch certify", four_words, env=WINDOW)
    check(ok, "a four-word why passes the act check")
    ok, _ = CA.cli_gate(four_words, env=WINDOW)
    check(ok, "a four-word why passes at the cli")
    ok, _ = CA.check("first-touch certify", CA.tagged(WHY), env=WINDOW)
    check(ok, "an already tagged why is read by its own words")


def t_mindful_names_loss_and_undo():
    expected = {"owner bridge hold", "account order", "work not ours", "loosen a bar"}
    check(set(CA.MINDFUL) == expected, "the mindful acts match the boundary page")
    for act in sorted(expected):
        ok, _ = CA.check(act, WHY, env=WINDOW)
        check(not ok, "%r is refused without lost: and undo:" % act)
        ok, _ = CA.check(act, "x y z w; lost: it; undo: redo", env=WINDOW)
        check(not ok, "%r is refused with one-word lost: and undo:" % act)
        ok, txt = CA.check(act, MINDFUL_WHY, env=WINDOW)
        check(ok, "%r passes with lost: and undo: (%s)" % (act, txt))
    ok, _ = CA.cli_gate("take the bridge hold he left, the sitting ended an hour ago", env=WINDOW)
    check(not ok, "the cli asks lost/undo of a why that names the bridge hold")
    ok, _ = CA.cli_gate("loosen the pyrelands heat bar per the blind judge", env=WINDOW)
    check(not ok, "the cli asks lost/undo of a why that names loosening a bar")
    ok, _ = CA.cli_gate(WHY, env=WINDOW)
    check(ok, "a plain act passes the cli without lost/undo")


def _event(**kw):
    ev = {"seat": "OWNER", "event": "note", "id": "X", "tsn": "1", "perRuling": CA.RULING,
          "why": CA.tagged(WHY, "first-touch certify"), "ranBy": "BENCH"}
    ev.update(kw)
    return ev


def t_recorded_as_conductor_not_his_words():
    import json
    import shutil
    import subprocess
    import tempfile
    t = CA.tagged(WHY, "first-touch certify")
    check(t.startswith("delegated: conductor act: first-touch certify: "), "the why is tagged with the act: %r" % t[:60])
    check(CA.tagged(t, "first-touch certify") == t, "tagging is idempotent")
    try:
        sys.path.insert(0, os.path.join(HERE, ".."))
        from contracts import blind
        check(blind.class_of(t) == "conductor act", "the digest classes it `conductor act` (got %r)" % blind.class_of(t))
    except Exception as e:  # noqa: BLE001
        check(False, "the digest class could not be read: %s" % e)
    T = tempfile.mkdtemp(prefix="conductor_acts_recorded_")
    try:
        base = {k: v for k, v in os.environ.items() if k not in ("RIMFLOW_SEAT", "AGENT_SEAT", "RM_ROLE_UNIT",
                                                                 "RM_DETACHED_UNIT", "RIMFLOW_RAN_BY")}
        base.update(RIMFLOW_LEDGER=os.path.join(T, "events.jsonl"), RIMFLOW_ITEMS=os.path.join(T, "items"),
                    RIMFLOW_PROBE="no-reading", RM_UNDER_SELFTEST="1",
                    RM_CARDS_STORE=os.path.join(T, "cards.jsonl"), **WINDOW)
        cli = os.path.join(HERE, "cli.py")

        def run(*a):
            r = subprocess.run([sys.executable, cli] + list(a), env=base, capture_output=True, text=True, timeout=120)
            return r.returncode, r.stdout + r.stderr

        for iid in (CA.RULING, "CONDUCTOR_ACT_TEST_ITEM"):
            rc, out = run("file", iid, "--title", "fixture", "--for", "BENCH", "--why", "fixture item")
            check(rc == 0, "fixture filed %s (%s)" % (iid, out.strip()[-80:]))
        owner_shard = os.path.join(T, "events", "OWNER.jsonl")
        rc, out = run("note", "CONDUCTOR_ACT_TEST_ITEM", "--text", "mixed owner-said",
                      "--per-ruling", CA.RULING, "--why", WHY, "--owner-said", "the user typed these words")
        check(rc != 0 and "--owner-said" in out and not os.path.exists(owner_shard),
              "rimflow refuses mixing --per-ruling %s with --owner-said and writes no OWNER event (%s)"
              % (CA.RULING, out.strip()[-120:]))
        rc, out = run("note", "CONDUCTOR_ACT_TEST_ITEM", "--text", "mixed by-card",
                      "--per-ruling", CA.RULING, "--why", WHY, "--by-card", "Keep it? → Yes")
        check(rc != 0 and "--by-card" in out and not os.path.exists(owner_shard),
              "rimflow refuses mixing --per-ruling %s with --by-card and writes no OWNER event (%s)"
              % (CA.RULING, out.strip()[-120:]))
        rc, out = run("note", "CONDUCTOR_ACT_TEST_ITEM", "--text", "clean conductor act",
                      "--per-ruling", CA.RULING, "--why", WHY)
        check(rc == 0 and os.path.exists(owner_shard),
              "rimflow records a clean Conductor act on OWNER.jsonl (%s)" % out.strip()[-120:])
        if os.path.exists(owner_shard):
            with open(owner_shard, encoding="utf-8") as fh:
                evs = [json.loads(ln) for ln in fh if ln.strip()]
            ev = evs[-1]
            check(len(evs) == 1 and ev.get("perRuling") == CA.RULING and not ev.get("ownerSaid")
                  and not ev.get("byCard") and CA.is_conductor_event(ev)[0],
                  "the recorded Conductor act carries perRuling and tagged why with no ownerSaid or byCard (%r)" % ev)
    finally:
        shutil.rmtree(T, ignore_errors=True)
    for kw, flag in (({"owner_said": "the user typed these words"}, "--owner-said"),
                     ({"by_card": "Keep it? → Yes"}, "--by-card"),
                     ({"by_card": "yes"}, "--by-card")):
        ok, txt = CA.cli_gate(WHY, env=WINDOW, **kw)
        check(not ok and flag in txt, "cli_gate refuses mixing %s with %s (%r)" % (flag, CA.RULING, txt))
    ok, _ = CA.cli_gate(WHY, env=WINDOW)
    check(ok, "cli_gate still accepts a plain Conductor act without user authority flags")


def t_event_check():
    ok, txt = CA.is_conductor_event(_event())
    check(ok, "a Conductor-window event is accepted (%s)" % txt)
    for kw, label in (({"perRuling": "CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM"}, "another ruling"),
                      ({"role_unit": "rm-detached-bench-x"}, "a launched run"),
                      ({"ranBy": "OPERATIONS"}, "another seat's hands"), ({"ranBy": ""}, "no hands recorded"),
                      ({"why": WHY}, "an untagged why"), ({"ownerSaid": "yes"}, "his words on it"),
                      ({"byCard": "Keep it? → Yes"}, "his card on it")):
        ok, _ = CA.is_conductor_event(_event(**kw))
        check(not ok, "an event with %s is refused" % label)
    ok, _ = CA.is_conductor_event(_event(), act="loosen a bar")
    check(not ok, "a recorded loosening without lost/undo is refused")
    ok, _ = CA.is_conductor_event(_event(why=CA.tagged(MINDFUL_WHY)), act="loosen a bar")
    check(ok, "a recorded loosening with lost/undo is accepted")
    ok, txt = CA.is_conductor_event(_event(why=CA.tagged("loosen the pyrelands heat bar per the blind judge")))
    check(not ok and "lost:" in txt,
          "a recorded event whose why names a mindful act without lost/undo is refused even when act is omitted (%r)" % txt)
    ok, _ = CA.is_conductor_event(_event(why=CA.tagged(MINDFUL_WHY)))
    check(ok, "a recorded event whose why names a mindful act with lost/undo passes when act is omitted")


class _R:
    def __init__(self, rc):
        self.returncode, self.stdout, self.stderr = rc, "", "boom"


def t_digest_note_written_first():
    seen = []
    CA.digest_note("ITEM", "re-freeze", "re-froze the dump", WHY, run=lambda argv, **k: seen.append(argv) or _R(0))
    argv = seen[0]
    check("--per-ruling" in argv and argv[argv.index("--per-ruling") + 1] == CA.RULING, "the note cites the ruling")
    check(argv[argv.index("--why") + 1].startswith(CA.WHY_PREFIX), "the note's why is tagged")
    check("--owner-said" not in argv and "--by-card" not in argv, "the note carries no words of his")
    try:
        CA.digest_note("ITEM", "re-freeze", "x", WHY, run=lambda argv, **k: _R(1))
        check(False, "a note that was not written raises")
    except RuntimeError:
        check(True, "a note that was not written raises")


def t_bridge_cut_only_mindful():
    import subprocess
    import tempfile
    T = tempfile.mkdtemp(prefix="conductor_acts_bridge_")
    base = {k: v for k, v in os.environ.items() if k not in ("RIMFLOW_SEAT", "AGENT_SEAT", "RM_ROLE_UNIT",
                                                             "RM_DETACHED_UNIT", "RIMFLOW_RAN_BY")}
    base.update(RIMFLOW_LEDGER=os.path.join(T, "events.jsonl"), RIMFLOW_ITEMS=os.path.join(T, "items"),
                RIMFLOW_PROBE="no-reading", RIMFLOW_DRIVER_LOCK="", RM_HOST="archmagi",
                RIMFLOW_BRIDGE_LOCK=os.path.join(T, "b.lock"), RIMFLOW_SCHEDULE=os.path.join(T, "none.json"),
                # its own wrap-up register: a release here once replayed the real register's live debts onto ArchBig
                # (RIMMANDRAKE_HOLD_WRAPUP_RESTORE_OFF_A_LIVE_OWNERS_DEBT)
                RM_WRAPUP_DIR=os.path.join(T, "wrapup"), RM_UNDER_SELFTEST="1")
    cli = os.path.join(HERE, "cli.py")

    def run(env, *a):
        e = dict(base, **env)
        r = subprocess.run([sys.executable, cli] + list(a), env=e, capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout + r.stderr
    win, helper = {"AGENT_SEAT": "BENCH"}, {"AGENT_SEAT": "BENCH", "RM_ROLE_UNIT": "rm-detached-bench-x-1"}
    for i in ("SOME_RULING_ITEM_FOR_TEST", CA.RULING):
        run(win, "file", i, "--title", "fixture", "--for", "BENCH", "--why", "fixture item")
    him = {"RIMFLOW_OWNER_TERMINAL": "1", "CLAUDECODE": ""}
    rc, out = run(him, "bridge", "take", "--seat", "OWNER", "--owner-said", "I am taking the bridge for my walk now",
                  "--for", "his walk")
    check(rc == 0, "fixture: he takes the bridge (%s)" % out.strip()[-80:])
    rc, out = run(helper, "bridge", "take", "--per-ruling", "SOME_RULING_ITEM_FOR_TEST", "--why",
                  "take it from him now please", "--for", "a test")
    check(rc != 0, "a helper's --per-ruling of another ruling no longer cuts his fresh hold")
    rc, out = run(win, "bridge", "release", "--per-ruling", "SOME_RULING_ITEM_FOR_TEST", "--why", "release his hold now")
    check(rc != 0 and CA.RULING in out and "Traceback" not in out,
          "the Conductor's --per-ruling of another ruling does not release his fresh hold (%s)" % out.strip()[-120:])
    rc, out = run(win, "bridge", "take", "--per-ruling", CA.RULING, "--why",
                  "take the bridge hold he left, he walked away", "--for", "a test")
    check(rc != 0 and "lost:" in out, "the Conductor's cut without lost:/undo: is refused")
    rc, out = run(win, "bridge", "take", "--per-ruling", CA.RULING, "--why", MINDFUL_WHY, "--for", "fly the skarrin")
    check(rc == 0, "the Conductor window's mindful cut takes his fresh hold, a flyer's flight no exception (%s)" % out.strip()[-120:])
    rc, out = run(win, "bridge", "release", "--per-ruling", CA.RULING, "--why", "release the take for the visit, done")
    check(rc != 0 and "lost:" in out and "Traceback" not in out,
          "his own take still counts: a plain release inside the away interval is refused again (%s)" % out.strip()[-120:])
    rc, out = run(win, "bridge", "release", "--per-ruling", CA.RULING, "--why", MINDFUL_WHY)
    check(rc == 0 and "bridge released" in out,
          "the Conductor window's mindful cut releases his fresh hold (%s)" % out.strip()[-120:])
    import json
    with open(os.path.join(T, "events", "OWNER.jsonl"), encoding="utf-8") as fh:
        evs = [json.loads(ln) for ln in fh if ln.strip()]
    take_ev, last_ev = evs[-2], evs[-1]
    check(take_ev.get("event") == "bridge" and take_ev.get("state") == "taken"
          and str(take_ev.get("override") or "").startswith("the Conductor cut his OWNER hold"),
          "the Conductor window's mindful take records its override (%r)" % take_ev.get("override"))
    check(last_ev.get("event") == "bridge" and last_ev.get("state") == "released"
          and str(last_ev.get("override") or "").startswith("the Conductor cut his OWNER hold"),
          "the Conductor window's mindful release records its override (%r)" % last_ev.get("override"))


def t_helper_ruling_take_holds_as_its_seat():
    """A launched helper's `bridge take --per-ruling <ruling>` on a free bridge holds as the helper's own seat, never as
    his OWNER hold (found 2026-12-02: a detached BENCH run's take became his 45-minute hold and locked every seat out,
    itself included)."""
    import subprocess
    import tempfile
    T = tempfile.mkdtemp(prefix="conductor_acts_helper_take_")
    base = {k: v for k, v in os.environ.items() if k not in ("RIMFLOW_SEAT", "AGENT_SEAT", "RM_ROLE_UNIT",
                                                             "RM_DETACHED_UNIT", "RIMFLOW_RAN_BY")}
    base.update(RIMFLOW_LEDGER=os.path.join(T, "events.jsonl"), RIMFLOW_ITEMS=os.path.join(T, "items"),
                RIMFLOW_PROBE="no-reading", RIMFLOW_DRIVER_LOCK="", RM_HOST="archmagi",
                RIMFLOW_BRIDGE_LOCK=os.path.join(T, "b.lock"), RIMFLOW_SCHEDULE=os.path.join(T, "none.json"),
                RM_WRAPUP_DIR=os.path.join(T, "wrapup"), RM_UNDER_SELFTEST="1")
    cli = os.path.join(HERE, "cli.py")

    def run(env, *a):
        r = subprocess.run([sys.executable, cli] + list(a), env=dict(base, **env), capture_output=True, text=True,
                           timeout=120)
        return r.returncode, r.stdout + r.stderr
    run(WINDOW, "file", "CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM", "--title", "fixture", "--for", "BENCH", "--why",
        "fixture ruling item")
    rc, out = run(HELPER, "bridge", "take", "--per-ruling", "CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM", "--why",
                  "the Conductor's brief: run the live checks", "--for", "live checks")
    check(rc == 0, "a helper's ruling-cited take of a free bridge succeeds (%s)" % out.strip()[-160:])
    check("taken by BENCH" in out and "taken by OWNER" not in out,
          "the helper's take holds as BENCH, not as his OWNER hold (%s)" % out.strip()[-160:])
    check(any(line.startswith("note:") and "CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM" in line
              and "taken as BENCH" in line for line in out.splitlines()),
          "the helper's take explains the ruling downgrade to BENCH (%s)" % out.strip()[-160:])
    rc, out = run(HELPER, "bridge", "release", "--why", "done with the live checks")
    check(rc == 0 and "released" in out, "the helper releases its own take at once (%s)" % out.strip()[-160:])


LOOSER_WHY = ("cut the long-play words of a locked bar, by his rule that season play is play testing; lost: a week of "
              "play as the proof; undo: git revert of the apply commit")


def t_repin_takes_conductor_act():
    """designer_stage.repin on the scratch-git fixture of selftest_designer_repin (a locked Pyrelands replay): the
    paving commit cited by the Conductor's recorded act instead of his card re-pins; a Conductor event with no
    lost:/undo:, one a launched run wrote and one under another ruling are refused, stage.json byte-identical."""
    import json
    import shutil
    import selftest_designer_repin as SR
    import designer_stage as DS
    import concept_tree as CT
    item = "RIMMANDRAKE_CUT_LOCKED_LONG_PLAY_WORDS_SELFTEST"
    root, d, shas = SR.fixture()
    try:
        acts = {"10": dict(_event(id=item, tsn="10"), why=CA.tagged(LOOSER_WHY, "loosen a bar")),
                "11": dict(_event(id=item, tsn="11"), why=CA.tagged("cut the long-play words of a locked bar, by his "
                                                                    "rule that season play is play testing",
                                                                    "loosen a bar")),
                "12": dict(_event(id=item, tsn="12"), why=CA.tagged(LOOSER_WHY, "loosen a bar"),
                           role_unit="rm-detached-bench-x-1"),
                "13": dict(_event(id=item, tsn="13"), why=CA.tagged(LOOSER_WHY, "loosen a bar"),
                           perRuling="CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM")}
        with open(os.path.join(root, CT.OWNER_SHARD), "a", encoding="utf-8") as f:
            for ev in acts.values():
                f.write(json.dumps(ev) + "\n")
        with open(os.path.join(root, "infrastructure", "state", "ledger", "events", "BENCH.jsonl"), "a") as f:
            f.write(json.dumps({"seat": "BENCH", "event": "note", "id": item, "tsn": 20,
                                "text": "carried out by %s" % shas["paving"][:12]}) + "\n")
        rest = SR.good(shas)[1:]
        for tsn, label, want in (("11", "a Conductor event with no lost:/undo:", "lost:"),
                                 ("12", "a Conductor event a launched run wrote", "launched run"),
                                 ("13", "an event under another ruling", "his word")):
            before = SR.stage_bytes(d)
            try:
                DS.repin(d, ["OWNER:%s@%s" % (tsn, shas["paving"])] + rest, "selftest", repo=root)
                got = None
            except DS.Refused as e:
                got = str(e)
            check(got is not None and want in got and SR.stage_bytes(d) == before,
                  "repin refuses %s, stage.json byte-identical (got %r)" % (label, got))
        try:
            out = DS.repin(d, ["OWNER:10@%s" % shas["paving"]] + rest, "selftest: the Conductor's looser bar", repo=root)
            got = None
        except DS.Refused as e:
            out, got = None, str(e)
        st = DS.load_state(d)
        row = (st.get("history") or [{}])[-1]
        check(got is None and DS.stale_stage(d, st, root) == (None, []) and "OWNER:10@" in row.get("why", ""),
              "repin takes the Conductor's recorded act of a looser bar as its source (out %r, refused %r)" % (out, got))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main():
    for t in (t_four_acts_refused, t_only_the_window, t_why_states_act_and_reason, t_mindful_names_loss_and_undo,
              t_recorded_as_conductor_not_his_words, t_event_check, t_bridge_cut_only_mindful, t_helper_ruling_take_holds_as_its_seat,
              t_digest_note_written_first, t_repin_takes_conductor_act):
        try:
            t()
        except Exception as e:  # noqa: BLE001
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
