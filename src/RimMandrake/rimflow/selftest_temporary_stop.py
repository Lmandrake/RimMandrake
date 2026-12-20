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
    C.stop("family:look_cal", "at_easy_spot", "pacing", p=p, now=NOW, killer=lambda *a, **k: None)
    r2 = row(C, p, "family:look_cal")
    assert ts.kind(r2) == "temporary" and r2["until"] == NOW + DAY, r2


def t_a_missing_part_is_filled_and_marked():
    C, p = fresh()
    ts = TS()
    targets = ["mod:Graffiti", "family:look_cal"]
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
    assert a["kind"] == "on" and "WHAT: builder starts on Graffiti" in a["why"] and "AGES OUT" in a["why"], dict(a)
    body = open(log, encoding="utf-8").read()
    assert "TEMPORARY STOP AGED OUT" in body and "WHY: account pacing" in body and "EXPECTED END: the reset" in body, body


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


def t_the_migration_changes_no_on_or_off_state():
    C, p = fresh()
    ts = TS()
    c = C.connect(p)
    try:     # rows as the store holds them today: no class (written before this page)
        for scope, why, said in (("mod:Pyrelands", "his order of 11:12 AM PST 2026-12-14: stop", "please stop the mods"),
                                 ("mod:Cauldron", "undo of my switch-on", "I'd like to spend our tokens"),
                                 ("family:look_cal", "TEMPORARY STOP by the Conductor. WHAT: look runs. WHY: pacing. "
                                                     "EXPECTED END: the resets. AGES OUT: Wed Dec 16 3:00 PM PST.", None),
                                 ("item:RIMMANDRAKE_X_Y_Z", "stopped (at_easy_spot): old", None)):
            c.execute("INSERT INTO switches (scope, layer, why, said, date, until, act) VALUES (?,?,?,?,?,?,?)",
                      (scope, "control", why, said, "2026-12-14", None, "ct_test_" + scope))
        c.commit()
    finally:
        c.close()
    scopes = ["mod:Pyrelands", "mod:Cauldron", "family:look_cal", "item:RIMMANDRAKE_X_Y_Z", "mod:Graffiti"]

    def state(at):
        c = C.read(p)
        try:
            return {s: sorted((r["scope"], r["layer"]) for r in C.blocking(c, [s], at)) for s in scopes}
        finally:
            c.close()
    before = state(NOW)
    done = ts.migrate(True, now=NOW, p=p, table={"mod:Cauldron": {"standing": "CLAUDE.md §Biome mods on hold"}})
    assert before == state(NOW), (before, state(NOW))
    assert len(done) == 4, done
    assert ts.kind(row(C, p, "mod:Cauldron")) == "standing"
    pyr = row(C, p, "mod:Pyrelands")
    assert ts.kind(pyr) == "temporary" and pyr["until"] == NOW + DAY, pyr
    lc = json.loads(row(C, p, "family:look_cal")["extra"])["temporary_stop"]
    assert lc["what"] == "look runs." and lc["expected_end"] == "the resets.", lc
    assert ts.migrate(True, now=NOW + 5, p=p) == []          # a second run finds nothing left to class


def t_migration_preserves_live_holds_and_stop_deadlines():
    C, p = fresh()
    with C.txn(p) as c:
        c.executemany("INSERT INTO switches (scope, layer, why, said, date, until, act) "
                      "VALUES (?, 'control', ?, ?, '2026-12-14', ?, ?)", [
            ("mod:Cauldron", "biome", None, NOW + 60, "ct_biome"),
            ("family:look_cal", "WHAT: looks WHY: pacing AGES OUT: 2026-12-14", None, None, "ct_old"),
            ("mod:Graffiti", "pacing", "please stop", NOW + 60, "ct_user")])
    TS().migrate(True, now=NOW, p=p)
    deadlines = {s: row(C, p, s)["until"] for s in ("mod:Cauldron", "family:look_cal", "mod:Graffiti")}
    assert deadlines == {"mod:Cauldron": None, "family:look_cal": NOW + DAY, "mod:Graffiti": NOW + DAY}, deadlines


def t_pipe_show_prints_two_lists():
    from unittest.mock import patch
    C, p = fresh()
    import control_settings as settings
    ts = TS()
    C.switch("mod:Graffiti", True, "account pacing", p=p, now=NOW)
    C.switch("mod:Cauldron", True, "biome", p=p, now=NOW, extra={"standing": {"rule": "biome mods on hold"}})
    c = C.connect(p)
    try:
        c.execute("INSERT INTO switches (scope, layer, why, date, act) VALUES ('mod:Old','control','old','x','ct_x')")
        c.commit()
    finally:
        c.close()
    settings.migrate("mods-at-once", p=p)
    settings.set_values({ts.COUNT_SETTING: 1}, "one at a time", p=p)
    with patch.dict(os.environ, RM_CONTROL_MODS="Graffiti,Cauldron,Alpha,Beta"), \
            patch.object(C, "game_lines", return_value=[]), patch("mod_next.tick_reading", return_value=(None, None, "offline")):
        lines = C.show(p=p, now=NOW)
    waiting = next(line for line in lines if line.startswith("Beta "))
    assert "WAITING (place 1 " in waiting and "OFF" not in waiting, waiting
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
    empty_concepts = tempfile.mkdtemp(prefix="due_concepts_", dir=TMP)
    with patch.dict(os.environ, RM_CONTROL_MODS="Graffiti", RM_CONTROL_CONCEPTS=empty_concepts), \
            patch.object(C, "game_lines", return_value=[]), \
            patch("mod_next.tick_reading", return_value=(None, None, "offline")):
        lines = C.show(p=p, now=end + 60)
    mod_line = next(line for line in lines if line.startswith("Graffiti "))
    assert "TEMPORARY STOP DUE" in mod_line, mod_line


def t_a_waiting_mod_reads_waiting_never_off():
    ts = TS()
    order = ts.count_order(["A", "B", "C", "D"], stopped={"B"}, n=2)
    lab = ts.count_label(order["D"], 2)
    assert lab.startswith("WAITING") and "place 1 " in lab, lab
    for word in ("OFF", "off", "stopped", "paused", "switched"):
        assert word not in lab, lab
    import maturation_dispatch as MD
    rows = [{"mod": m, "decision": "launch", "why": "w"} for m in "ACD"]
    MD.count_gate({"advancing": ["A", "B", "C", "D"], "mods_at_once": 2}, rows, ["A", "C", "D"], {"B": {}})
    d = [r for r in rows if r["mod"] == "D"][0]
    assert d["decision"] == "waiting" and d["why"].startswith("WAITING") and "OFF" not in d["why"], d


def t_the_count_admits_the_first_mods_in_order():
    ts = TS()
    order = ts.count_order(["A", "B", "C", "D", "E"], stopped={"B"}, n=2)
    assert order["A"] == ("worked", 1) and order["C"] == ("worked", 2), order
    assert order["D"] == ("waiting", 1) and order["E"] == ("waiting", 2), order
    assert "B" not in order
    import maturation_dispatch as MD
    rows = [{"mod": m, "decision": "launch", "why": "w"} for m in "ACDE"]
    left = MD.count_gate({"advancing": list("ABCDE"), "mods_at_once": 2}, rows, list("ACDE"), {"B": {}})
    assert left == ["A", "C"], left
    # a count that is not set yet (before its migration) admits every mod: today's behaviour
    assert MD.count_gate({"advancing": list("ABCDE"), "mods_at_once": None}, rows, list("ACDE"), {}) == list("ACDE")


def t_a_passed_mod_takes_no_place():
    ts = TS()
    advancing = ["Graffiti", "Held", "First", "WreckedMachines", "Second", "UtilityCreatures", "Unknown", "First"]
    stages = {m: "passed" for m in ("Graffiti", "WreckedMachines", "UtilityCreatures")}
    stages.update(First="in_game", Second="his_walk")
    order = ts.count_order(advancing, {"Held"}, 1, stages=stages)
    assert order == {"First": ("worked", 1), "Second": ("waiting", 1), "Unknown": ("waiting", 2)}, order
    assert ts.count_order(advancing, {"Held"}, None, stages=stages) == {
        "First": ("worked", 1), "Second": ("worked", 2), "Unknown": ("worked", 3)}, \
        ts.count_order(advancing, {"Held"}, None, stages=stages)
    assert ts.count_order(list(stages)[:3], set(), 1, stages=stages) == {}
    # A new version re-enters the order; passing a mod releases its place immediately.
    stages["Graffiti"] = "offline_build"
    stages["First"] = "passed"
    order = ts.count_order(advancing, {"Held"}, 1, stages=stages)
    assert order == {"Graffiti": ("worked", 1), "Second": ("waiting", 1), "Unknown": ("waiting", 2)}, order


def t_the_count_gate_skips_passed_mods():
    import maturation_dispatch as MD
    rows = [{"mod": m, "stage": stage, "decision": decision, "why": "w"} for m, stage, decision in (
        ("Graffiti", "passed", "passed"), ("WreckedMachines", "passed", "passed"),
        ("First", "in_game", "launch"), ("UtilityCreatures", "passed", "passed"),
        ("Second", "his_walk", "launch"), ("Live", "in_game", "running"))]
    before = [dict(r) for r in rows]
    cfg = {"advancing": [r["mod"] for r in rows], "mods_at_once": 1}
    left = MD.count_gate(cfg, rows, ["First", "Second"], {})
    assert left == ["First"], (left, rows)
    assert rows[:4] == before[:4] and rows[5] == before[5], rows
    assert rows[4]["decision"] == "waiting" and "place 1 in line" in rows[4]["why"], rows[4]
    assert MD.count_gate(cfg, rows, ["Second"], {"First": {}}) == ["Second"]


def t_pipe_show_excludes_passed_mods_from_the_count():
    import subprocess
    from unittest.mock import patch
    C, p = fresh()
    import control_settings as settings
    settings.migrate("mods-at-once", p=p)
    settings.set_values({TS().COUNT_SETTING: 1}, "offline fixture", p=p)
    stages = {"Graffiti": "passed", "WreckedMachines": "passed", "PassedMod": "passed", "First": "in_game",
              "UtilityCreatures": "passed", "Second": "his_walk", "Unlisted": "in_game"}
    concepts = tempfile.mkdtemp(prefix="concepts_", dir=TMP)
    for mod, stage in stages.items():
        vdir = os.path.join(concepts, mod, "version")
        os.makedirs(vdir)
        with open(os.path.join(vdir, "stage_record.json"), "w", encoding="utf-8") as f:
            json.dump({"stage": stage}, f)
    # Minimal-clone guard (selftest_control t_clones class): control.py show runs with only its lightweight siblings
    # and never imports maturation.py, reading stage_record.json directly from RM_CONTROL_CONCEPTS.
    clone_root = tempfile.mkdtemp(prefix="minclone_", dir=TMP)
    clone_rf = os.path.join(clone_root, "src", "RimMandrake", "rimflow")
    os.makedirs(clone_rf)
    for sib in ("control.py", "probe_result.py", "pinned_py.py", "mod_next.py", "settings_source.py", "test_process.py", "temporary_stop.py"):
        shutil.copy(os.path.join(HERE, sib), clone_rf)
    md_dir = tempfile.mkdtemp(prefix="md_", dir=TMP)
    env = dict(os.environ, RM_CONTROL_DB=p, RM_CONTROL_CONCEPTS=concepts, RM_CONTROL_UNSEEDED="1",
               RM_CONTROL_MODS=",".join(list(stages)[:-1]), RM_MATURATION_DISPATCH_DIR=md_dir,
               RM_PIPE_ROOT=clone_root, RM_CONTROL_SNAPSHOT="", RM_HOST="selftest-host")
    r = subprocess.run([sys.executable, os.path.join(clone_rf, "control.py"), "show"], capture_output=True, text=True,
                       # budget: danger=a hung pipe show subprocess stalls selftest_temporary_stop; evidence=pipe show runs under 1 s in selftest_control t_verbs; longest=1s (selftest_control)
                       timeout=30, env=env)
    assert r.returncode == 0, (r.returncode, r.stdout, r.stderr)
    out_lines = r.stdout.splitlines()
    sub_count = next(line for line in out_lines if line.startswith("COUNT OF MODS AT ONCE:"))
    assert "worked: First, Second; waiting: none" in sub_count, sub_count
    for m in ("Graffiti", "WreckedMachines", "PassedMod", "UtilityCreatures"):
        line = next(line for line in out_lines if line.startswith(m + " "))
        assert "PASSED (takes no count place)" in line, line
    # A stale tick has the opposite readings; the stage records under RM_CONTROL_CONCEPTS decide current count membership.
    tick = {"mods": {m: {"stage": "in_game" if s == "passed" else "passed"} for m, s in stages.items()}}
    with patch.dict(os.environ, {"RM_CONTROL_CONCEPTS": concepts}), \
            patch.object(C, "known_mods", return_value=list(stages)[:-1]), \
            patch.object(C, "game_lines", return_value=[]), \
            patch("mod_next.tick_reading", return_value=(tick, None, None)):
        lines = C.show(p=p, now=NOW)
        selected = C.show(mod="First", p=p, now=NOW)
    count = next(line for line in lines if line.startswith("COUNT OF MODS AT ONCE:"))
    assert "worked: First; waiting: Second" in count, count
    assert count in selected, selected
    for m in ("Graffiti", "WreckedMachines", "PassedMod", "UtilityCreatures"):
        line = next(line for line in lines if line.startswith(m + " "))
        assert "PASSED (takes no count place)" in line, line
    assert "WORKED (1 of the count 1)" in next(line for line in lines if line.startswith("First "))
    assert "WAITING (place 1 " in next(line for line in lines if line.startswith("Second "))
    assert "ON (not in the advancing order)" in next(line for line in lines if line.startswith("Unlisted "))


def t_a_count_of_zero_works_no_mod():
    """His order of 6:24 PM PST 2026-12-16: the count of mods at once set to 0 is accepted; every unfinished advancing
    mod that is neither stopped nor held reads WAITING, the tick launches none of them, a passed mod still reads PASSED
    and `pipe show` renders the COUNT OF MODS AT ONCE line at 0."""
    from unittest.mock import patch
    ts = TS()
    stages = {"Graffiti": "passed", "First": "in_game", "Held": "in_game", "Second": "his_walk"}
    order = ts.count_order(list(stages), {"Held"}, 0, stages=stages)
    assert order == {"First": ("waiting", 1), "Second": ("waiting", 2)}, order
    assert ts.count_label(order["First"], 0) == "WAITING (place 1 in line; the count of mods at once is 0)"
    import maturation_dispatch as MD
    rows = [{"mod": m, "stage": st, "decision": "passed" if st == "passed" else "launch", "why": "w"}
            for m, st in stages.items()]
    left = MD.count_gate({"advancing": list(stages), "mods_at_once": 0}, rows, ["First", "Second"], {"Held": {}})
    assert left == [], (left, rows)
    assert all(r["decision"] == "waiting" for r in rows if r["mod"] in ("First", "Second")), rows
    assert rows[0]["decision"] == "passed", rows[0]
    C, p = fresh()
    import control_settings as settings
    settings.migrate("mods-at-once", p=p)
    settings.set_values({ts.COUNT_SETTING: 0}, "offline fixture", p=p)
    # the tick reads the count through read_count (maturation_dispatch.py, "mods_at_once" not in cfg): 0 stays 0
    assert ts.read_count(p) == (0, None), ts.read_count(p)
    C.hold_owner("Held", "held in fixture", p=p, now=NOW)
    concepts = tempfile.mkdtemp(prefix="concepts0_", dir=TMP)
    for mod, stage in stages.items():
        vdir = os.path.join(concepts, mod, "version")
        os.makedirs(vdir)
        with open(os.path.join(vdir, "stage_record.json"), "w", encoding="utf-8") as f:
            json.dump({"stage": stage}, f)
    with patch.dict(os.environ, {"RM_CONTROL_CONCEPTS": concepts}), \
            patch.object(C, "known_mods", return_value=list(stages)), \
            patch.object(C, "game_lines", return_value=[]), \
            patch("mod_next.tick_reading", return_value=(None, None, "offline")):
        lines = C.show(p=p, now=NOW)
    count = next(line for line in lines if line.startswith("COUNT OF MODS AT ONCE:"))
    assert count.startswith("COUNT OF MODS AT ONCE: 0 (") and count.endswith("worked: none; waiting: First, Second"), count
    assert "PASSED (takes no count place)" in next(line for line in lines if line.startswith("Graffiti "))
    held = next(line for line in lines if line.startswith("Held "))
    assert "WAITING" not in held, held
    for m, place in (("First", 1), ("Second", 2)):
        line = next(line for line in lines if line.startswith(m + " "))
        assert "WAITING (place %d in line" % place in line and "OFF" not in line, line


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
             t_an_unclassed_switch_off_is_refused_at_publish, t_the_migration_changes_no_on_or_off_state,
             t_migration_preserves_live_holds_and_stop_deadlines,
             t_pipe_show_prints_two_lists, t_a_stop_whose_expected_end_has_passed_reads_due,
             t_a_waiting_mod_reads_waiting_never_off, t_the_count_admits_the_first_mods_in_order,
             t_a_passed_mod_takes_no_place, t_the_count_gate_skips_passed_mods,
             t_pipe_show_excludes_passed_mods_from_the_count, t_a_count_of_zero_works_no_mod,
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
