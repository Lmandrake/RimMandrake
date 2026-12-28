#!/usr/bin/env python3
"""selftest_temporary_stop.py: the promises of design/specs/2026-12-15-temporary-stop/boundary.md (each t_ function is
one promise, by name). Offline: a temporary control store and a fixed clock. Written before temporary_stop.py and seen
failing on the base (the module absent; `control._switch` writing no class).

    python3 src/RimMandrake/rimflow/selftest_temporary_stop.py
"""
import atexit
import json
import os
import shutil
import sys
import tempfile
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils"), os.path.join(REPO, "src", "RimMandrake")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True

os.environ["RM_UNDER_SELFTEST"] = "1"
os.environ["RM_CONTROL_SNAPSHOT"] = ""
os.environ["RM_HOST"] = "selftest-host"     # never SteveDesktop: the store under test is read, not Archmagi's copy
TMP = tempfile.mkdtemp(prefix="selftest_temporary_stop_")
atexit.register(shutil.rmtree, TMP, True)
NOW = 1_800_000_000.0
DAY = 86400


def fresh():
    d = tempfile.mkdtemp(prefix="ts_", dir=TMP)
    p = os.path.join(d, "control.db")
    os.environ["RM_CONTROL_DB"] = p
    import control as C
    C.init(p)
    return C, p


def TS():
    import temporary_stop
    return temporary_stop


def row(C, p, scope, layer="control"):
    c = C.read(p)
    try:
        r = c.execute("SELECT * FROM switches WHERE scope=? AND layer=?", (scope, layer)).fetchone()
        return dict(r) if r else None
    finally:
        c.close()


def t_a_stop_with_no_age_out_gets_one_day():
    C, p = fresh()
    ts = TS()
    C.switch("mod:Graffiti", True, "account pacing", p=p, now=NOW)
    r = row(C, p, "mod:Graffiti")
    rec = json.loads(r["extra"])["temporary_stop"]
    assert rec["ages_out_at"] == NOW + DAY, rec
    assert r["until"] == NOW + DAY, r["until"]
    assert ts.kind(r) == "temporary", ts.kind(r)
    # the same through `pipe stop` on a scope, which writes its own row
    C.stop("family:chronicle_scan", "at_easy_spot", "pacing", p=p, now=NOW, killer=lambda *a, **k: None)
    r2 = row(C, p, "family:chronicle_scan")
    assert ts.kind(r2) == "temporary" and r2["until"] == NOW + DAY, r2


def t_a_missing_part_is_filled_and_marked():
    C, p = fresh()
    ts = TS()
    targets = ["mod:Graffiti", "family:chronicle_scan"]
    o = NS(target=targets.copy(), why="account pacing", owner_said=None, per_ruling=None, idem=None, end=None,
           design_ok=False, what=None, until=None, ages_out=None, standing=None)
    lines = C.cmd_switch(o, True, p=p, now=NOW)
    records = []
    for scope in targets:
        saved = row(C, p, scope)
        assert saved is not None, scope
        rec = json.loads(saved["extra"])["temporary_stop"]
        assert rec["targets"] == targets, rec
        assert saved["until"] == rec["ages_out_at"] == NOW + DAY, saved
        records.append(rec)
    assert records[0] == records[1], records
    text = "\n".join(lines)
    for part in ("WHAT:", "WHY:", "EXPECTED END:", "AGES OUT:"):
        assert part in text, (part, text)
    assert text.count(ts.MISSING_MARK) == 3, text      # what, expected end and age-out were filled; why was given
    assert "not stated" in text, text
    assert "Graffiti" in text and "-> OFF" not in text or "TEMPORARY STOP" in text, text


def t_a_stop_past_its_age_out_lifts_and_logs():
    C, p = fresh()
    ts = TS()
    log = os.path.join(TMP, "conductor_%d.md" % os.getpid())
    C.switch("mod:Graffiti", True, "account pacing", p=p, now=NOW,
             extra={"temporary_stop": ts.record(["mod:Graffiti"], what="builder starts on Graffiti",
                                                why="account pacing", expected_end="the reset of Wed",
                                                ages_out=str(2 * 3600) + "s", stated_by="user",
                                                owner_words="stop Graffiti for now", now=NOW)[0]})
    assert ts.sweep(True, now=NOW + 3600, p=p, log=log) == []      # not yet
    deadline = NOW + 2 * 3600
    c = C.read(p)
    try:
        assert [r["scope"] for r in C.blocking(c, ["mod:Graffiti"], deadline - 1)] == ["mod:Graffiti"]
        assert C.blocking(c, ["mod:Graffiti"], deadline) == []
    finally:
        c.close()
    assert row(C, p, "mod:Graffiti") is not None
    out = ts.sweep(True, now=deadline + 1, p=p, log=log)
    assert [x["scope"] for x in out] == ["mod:Graffiti"], out
    assert row(C, p, "mod:Graffiti") is None
    c = C.read(p)
    try:
        a = c.execute("SELECT * FROM acts ORDER BY rev DESC LIMIT 1").fetchone()
    finally:
        c.close()
    parts = ("WHAT: builder starts on Graffiti", "WHY: account pacing",
             "EXPECTED END: the reset of Wed", "AGES OUT: " + ts.pac(deadline))
    assert a["kind"] == "on" and all(part in a["why"] for part in parts), dict(a)
    with open(log, encoding="utf-8") as stream:
        aged_out = [line for line in stream if "TEMPORARY STOP AGED OUT" in line]
    assert len(aged_out) == 1 and all(part in aged_out[0] for part in parts), aged_out


def t_a_standing_hold_never_ages_out():
    C, p = fresh()
    ts = TS()
    C.switch("mod:Cauldron", True, "biome mods are held", p=p, now=NOW,
             extra={"standing": {"rule": "CLAUDE.md §Biome mods on hold"}})
    C.hold_owner("PyrelandsMechanics", "We are not ready to do faction work yet.", p=p, now=NOW)
    r = row(C, p, "mod:Cauldron")
    assert r["until"] is None and ts.kind(r) == "standing", r
    assert ts.kind(row(C, p, "mod:PyrelandsMechanics", "owner")) == "standing"
    assert ts.sweep(True, now=NOW + 400 * DAY, p=p, log=os.path.join(TMP, "never.md")) == []
    assert row(C, p, "mod:Cauldron") is not None and row(C, p, "mod:PyrelandsMechanics", "owner") is not None


def t_an_unclassed_switch_off_is_refused_at_publish():
    ts = TS()
    assert ts.publish_scan() == [], ts.publish_scan()        # the tree today: every writer classifies
    bad = os.path.join(TMP, "new_writer.py")
    with open(bad, "w") as f:
        f.write("def off(c):\n    c.execute(\"INSERT OR REPLACE INTO switches (scope, layer, why) VALUES (?,?,?)\", "
                "('mod:X', 'control', 'x'))\n")
    hits = ts.publish_scan([bad])
    assert hits and "new_writer.py" in hits[0], hits
    with open(bad, "w") as f:
        f.write('def clear(c):\n    c.execute("UPDATE switches SET extra = NULL")\n')
    hits = ts.publish_scan([bad])
    assert hits and "new_writer.py" in hits[0], hits
    good = os.path.join(TMP, "reader.py")
    with open(good, "w") as f:
        f.write("def r(c):\n    return c.execute(\"SELECT * FROM switches\").fetchall()\n")
    assert ts.publish_scan([good]) == []


def t_pipe_show_prints_two_lists():
    from unittest.mock import patch
    C, p = fresh()
    ts = TS()
    C.switch("mod:Graffiti", True, "account pacing", p=p, now=NOW)
    C.switch("mod:Cauldron", True, "biome", p=p, now=NOW, extra={"standing": {"rule": "biome mods on hold"}})
    c = C.connect(p)
    try:
        c.execute("INSERT INTO switches (scope, layer, why, date, act) VALUES ('mod:Old','control','old','x','ct_x')")
        c.commit()
    finally:
        c.close()
    with patch.dict(os.environ, RM_CONTROL_MODS="Graffiti,Cauldron,Alpha,Beta"), patch.object(C, "game_lines", return_value=[]):
        lines = C.show(p=p, now=NOW)
    text = "\n".join(lines)
    i_t, i_s, i_u = text.index("TEMPORARY STOPS (1)"), text.index("STANDING HOLDS (1)"), text.index("UNCLASSED (1)")
    assert i_t < i_s < i_u, text
    assert "mod:Graffiti" in text[i_t:i_s] and "24 h left" in text[i_t:i_s], text
    assert "mod:Cauldron" in text[i_s:i_u] and "biome mods on hold" in text[i_s:i_u], text
    assert "mod:Old" in text[i_u:], text


def t_a_stop_whose_expected_end_has_passed_reads_due():
    from unittest.mock import patch
    C, p = fresh()
    ts = TS()
    rec = ts.record(["mod:Graffiti"], what="x", why="y", expected_end="2027-01-15 10:00", ages_out="3d",
                    stated_by="conductor", owner_words=None, now=NOW)[0]
    C.switch("mod:Graffiti", True, "y", p=p, now=NOW, extra={"temporary_stop": rec})
    end = rec["expected_end_at"]
    assert end, rec
    r = C.switches(p, end + 60)[0]
    assert ts.due(r, end + 60) and not ts.due(r, end - 60)
    assert "DUE" in "\n".join(ts.lists([r], end + 60)) and ts.mod_label([r], end + 60).startswith("TEMPORARY STOP DUE")
    with patch.dict(os.environ, RM_CONTROL_MODS="Graffiti"), patch.object(C, "game_lines", return_value=[]):
        lines = C.show(p=p, now=end + 60)
    mod_line = next(line for line in lines if line.startswith("Graffiti "))
    assert "TEMPORARY STOP DUE" in mod_line, mod_line


def t_the_copy_carries_the_class():
    C, p = fresh()
    ts = TS()
    C.switch("mod:Graffiti", True, "pacing", p=p, now=NOW)
    C.switch("mod:Cauldron", True, "biome", p=p, now=NOW, extra={"standing": {"rule": "biome mods on hold"}})
    import control_snapshot as SNAP
    doc = SNAP.build(p=p, now=NOW) if "now" in SNAP.build.__code__.co_varnames else SNAP.build(p=p)
    by = {s["scope"]: s for s in doc["switches"]}
    assert "temporary_stop" in json.loads(by["mod:Graffiti"]["extra"]), by["mod:Graffiti"]
    path = os.path.join(TMP, "copy_%d.json" % os.getpid())
    with open(path, "w") as f:
        json.dump(doc, f)
    orig = SNAP.read_copy
    SNAP.read_copy = lambda now=None, **k: orig(path, now=now, max_age_s=10 ** 9)
    try:
        rows, _, why = C._switches_of_copy(NOW)
    finally:
        SNAP.read_copy = orig
    assert why is None, why
    kinds = {r["scope"]: ts.kind(r) for r in rows}
    assert kinds == {"mod:Graffiti": "temporary", "mod:Cauldron": "standing"}, kinds


def t_each_limit_names_its_danger():
    src = open(os.path.join(HERE, "temporary_stop.py"), encoding="utf-8").read()
    i = src.index("DEFAULT_AGE_OUT_S =")
    head = src[:i].rsplit("\n\n", 1)[-1]
    assert "danger=" in head and "evidence=" in head, head


def main():
    failed = 0
    tests = [t_a_stop_with_no_age_out_gets_one_day, t_a_missing_part_is_filled_and_marked,
             t_a_stop_past_its_age_out_lifts_and_logs, t_a_standing_hold_never_ages_out,
             t_an_unclassed_switch_off_is_refused_at_publish, t_pipe_show_prints_two_lists, t_a_stop_whose_expected_end_has_passed_reads_due,
             t_the_copy_carries_the_class, t_each_limit_names_its_danger]
    for t in tests:
        try:
            t()
            print("PASS", t.__name__)
        except Exception as e:  # noqa: BLE001 - a promise whose test cannot run is a FAIL, never a crash
            failed += 1
            print("FAIL", t.__name__, "%s: %s" % (type(e).__name__, str(e)[:400]))
    print("FAILED %d of %d" % (failed, len(tests)) if failed else "ALL PASS (%d)" % len(tests))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
