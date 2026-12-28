#!/usr/bin/env python3
"""selftest_said.py: the promises of design/specs/2026-12-14-his-words-stay-open/boundary.md (item
RIMMANDRAKE_CAPTURE_HIS_TYPED_WORDS_BY_A_PROGRAM_AT_ONCE_2). His typed words are captured by a program, landed on a
record beside the ledger, and each entry stays open until the work bound to it is done. Every test runs on a throwaway
spool, a throwaway git origin and a throwaway ledger: no game, no claude, no landing on the real origin.

    python3 src/RimMandrake/rimflow/selftest_said.py
"""
import io
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import traceback
from contextlib import redirect_stdout
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import control as C                 # noqa: E402
import said as S                    # noqa: E402
from rimflow import model as LM     # noqa: E402

HOOK = os.path.join(REPO, ".claude", "hooks", "said_capture.py")
STOP = os.path.join(REPO, ".claude", "hooks", "said_stop.py")
CLI = os.path.join(HERE, "cli.py")
TMP = tempfile.mkdtemp(prefix="selftest_said_")
ORDER = "Make the grass regrow on the Pyrelands walk map, and show me before tonight."


def _clean_env():
    e = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "RIMFLOW_", "RM_SAID_"))
         and k not in ("AGENT_SEAT", "RM_ROLE_UNIT", "RM_DETACHED_UNIT", "CLAUDE_SESSION_ID", "CLAUDE_CODE_ENTRYPOINT")}
    return e


class Box:
    """A throwaway origin, a clone of it, a spool and a ledger; os.environ points said.py at them."""

    def __init__(self):
        self.d = tempfile.mkdtemp(dir=TMP)
        self.origin = os.path.join(self.d, "origin.git")
        self.clone = os.path.join(self.d, "clone")
        self.spool = os.path.join(self.d, "spool", "spool.jsonl")
        self.ledger = os.path.join(self.d, "ledger", "events.jsonl")
        os.makedirs(os.path.dirname(self.ledger))
        open(self.ledger, "w").close()
        g = dict(_clean_env(), GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        self.genv = g
        run(["git", "init", "-q", "--bare", "-b", "main", self.origin], g)
        run(["git", "clone", "-q", self.origin, self.clone], g)
        run(["git", "-C", self.clone, "config", "core.hooksPath", "/dev/null"], g)
        with open(os.path.join(self.clone, "README"), "w") as f:
            f.write("x\n")
        run(["git", "-C", self.clone, "add", "README"], g)
        run(["git", "-C", self.clone, "commit", "-q", "-m", "init"], g)
        run(["git", "-C", self.clone, "push", "-q", "origin", "HEAD:main"], g)
        self.db = os.path.join(self.d, "control.db")       # a throwaway control store: the binding switch lives there
        C.init(self.db)
        self.env = dict(g, RM_CONTROL_DB=self.db, RM_SAID_REPO=self.clone, RM_SAID_SPOOL=self.spool, RM_SAID_NO_PUSH_LOCK="1",
                        RIMFLOW_LEDGER=self.ledger, RIMFLOW_ITEMS=os.path.join(self.d, "ledger", "items"),
                        RIMFLOW_SEAT="BENCH", RIMFLOW_PROBE="no-reading", RIMFLOW_DRIVER_LOCK="",
                        RIMFLOW_SCHEDULE=os.path.join(self.d, "no_schedule.json"), AGENT_STORAGE_ROOT=self.d)
        self._keep = {}

    def __enter__(self):
        for k, v in self.env.items():
            self._keep[k] = os.environ.get(k)
            os.environ[k] = v
        for k in ("AGENT_SEAT", "RM_ROLE_UNIT"):
            self._keep.setdefault(k, os.environ.get(k))
            os.environ.pop(k, None)
        return self

    def __exit__(self, *a):
        for k, v in self._keep.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def switch(self, on):
        C.set_said_binding(on, "selftest", p=self.db)

    def window(self, **kw):
        return dict(self.env, AGENT_SEAT="BENCH", **kw)

    def origin_events(self):
        r = subprocess.run(["git", "-C", self.origin, "cat-file", "blob", "main:" + S.REL], capture_output=True, text=True)
        return S._parse(r.stdout) if r.returncode == 0 else []

    def spool_events(self):
        return S._parse(S._read(self.spool))

    def led(self, *evs):
        """Append ledger events (stamped) to the throwaway ledger."""
        with open(self.ledger, "a") as f:
            for i, e in enumerate(evs):
                t = time.time() - 3600 * 5 + i
                f.write(json.dumps(dict({"ts": S.iso(t), "tsn": int(t * 1e9)}, **e)) + "\n")


def run(argv, env, inp=None, cwd=None):
    return subprocess.run(argv, env=env, input=inp, capture_output=True, text=True, timeout=120, cwd=cwd or REPO)


def hook(box, prompt, env=None, session="sess-1"):
    payload = json.dumps({"session_id": session, "transcript_path": "", "prompt": prompt,
                          "hook_event_name": "UserPromptSubmit"})
    return run([sys.executable, HOOK], env or box.window(RM_SAID_NO_LAND="1"), payload)


def said_cli(box, *args, extra=None):
    env = dict(box.env, **(extra or {}))
    return run([sys.executable, CLI, "said"] + list(args), env)


def ledger_of(box):
    """The throwaway ledger as rimflow reads it: its frozen file and its seat shards (selftest_direct_line.world)."""
    keep = (LM.EVENTS, LM.ITEMS, LM.CLOSED)
    try:
        LM.EVENTS, LM.ITEMS, LM.CLOSED = (box.ledger, os.path.join(box.d, "ledger", "items"),
                                          os.path.join(box.d, "ledger", "items", "closed"))
        evs = LM.read()
        return evs, LM.replay(evs)
    finally:
        LM.EVENTS, LM.ITEMS, LM.CLOSED = keep


def entry(box, words=ORDER, session="sess-1", at=None):
    ev, _ = S.capture(words, session, at=at)
    return ev


# ---------------------------------------------------------------------------------------------------------- capture

def t_a_typed_message_is_on_disk_before_the_model_starts():
    with Box() as box:
        r = hook(box, ORDER)
        evs = box.spool_events()
        good = (r.returncode == 0 and len(evs) == 1 and evs[0]["words"] == ORDER and evs[0]["session"] == "sess-1"
                and evs[0]["key"] in r.stdout and "rimflow said bind" in r.stdout)
        return good, (r.returncode, r.stdout, r.stderr, evs)


def t_hook_text_and_restart_prompts_are_not_captured():
    import seat_restart as SR
    with Box() as box:
        machine = ["[RimFlow] 2 detached run(s) ended (run_end_wake.py): each run's whole last message is below",
                   "<task-notification> <summary>Stop hook feedback</summary> </task-notification>",
                   SR.FIRST_PROMPTS[0].replace("{seat}", "BENCH").replace("{why}", "quiet").replace("{gen}", "3"),
                   "wake. Fresh CONDUCTOR window from a fleet launch, boot or account switch: nobody typed this. Run "
                   "python3 src/RimMandrake/rimflow/seat_restart.py wake --seat CONDUCTOR once (an older text)",
                   "Ring (%s): the pipe stopped" % SR.RING_MARK,
                   '<cross-session-message from-name="%s">poke</cross-session-message>' % SR.MACHINE_PEER]
        for m in machine:
            hook(box, m)
        hook(box, ORDER, env=box.window(RM_SAID_NO_LAND="1", RM_ROLE_UNIT="rm-detached-x"))   # a launched run
        hook(box, ORDER, env=dict(box.env, AGENT_SEAT="STEVE", RM_SAID_NO_LAND="1"))           # another seat
        # a `claude -p` session that carries no unit: a fresh reader's repair resumed on Archmagi strips RM_ROLE_UNIT
        # (fresh_read_claude.MAKER_VARS), and its repair prompt was recorded as his words at 6:44 PM PST 2026-12-14
        hook(box, ORDER, env=box.window(RM_SAID_NO_LAND="1", CLAUDE_CODE_ENTRYPOINT="sdk-cli"))
        none = box.spool_events()
        hook(box, ORDER)
        one = box.spool_events()
        return none == [] and len(one) == 1, (none, one)


def t_a_run_s_message_is_not_his_words():
    bad = []
    for n in ("DETACHED BENCH RIMMANDRAKE_LIVING_WATER_THE_FOUNTAIN", "ROLE Operations rm-role-operations-1", "SOLO: MovingDunes review"):
        words, why = S.his_words('<cross-session-message from="uds:/x" from-name="%s" from-mode="bypass">\nThe line is closed.\n</cross-session-message>' % n, peers=[])
        if words is not None:
            bad.append((n, why))
    kept, _ = S.his_words('<cross-session-message from-name="HESTIA">He says: paint it blue.</cross-session-message>', peers=[])
    return not bad and kept is not None, (bad, kept)


def t_pasted_text_is_kept_apart_from_his_words():
    with Box() as box:
        hook(box, "Why did this fail?\n<pasted_content id=\"a\">Traceback (most recent call last):\n  boom</pasted_content>")
        hook(box, "<pasted_content id=\"b\">only a log\nline two</pasted_content>")
        evs = box.spool_events()
        good = (len(evs) == 1 and evs[0]["words"].startswith("Why did this fail?") and "Traceback" not in evs[0]["words"]
                and "[pasted text," in evs[0]["words"])
        return good, evs


def t_the_hook_never_blocks_a_turn():
    with Box() as box:
        bad_spool = os.path.join(box.d, "a_file")
        open(bad_spool, "w").close()
        r1 = hook(box, ORDER, env=box.window(RM_SAID_NO_LAND="1", RM_SAID_SPOOL=os.path.join(bad_spool, "spool.jsonl")))
        r2 = run([sys.executable, HOOK], box.window(RM_SAID_NO_LAND="1"), "{not json")
        r3 = run([sys.executable, STOP], box.window(RM_SAID_NO_LAND="1"), "{not json")
        good = (r1.returncode == 0 and "said" in r1.stderr
                and all(r.returncode == 0 and len(r.stderr.splitlines()) == 1 and r.stderr.strip()
                        for r in (r2, r3)))
        return good, (r1.returncode, r1.stderr, r2.returncode, r2.stderr, r3.returncode, r3.stderr)


def t_the_hook_adds_under_300_ms():
    with Box() as box:
        hook(box, "An earlier unbound message")
        payload = json.dumps({"session_id": "sess-1"})
        run([sys.executable, STOP], box.window(RM_SAID_NO_LAND="1"), payload)
        # Keep the first push busy longer than the hook budget. A synchronous hook waits for this marker.
        gate = os.path.join(box.origin, "hooks", "pre-receive")
        with open(gate, "w") as f:
            f.write("#!/bin/sh\nsleep 1\ntouch push-finished\n")
        os.chmod(gate, 0o755)
        finished = os.path.join(box.origin, "push-finished")
        took = []
        for i in range(5):
            t = time.monotonic()
            r = hook(box, "%s (%d)" % (ORDER, i), env=box.window())
            took.append(time.monotonic() - t)
            if r.returncode or "UNBOUND" not in r.stdout:
                return False, (r.stdout, r.stderr)
            if i == 0:
                returned_early = not os.path.exists(finished)
        med = statistics.median(took)
        # Wait for the background push before inspecting the origin or removing the fixture.
        deadline = time.monotonic() + 10
        while not os.path.exists(finished) and time.monotonic() < deadline:
            time.sleep(0.05)
        pushed = os.path.exists(finished)
        S.land()
        return med < 0.3 and returned_early and pushed, (med, took, returned_early, pushed)


def t_unicode_separators_survive_landing():
    with Box() as box:
        words = "Check the walk map\u2028Show me the result"
        hook(box, words)
        before = [e["words"] for e in box.spool_events()]
        result = S.land()
        after = [e["words"] for e in box.origin_events()]
        return before == after == [words] and S._read(box.spool) == "", (before, result, after)


def t_repeated_submissions_stay_distinct():
    with Box() as box:
        replies = [hook(box, ORDER) for _ in range(2)]
        keys = [e["key"] for e in box.spool_events()]
        good = len(set(keys)) == 2 and all(k in r.stdout for k, r in zip(keys, replies))
        return good, keys


def t_same_second_repeat_after_landing():
    with Box() as box:
        at = S.iso()
        first = entry(box, at=at)
        S.land()
        second = entry(box, at=at)
        return len(S.events()) == 2, (first["key"], second["key"])


def t_repeated_queued_words_match_once_each():
    with Box() as box:
        hook(box, ORDER)
        at = S.iso()
        records = [{"type": "attachment", "uuid": uid, "timestamp": at,
                    "attachment": {"type": "queued_command", "commandMode": "prompt",
                                   "origin": {"kind": "human"}, "prompt": ORDER}}
                   for uid in ("first", "second", "third")]
        path = _transcript(box, records)
        S.sweep(path, "sess-1")
        S.sweep(path, "sess-1")
        # Once the first record leaves the tail its submission must stay matched.
        path = _transcript(box, [dict(records[0], uuid="fourth")])
        S.sweep(path, "sess-1")
        evs = box.spool_events()
        uuids = {e.get("uuid") for e in evs}
        good = len({e["key"] for e in evs}) == len(evs) == 4 and uuids == {None, "second", "third", "fourth"}
        return good, evs


def t_queued_words_that_differ_in_spacing_stay_distinct():
    with Box() as box:
        missed, captured = "Paint it  blue.", "Paint it blue."
        at = S.iso()
        entry(box, captured, at=at)
        records = [{"type": "attachment", "uuid": uid, "timestamp": at,
                    "attachment": {"type": "queued_command", "commandMode": "prompt",
                                   "origin": {"kind": "human"}, "prompt": words}}
                   for uid, words in (("missed", missed), ("captured", captured))]
        path = _transcript(box, records)
        S.sweep(path, "sess-1")
        S.sweep(path, "sess-1")
        got = [(e["words"], e.get("uuid")) for e in box.spool_events()]
        return got == [(captured, None), (missed, "missed")], got


# ---------------------------------------------------------------------------------------------------------- landing

def t_a_failed_landing_loses_nothing_and_retries():
    with Box() as box:
        e1 = entry(box)
        e2 = entry(box, "Second order: keep the advanced zoom mod in every sitting.")
        run(["git", "-C", box.clone, "remote", "set-url", "origin", os.path.join(box.d, "gone.git")], box.genv)
        first = S.land()
        kept = [e["eid"] for e in box.spool_events()]
        run(["git", "-C", box.clone, "remote", "set-url", "origin", box.origin], box.genv)
        second = S.land()
        third = S.land()
        landed = [e["eid"] for e in box.origin_events()]
        good = ("NOT LANDED" in first and kept == [e1["eid"], e2["eid"]] and "LANDED" in second
                and landed == [e1["eid"], e2["eid"]] and box.spool_events() == [] and "empty" in third)
        # the readers still see both, from origin/main, after the spool emptied
        good = good and {e["eid"] for e in S.events()} >= set(landed)
        return good, (first, kept, second, third, landed)


# ---------------------------------------------------------------------------------------------------------- the Stop sweep

def _transcript(box, records):
    p = os.path.join(box.d, "t.jsonl")
    with open(p, "w") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")
    return p


def t_a_queued_message_is_captured_at_the_reply_end():
    with Box() as box:
        now = time.time()
        hook(box, ORDER)
        recs = [{"type": "user", "uuid": "u1", "sessionId": "sess-1", "timestamp": S.iso(now), "promptSource": "typed",
                 "origin": {"kind": "human"}, "message": {"role": "user", "content": ORDER}},
                {"type": "attachment", "uuid": "u2", "sessionId": "sess-1", "timestamp": S.iso(now + 5),
                 "attachment": {"type": "queued_command", "commandMode": "prompt", "origin": {"kind": "human"},
                                "prompt": "And file the ash colour question as a ticket."}},
                {"type": "user", "uuid": "u3", "sessionId": "sess-1", "timestamp": S.iso(now + 6),
                 "origin": {"kind": "task-notification"}, "message": {"role": "user", "content": "<task-notification>x"}},
                {"type": "user", "uuid": "u4", "sessionId": "sess-1", "timestamp": S.iso(now + 8), "promptSource": "typed",
                 "origin": {"kind": "human"}, "message": {"role": "user", "content": "Keep the Pyrelands ash dry."}}]
        p = _transcript(box, recs)
        payload = json.dumps({"session_id": "sess-1", "transcript_path": p, "stop_hook_active": False})
        before = S._read(box.spool)
        other_seat = dict(box.env, AGENT_SEAT="STEVE", RM_SAID_NO_LAND="1")
        detached = box.window(RM_ROLE_UNIT="rm-detached-x", RM_SAID_NO_LAND="1")
        for window, env in (("other seat", other_seat), ("detached run", detached)):
            stop = run([sys.executable, STOP], env, payload)
            if stop.returncode or stop.stdout or stop.stderr or S._read(box.spool) != before:
                return False, (window, stop.returncode, stop.stdout, stop.stderr, box.spool_events())
        r = run([sys.executable, STOP], box.window(RM_SAID_NO_LAND="1"), payload)
        r2 = run([sys.executable, STOP], box.window(RM_SAID_NO_LAND="1"), payload)
        words = [e["words"] for e in box.spool_events() if e["ev"] == "said"]
        want = [ORDER, "And file the ash colour question as a ticket.", "Keep the Pyrelands ash dry."]
        good = r.returncode == 0 and r2.returncode in (0, 2) and words == want   # the second Stop may hold: the entries are unbound
        return good, (words, r.stderr, r2.stderr)


# ---------------------------------------------------------------------------------------------------------- states

def _rows(box, *binds, his_order=False):
    e = entry(box)
    if binds:
        ev = {"ev": "bind", "eid": e["key"] + "-b", "key": e["key"], "at": S.iso(), "to": list(binds)}
        if his_order:
            ev["his_order"] = True
        S._append(box.spool, [ev])
    rows = S.entry_rows(S.events(), ledger_of(box))
    return [r for r in rows if r["key"] == e["key"]][0]


UNIT = "rm-detached-bench-make-the-grass-regrow-1797300000"


def t_an_entry_bound_to_a_run_clears_only_when_its_result_reads_done():
    with Box() as box:
        box.led({"seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_MAKE_GRASS_REGROW", "kind": "direct",
                 "title": "grass", "for": "BENCH", "mark": "open"})
        running = _rows(box, "unit:" + UNIT)["state"]
        box.led({"seat": "BENCH", "event": "note", "id": "RIMMANDRAKE_MAKE_GRASS_REGROW",
                 "text": "DETACHED run %s ended success (exited 0) after 9 s (model opus). Result: RESULT: X STATUS: LEFT "
                         "OPEN. more." % UNIT})
        left = S.entry_rows(S.events(), ledger_of(box))[0]["state"]
        box.led({"seat": "BENCH", "event": "note", "id": "RIMMANDRAKE_MAKE_GRASS_REGROW",
                 "text": "DETACHED run %s ended success (exited 0) after 9 s (model opus). Result: RESULT: X STATUS: "
                         "DONE SUMMARY: it regrows." % UNIT})
        done = S.entry_rows(S.events(), ledger_of(box))[0]["state"]
        return (running, left, done) == ("OPEN", "OPEN", "DONE"), (running, left, done)


def t_a_closed_direct_line_clears_its_entry_with_its_outcome():
    with Box() as box:
        box.led({"seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_SHOW_HIM_THE_GRASS", "kind": "direct",
                 "title": "show", "for": "BENCH", "mark": "mine"},
                {"seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_FIX_GRASS_CODE", "kind": "direct",
                 "title": "fix", "for": "BENCH", "mark": "mine"})
        before = _rows(box, "item:RIMMANDRAKE_SHOW_HIM_THE_GRASS")
        e2 = entry(box, "Land the grass fix too.")
        S._append(box.spool, [{"ev": "bind", "eid": e2["key"] + "-b", "key": e2["key"], "at": S.iso(),
                               "to": ["item:RIMMANDRAKE_FIX_GRASS_CODE"]}])
        box.led({"seat": "BENCH", "event": "close", "id": "RIMMANDRAKE_SHOW_HIM_THE_GRASS", "sha": "abc1234def",
                 "noCode": "told him at 6:10 PM PST, the grass regrew on the walk map", "reason": "direct line"},
                {"seat": "BENCH", "event": "close", "id": "RIMMANDRAKE_FIX_GRASS_CODE", "sha": "def567890abc1234",
                 "uncheckedLifted": True, "reason": "direct line: landed fix"})
        rows = {r["key"]: r for r in S.entry_rows(S.events(), ledger_of(box))}
        after, after2 = rows[before["key"]], rows[e2["key"]]
        shown, shown2 = "\n".join(S.row_lines(after)), "\n".join(S.row_lines(after2))
        good = (before["state"] == "OPEN" and after["state"] == "DONE"
                and "the grass regrew on the walk map" in shown
                and after2["state"] == "DONE" and "def567890abc" in shown2)
        return good, (before["state"], shown, shown2)


def t_a_filed_ticket_never_clears_an_entry():
    with Box() as box:
        box.led({"seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_FIX_ASH_COLOUR_BAR", "kind": "bug",
                 "title": "ash", "for": "BENCH"})
        w = _rows(box, "item:RIMMANDRAKE_FIX_ASH_COLOUR_BAR")
        wtext = "\n".join(S.row_lines(w))
    with Box() as box2:
        box2.led({"seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_FIX_ASH_COLOUR_BAR", "kind": "bug",
                  "title": "ash", "for": "BENCH"})
        t = _rows(box2, "item:RIMMANDRAKE_FIX_ASH_COLOUR_BAR", his_order=True)
    good = (w["state"] == "WAITING" and w["state"] in S.OPEN_STATES and "RIMMANDRAKE_FIX_ASH_COLOUR_BAR" in wtext
            and "filed" in wtext and "ago" in wtext and t["state"] == "TICKETED BY HIS ORDER"
            and t["state"] not in S.OPEN_STATES)
    return good, (w["state"], wtext, t["state"])


def t_only_answered_and_noted_release_by_hand():
    with Box() as box:
        a, b, c = entry(box, "Is the pipeline healthy?"), entry(box, "Nice work today."), entry(box)
        d, e = entry(box, "What time is the next walk?"), entry(box, "Which game is free?")
        r1 = said_cli(box, "noted", a["key"][:-1], b["key"], "--why", "a question and a remark: no act",
                      extra={"RM_SAID_NO_LAND": "1"})
        r2 = said_cli(box, "answered", d["key"], e["key"], "--why", "told him walk time and free game",
                      extra={"RM_SAID_NO_LAND": "1"})
        r_no = said_cli(box, "noted", c["key"], extra={"RM_SAID_NO_LAND": "1"})
        r_clear = said_cli(box, "clear", c["key"], extra={"RM_SAID_NO_LAND": "1"})
        rel = said_cli(box, "list", "--released")
        opn = said_cli(box, "list")
        good = (r1.returncode == 0 and r2.returncode == 0 and r_no.returncode != 0 and r_clear.returncode != 0
                and a["key"] in rel.stdout and b["key"] in rel.stdout and "no act" in rel.stdout
                and d["key"] in rel.stdout and e["key"] in rel.stdout and "walk time and free game" in rel.stdout
                and c["key"] in opn.stdout and a["key"] not in opn.stdout and d["key"] not in opn.stdout)
        return good, (r1.stdout + r1.stderr, r2.stdout + r2.stderr, r_no.stderr, rel.stdout, opn.stdout)


def t_bind_with_no_target_opens_a_direct_line_marked_mine():
    with Box() as box:
        e = entry(box)
        r = said_cli(box, "bind", e["key"], "--line", "Make the grass regrow on the walk map",
                     extra={"RM_SAID_NO_LAND": "1"})
        evs, w = ledger_of(box)
        lines = [i for i in w.items.values() if getattr(i, "direct", None)]
        binds = [x for x in box.spool_events() if x["ev"] == "bind"]
        good = (r.returncode == 0 and len(lines) == 1 and lines[0].direct[2] == "mine"
                and binds and binds[0]["to"] == ["item:" + lines[0].id])
        good2, got2 = _bind_when_landing_fails()
        return good and good2, (r.stdout, r.stderr, [(i.id, i.direct) for i in lines], binds, got2)


def _bind_when_landing_fails():
    """A direct line written but not landed (rimflow exit 4) is still bound: measured in the live proof of 2026-12-14,
    where `--publish` could not land a throwaway ledger and the bind was lost."""
    with Box() as box:
        e = entry(box)
        r = said_cli(box, "bind", e["key"], "--line", "A line whose landing fails", extra={"RM_SAID_NO_LAND": ""})
        binds = [x for x in S.events() if x["ev"] == "bind"]
        return r.returncode == 0 and len(binds) == 1 and "landing" in r.stdout, (r.stdout, r.stderr, binds)


def t_a_direct_line_of_said_bind_is_never_offered_to_a_lane():
    import list_home as LH
    with Box() as box:
        box.led({"seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_SHOW_HIM_THE_GRASS", "kind": "direct",
                 "title": "show him the grass", "for": "BENCH", "mark": "mine"},
                {"seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_FIX_SOME_PIPE_BUG", "kind": "bug",
                 "title": "a pipe bug", "for": "BENCH"})
        _, w = ledger_of(box)
        o = LH.offer(w.items, ["RIMMANDRAKE_SHOW_HIM_THE_GRASS", "RIMMANDRAKE_FIX_SOME_PIPE_BUG"], set(),
                     reading=lambda it: {"home": "pipeline:rimflow"}, game_pause={"on": False})
        good = "RIMMANDRAKE_SHOW_HIM_THE_GRASS" not in o["offer"] and "RIMMANDRAKE_FIX_SOME_PIPE_BUG" in o["offer"]
        return good, o


def t_the_reply_end_prints_an_unbound_entry_then_holds_it():
    with Box() as box:
        env = box.window(RM_SAID_NO_LAND="1")
        hook(box, ORDER)
        payload = json.dumps({"session_id": "sess-1", "transcript_path": "", "stop_hook_active": False})
        s1 = run([sys.executable, STOP], env, payload)
        nxt = hook(box, "Another thing: what time is it?")
        s2 = run([sys.executable, STOP], env, payload)
        k = [e for e in box.spool_events() if e["ev"] == "said"][0]["key"]
        S._append(box.spool, [{"ev": "bind", "eid": k + "-b", "key": k, "at": S.iso(), "to": ["unit:" + UNIT]}])
        k2 = [e for e in box.spool_events() if e["ev"] == "said"][1]["key"]
        S._append(box.spool, [{"ev": "answered", "eid": k2 + "-a", "key": k2, "at": S.iso(), "why": "the time"}])
        s3 = run([sys.executable, STOP], env, payload)
        # the lander may land and empty the spool before the reply ends: a landed entry is still read and marked
        hook(box, "A third order, landed before the reply ends.")
        S.land()
        s4 = run([sys.executable, STOP], env, payload)
        landed_first = box.spool_events() == [] and "said.py" in s4.stdout and s4.returncode == 0
        good = landed_first and (s1.returncode == 0 and "UNBOUND" in nxt.stdout and k in nxt.stdout and "rimflow said bind" in nxt.stdout
                and s2.returncode == 2 and k in s2.stderr and s3.returncode == 0)
        return good, (s1.returncode, s1.stdout, nxt.stdout, s2.returncode, s2.stderr, s3.returncode,
                      landed_first, s4.stdout)


def t_a_wake_prints_every_open_entry_of_any_window():
    import seat_restart as SR
    with Box() as box:
        box.led({"seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_WAKE_OPEN_DIRECT", "kind": "direct",
                 "title": "open direct", "for": "BENCH", "mark": "mine"},
                {"seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_WAKE_WAIT_TICKET", "kind": "bug",
                 "title": "wait ticket", "for": "BENCH"},
                {"seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_WAKE_DONE_DIRECT", "kind": "direct",
                 "title": "done direct", "for": "BENCH", "mark": "mine"},
                {"seat": "BENCH", "event": "close", "id": "RIMMANDRAKE_WAKE_DONE_DIRECT", "sha": "abc1234def",
                 "noCode": "finished", "reason": "done"})
        wait = entry(box, "Third order waiting on a ticket.", session="other-window", at="2026-12-14T22:00:00Z")
        old = entry(box, "First order the old window never bound.", session="old-window", at="2026-12-14T20:00:00Z")
        opn = entry(box, "Second order bound to a live direct line.", session="old-window", at="2026-12-14T21:00:00Z")
        fin = entry(box, "Closed order.", session="old-window", at="2026-12-14T19:00:00Z")
        rel = entry(box, "A question answered.", session="old-window", at="2026-12-14T19:30:00Z")
        S._append(box.spool, [
            {"ev": "bind", "eid": opn["key"] + "-b", "key": opn["key"], "at": S.iso(), "to": ["item:RIMMANDRAKE_WAKE_OPEN_DIRECT"]},
            {"ev": "bind", "eid": wait["key"] + "-b", "key": wait["key"], "at": S.iso(), "to": ["item:RIMMANDRAKE_WAKE_WAIT_TICKET"]},
            {"ev": "bind", "eid": fin["key"] + "-b", "key": fin["key"], "at": S.iso(), "to": ["item:RIMMANDRAKE_WAKE_DONE_DIRECT"]},
            {"ev": "answered", "eid": rel["key"] + "-a", "key": rel["key"], "at": S.iso()}])
        keep = (LM.EVENTS, LM.ITEMS, LM.CLOSED)
        try:
            LM.EVENTS, LM.ITEMS, LM.CLOSED = (box.ledger, os.path.join(box.d, "ledger", "items"),
                                              os.path.join(box.d, "ledger", "items", "closed"))
            lines = "\n".join(SR._wake_said_lines())
            short = SR._wake_said_lines(full=False)
        finally:
            LM.EVENTS, LM.ITEMS, LM.CLOSED = keep
        pos = [lines.find(k) for k in (old["key"], opn["key"], wait["key"])]
        good = (all(p >= 0 for p in pos) and pos[0] < pos[1] < pos[2]
                and "RIMMANDRAKE_WAKE_OPEN_DIRECT" in lines and "RIMMANDRAKE_WAKE_WAIT_TICKET" in lines
                and fin["key"] not in lines and rel["key"] not in lines)
        # the short page: the count by state and the command, then only the entry that nothing holds
        good = (good and len(short) == 2 and "STILL OPEN: 3 (UNBOUND 1, OPEN 1, WAITING 1)" in short[0]
                and "cli.py said list" in short[0] and old["key"] in short[1] and "First order the old window" in short[1])
        return good, (pos, lines, short)


def t_the_list_for_him_is_plain_words():
    with Box() as box:
        e = entry(box)
        r = said_cli(box, "list", "--for-him")
        good = (r.returncode == 0 and "Your message of" in r.stdout and ORDER[:40] in r.stdout
                and ("PST" in r.stdout or "PDT" in r.stdout) and "Where it stands" in r.stdout and e["key"] not in r.stdout)
        return good, r.stdout + r.stderr


def t_launch_said_binds_the_run_and_carries_his_words():
    import detached_helper as DH
    with Box() as box, patch.dict(os.environ, RM_SAID_NO_LAND="1"):
        e = entry(box)
        item = "RIMMANDRAKE_MAKE_GRASS_REGROW"
        task = "Inspect the walk map."
        argv = ["launch", "--seat", "BENCH", "--item", item, "--brief", task, "--budget-usd", "0", "--said"]
        buf = io.StringIO()
        with patch.object(DH, "launch", return_value=(0, "DETACHED " + UNIT)) as launch, \
                patch.object(DH, "PARK_READER", lambda: {}), \
                patch.object(DH, "HAND_ROUTER_FX", {"router_binds": False}), redirect_stdout(buf):
            refused = DH.main(argv + ["S20990101T000000Z-ffff"])
            launch.assert_not_called()
            rc = DH.main(argv + [e["key"][:14]])
            launch.assert_called_once()
            _, launched_item, brief = launch.call_args.args[:3]
        prefix, separator, _ = brief.partition(task)
        binds = [x for x in S.events() if x["ev"] == "bind"]
        good = (refused == 2 and "REFUSED" in buf.getvalue() and rc == 0 and launched_item == item
                and separator and ORDER in prefix and e["key"] in prefix and S.pacific(e["at"]) in prefix
                and len(binds) == 1 and binds[0]["key"] == e["key"]
                and sorted(binds[0]["to"]) == sorted(["unit:" + UNIT, "item:" + item]))
        return good, (brief, binds, rc, buf.getvalue())


def t_a_split_card_records_each_answer_once():
    from rimflow import cli
    long = "x" * 1400
    qs = [{"question": "Which pictures for the wrecked machines?", "header": "WM pictures", "answer": "Live walk",
           "picked": [{"label": "Live walk", "description": long}], "his_words": "", "others": []},
          {"question": "Does the smelter catch fire by repair step?", "header": "WM fire", "answer": "Yes, smelter only",
           "picked": [{"label": "Yes, smelter only", "description": long}], "his_words": "", "others": []},
          {"question": "Do repaired machines stay out of raid wealth?", "header": "WM wealth", "answer": "Yes, keep it out",
           "picked": [{"label": "Yes, keep it out", "description": long}], "his_words": "", "others": []}]
    by = "WM pictures → Live walk; WM fire → Yes, smelter only; WM wealth → Yes, keep it out"
    ev = {"seat": "OWNER", "event": "note", "id": "RIMMANDRAKE_BRING_HIM_A_SCOPE", "text": "his answers",
          "byCard": by, "card": {"answered": "2026-12-14T20:25:51Z", "key": "toolu_x", "questions": qs}}
    whole, rest = cli._split_card(ev)
    texts = [ev.get("byCard")] + [r.get("byCard") for r in rest]
    good = (whole is not None and len(rest) == 2 and texts == ["WM pictures → Live walk", "WM fire → Yes, smelter only",
                                                               "WM wealth → Yes, keep it out"])
    return good, texts


def t_the_audit_page_backfills_open_entries():
    with Box() as box:
        box.led({"seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_ADD_SAVED_SCENE_MAPS", "kind": "bug",
                 "title": "maps", "for": "BENCH"},
                {"seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_HALF_DONE_THING", "kind": "bug",
                 "title": "half", "for": "BENCH"},
                {"seat": "BENCH", "event": "close", "id": "RIMMANDRAKE_HALF_DONE_THING", "sha": "abc1234def",
                 "noCode": "done by hand", "reason": "test"})
        page = os.path.join(box.d, "audit.md")
        head = ("row | time PST | window | his words (short quote) | kind | recorded where | carried out (evidence) | "
                "route | state | open at window end / next window knew? | note")
        with open(page, "w") as f:
            f.write("# tables\n\n## 2026-12-13\n\n| %s |\n|---|---|---|---|---|---|---|---|---|---|---|\n" % head)
            f.write("| D13-01 | 13:59 | a1 | Make a picture of the two of us | ORDER | none | nothing | NONE | NOT DONE | no | - |\n")
            f.write("| D13-02 | 14:10 | a1 | Switch to normal conductor mode | ORDER | ledger | done | IN WINDOW | DONE | yes | - |\n")
            f.write("| D13-03 | 14:20 | a1 | Is the pipeline healthy? | QUESTION | none | answered | IN WINDOW | NOT DONE | - | - |\n")
            f.write("\n## 2026-12-14\n\n%s\n--- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ---\n" % head)
            f.write("D14-01 | 15:14 | b2 | \"I have asked for saved maps with scenes directly.\" | ORDER | "
                    "RIMMANDRAKE_ADD_SAVED_SCENE_MAPS | rule landed | TICKET | PARTLY DONE | no | -\n")
            f.write("D14-02 | 15:30 | b2 | Finish the half-done thing | ORDER | RIMMANDRAKE_HALF_DONE_THING | closed early | "
                    "TICKET | PARTLY DONE | no | -\n")
        r1 = said_cli(box, "backfill", page, "--apply", extra={"RM_SAID_NO_LAND": "1"})
        r2 = said_cli(box, "backfill", page, "--apply", extra={"RM_SAID_NO_LAND": "1"})
        evs = box.spool_events()
        said = {e["audit_row"]: e for e in evs if e["ev"] == "said"}
        binds = {e["key"]: e["to"] for e in evs if e["ev"] == "bind"}
        good = (r1.returncode == 0 and sorted(said) == ["D13-01", "D14-01", "D14-02"]
                and said["D14-01"]["words"] == "I have asked for saved maps with scenes directly."
                and said["D14-01"]["at"] == "2026-12-14T23:14:00Z"
                and binds.get(said["D14-01"]["key"]) == ["item:RIMMANDRAKE_ADD_SAVED_SCENE_MAPS"]
                and said["D14-02"]["key"] not in binds and r2.returncode == 0 and "0 new" in r2.stdout)
        return good, (r1.stdout + r1.stderr, r2.stdout, said, binds)


# ------------------------------------------------------------------------------------------- the one switch

def _stop(box, env, session="sess-1"):
    return run([sys.executable, STOP], env, json.dumps({"session_id": session, "transcript_path": "", "stop_hook_active": False}))


def t_the_switch_off_holds_nothing_and_prints_nothing():
    with Box() as box:
        box.switch(False)
        env = box.window(RM_SAID_NO_LAND="1")
        r1 = hook(box, ORDER, env=env)
        s1, s2, s3 = _stop(box, env), _stop(box, env), _stop(box, env)
        r2 = hook(box, "Another thing.", env=env)
        out = "".join(x.stdout + x.stderr for x in (r1, s1, s2, s3, r2))
        import seat_restart as SR
        wake = S.wake_lines()
        good = (out == "" and all(x.returncode == 0 for x in (r1, s1, s2, s3, r2)) and wake == []
                and SR._wake_said_lines() == [] and SR._wake_said_lines(full=False) == [])
        return good, (out, wake)


def t_the_switch_on_holds_as_before():
    with Box() as box:
        box.switch(True)
        env = box.window(RM_SAID_NO_LAND="1")
        r1 = hook(box, ORDER, env=env)
        _stop(box, env)
        s2 = _stop(box, env)
        wake = "\n".join(S.wake_lines())
        good = "SAID S" in r1.stdout and s2.returncode == 2 and "HELD" in s2.stderr and "HIS WORDS STILL OPEN" in wake
        return good, (r1.stdout, s2.returncode, s2.stderr, wake)


def t_an_unreadable_switch_acts_as_off_with_its_line():
    with Box() as box:
        env = box.window(RM_SAID_NO_LAND="1", RM_CONTROL_DB=os.path.join(box.d, "no_such_store.db"))
        r1 = hook(box, ORDER, env=env)
        s1, s2 = _stop(box, env), _stop(box, env)
        lines = [x for x in r1.stdout.splitlines() if x.strip()]
        good = (len(lines) == 1 and "could not be read" in lines[0] and "SAID S" not in r1.stdout
                and r1.returncode == 0 and s1.returncode == 0 and s2.returncode == 0 and "HELD" not in s2.stderr
                and "could not be read" in s2.stdout
                and any(e["ev"] == "said" for e in box.spool_events()))
        return good, (r1.stdout, r1.stderr, s2.returncode, s2.stdout, s2.stderr)


def t_capture_still_writes_when_the_switch_is_off():
    with Box() as box:
        box.switch(False)
        env = box.window(RM_SAID_NO_LAND="1")
        hook(box, ORDER, env=env)
        got = [e for e in box.spool_events() if e["ev"] == "said"]
        rows = S.entry_rows()
        listed = said_cli(box, "list").stdout
        good = len(got) == 1 and got[0]["words"] == ORDER and bool(rows) and got[0]["key"] in listed
        return good, (got, listed)


def t_the_switch_command_sets_and_prints_one_line():
    with Box() as box:
        p0 = said_cli(box, "switch")
        p1 = said_cli(box, "switch", "off", "--why", "he is typing a lot")
        p2 = said_cli(box, "switch")
        show = run([sys.executable, os.path.join(HERE, "control.py"), "show"], box.env).stdout
        p3 = said_cli(box, "switch", "on", "--why", "back")
        show2 = run([sys.executable, os.path.join(HERE, "control.py"), "show"], box.env).stdout
        good = (p0.stdout.startswith("binding of his words: ON") and p1.stdout == p2.stdout
                and p2.stdout.startswith("binding of his words: OFF") and "he is typing a lot" in p2.stdout
                and "binding of his words: OFF" in show and p3.stdout.startswith("binding of his words: ON")
                and "binding of his words" not in show2 and len(p2.stdout.splitlines()) == 1)
        return good, (p0.stdout, p1.stdout, p2.stdout, p3.stdout, show[:600], show2[:300])


def t_a_message_the_said_record_holds_is_not_printed_twice():
    import wake_words as WW
    with Box() as box:
        entry(box, "Please move the SteveDesktop lane to run live games tonight and report back.",
              session="old-window", at="2026-12-14T20:00:00Z")
        held, err = WW.said_words_held()
        ts = S.epoch("2026-12-14T20:00:30Z")
        words = WW.norm("Please move the SteveDesktop lane to run live games tonight and report back.")
        other = WW.norm("A different message about the art of the chronicle panels today.")
        good = (err is None and bool(held) and WW.held_by_said(held, ts, words)
                and not WW.held_by_said(held, ts, other) and not WW.held_by_said(held, ts + 7200, words))
        return good, "held=%r err=%r" % (held, err)


def main():
    tests = (t_unicode_separators_survive_landing, t_repeated_submissions_stay_distinct,
             t_same_second_repeat_after_landing, t_repeated_queued_words_match_once_each,
             t_queued_words_that_differ_in_spacing_stay_distinct,
             t_a_typed_message_is_on_disk_before_the_model_starts, t_hook_text_and_restart_prompts_are_not_captured,
             t_a_run_s_message_is_not_his_words, t_pasted_text_is_kept_apart_from_his_words, t_the_hook_never_blocks_a_turn, t_the_hook_adds_under_300_ms,
             t_a_failed_landing_loses_nothing_and_retries, t_a_queued_message_is_captured_at_the_reply_end,
             t_an_entry_bound_to_a_run_clears_only_when_its_result_reads_done,
             t_a_closed_direct_line_clears_its_entry_with_its_outcome, t_a_filed_ticket_never_clears_an_entry,
             t_only_answered_and_noted_release_by_hand, t_bind_with_no_target_opens_a_direct_line_marked_mine,
             t_a_direct_line_of_said_bind_is_never_offered_to_a_lane, t_the_reply_end_prints_an_unbound_entry_then_holds_it,
             t_a_wake_prints_every_open_entry_of_any_window, t_the_list_for_him_is_plain_words,
             t_launch_said_binds_the_run_and_carries_his_words, t_a_split_card_records_each_answer_once,
             t_the_audit_page_backfills_open_entries, t_the_switch_off_holds_nothing_and_prints_nothing,
             t_the_switch_on_holds_as_before, t_an_unreadable_switch_acts_as_off_with_its_line,
             t_capture_still_writes_when_the_switch_is_off, t_the_switch_command_sets_and_prints_one_line,
             t_a_message_the_said_record_holds_is_not_printed_twice)
    only = set(sys.argv[1:])
    bad = 0
    for t in tests:
        if only and t.__name__ not in only:
            continue
        try:
            good, got = t()
        except SystemExit as e:
            good, got = False, "SystemExit %s" % e
        except Exception:  # noqa: BLE001
            good, got = False, traceback.format_exc()[-1500:]
        print("%s  %s%s" % ("ok   " if good else "FAIL ", t.__name__, "" if good else ": %s" % (got,)))
        bad += not good
    shutil.rmtree(TMP, ignore_errors=True)
    print("%d of %d tests failed" % (bad, len(tests) if not only else len(only)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
