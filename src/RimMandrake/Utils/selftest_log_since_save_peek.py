#!/usr/bin/env python3
"""Selftest for log_since.py and save_peek.py (page: design/specs/2026-12-17-log-since-save-peek/boundary.md).
Plain script: each t_<promise> prints PASS/FAIL; exit 0 when all pass."""
import atexit
import contextlib
import gzip
import io
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import log_since
import save_peek

TMP = tempfile.mkdtemp(prefix="lsp_")
atexit.register(shutil.rmtree, TMP, True)
os.environ["RM_LOG_SINCE_DIR"] = os.path.join(TMP, "cur")

LOG = """Loading game
NullReferenceException: Object reference not set
  at Foo.Bar.Thing.Do () [0x00001] in <abc>:0
  at Verse.Thing.Tick () [0x00000] in <def>:0

fine line
[Baz Mod] Config error: bad value
Exception in Tick: x
  at System.Foo.Bar () [0x0]
  at DMD<RimWorld.Pawn::Tick>(Pawn this) [0x0]
Error: plain thing
"""


@contextlib.contextmanager
def fresh(name):
    old = os.environ.get("RM_LOG_SINCE_DIR")
    os.environ["RM_LOG_SINCE_DIR"] = os.path.join(TMP, "cur_" + name)
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("RM_LOG_SINCE_DIR", None)
        else:
            os.environ["RM_LOG_SINCE_DIR"] = old


def call(mod, argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = mod.main(argv)
    return rc, out.getvalue()


def wlog(name, text, mode="w"):
    p = os.path.join(TMP, name)
    with open(p, mode) as f:
        f.write(text)
    return p


def t_log_entries_group_with_stack():
    with fresh("a"):
        p = wlog("a.log", LOG)
        res = log_since.run(p, all_=True)
        e = res["entries"]
        assert len(e) == 4, len(e)
        assert len(e[0]["stack"]) == 2 and e[0]["first"].startswith("NullReference"), e[0]
        assert e[3]["stack"] == [], e[3]


def t_log_attributes_to_mod_namespace():
    with fresh("b"):
        e = log_since.run(wlog("b.log", LOG), all_=True)["entries"]
        assert e[0]["mod"] == "Foo", e[0]["mod"]
        assert e[1]["mod"] == "Baz Mod", e[1]["mod"]
        assert e[2]["mod"] == "harmony-patched RimWorld.Pawn::Tick", e[2]["mod"]
        assert e[3]["mod"] == "vanilla-or-unknown", e[3]["mod"]
        extra = (
            "NullReferenceException: after engine frame\n"
            "  at Verse.TickManager.DoSingleTick () [0x00001]\n"
            "  at Foo.Bar.Thing.Do () [0x00002]\n"
            "[Bar] Error with stack\n"
            "  at Foo.Bar.Thing.Do () [0x00003]\n"
        )
        e2 = log_since.run(wlog("b2.log", extra), all_=True)["entries"]
        assert len(e2) == 2, e2
        assert e2[0]["mod"] == "Foo", e2[0]
        assert e2[1]["mod"] == "Bar", e2[1]


def t_log_cursor_advances():
    with fresh("c"):
        p = wlog("c.log", LOG)
        rc, out = call(log_since, ["--log", p])
        assert "4 entries" in out, out
        rc, out = call(log_since, ["--log", p])
        assert rc == 0 and "0 entries" in out and "restarted" not in out, out
        wlog("c.log", "Error: later\n", "a")
        rc, out = call(log_since, ["--log", p])
        assert "1 entries" in out, out


def t_log_restarts_when_truncated():
    with fresh("d"):
        p = wlog("d.log", LOG)
        call(log_since, ["--log", p])
        wlog("d.log", "Error: new game\n")
        rc, out = call(log_since, ["--log", p])
        assert "log restarted" in out and "1 entries" in out, out
        # same size or larger but different head also restarts
        wlog("d.log", "X" * 300 + "\nError: again\n" * 3)
        call(log_since, ["--log", p])
        wlog("d.log", "Y" * 300 + "\nError: other\n" * 4)
        rc, out = call(log_since, ["--log", p])
        assert "log restarted" in out, out


def t_log_marks():
    with fresh("e"):
        p = wlog("e.log", LOG)
        rc, out = call(log_since, ["--log", p, "--set-mark", "m1"])
        assert rc == 0 and "m1" in out and str(len(LOG)) in out, out
        wlog("e.log", "Error: after mark\n", "a")
        for _ in range(2):  # the mark does not move
            rc, out = call(log_since, ["--log", p, "--mark", "m1"])
            assert "1 entries" in out and "after mark" in out, out


def t_log_unreadable_exits_2():
    with fresh("f"):
        rc, out = call(log_since, ["--log", os.path.join(TMP, "nope.log")])
        assert rc == 2, rc


SAVE = """<?xml version="1.0" encoding="utf-8"?>
<savegame>
<things>
<thing Class="Verse.Pawn">
<def>Human</def>
<id>Human1066</id>
<kindDef>Colonist</kindDef>
<health>3</health>
</thing>
<thing Class="Verse.Thing">
<def>Steel</def>
<id>Steel7</id>
<stackCount>10</stackCount>
</thing>
<li><owner>Human1066</owner></li>
<li><stackCount>10</stackCount></li>
<li><stackCount>25</stackCount></li>
<li><stackCount>10</stackCount></li>
</things>
</savegame>
"""


def peek(*argv):
    rc, out = call(save_peek, list(argv))
    return rc, out


def t_save_def_counts():
    p = wlog("s.rws", SAVE)
    rc, out = peek(p, "--def", "Human")
    assert rc == 0 and "lines_read=%d hits=1" % len(SAVE.splitlines()) in out, out
    assert "<def>" in out, out
    rc, out = peek(p, "--def", "Colonist", "--json")
    r = json.loads(out)
    assert r["hits"] == 1 and r["by_tag"] == {"kindDef": 1}, r


def t_save_thing_prints_element():
    p = wlog("t.rws", SAVE)
    rc, out = peek(p, "--thing", "Human1066", "--context", "1")
    assert "hits=1" in out and '4: <thing Class="Verse.Pawn">' in out and "6: <id>Human1066</id>" in out, out
    assert "other_refs=1" in out and "<health>" not in out, out


def t_save_field_histogram():
    p = wlog("f.rws", SAVE)
    rc, out = peek(p, "--field", "stackCount", "--json")
    r = json.loads(out)
    assert r["hits"] == 4 and r["single_line"] == 4 and r["distinct"] == 2 and r["top"][0] == ["10", 3], r
    p2 = wlog("f2.rws", SAVE.replace("</things>", "<stackCount>\n<li>99</li>\n</stackCount>\n</things>"))
    rc2, out2 = peek(p2, "--field", "stackCount", "--json")
    r2 = json.loads(out2)
    assert rc2 == 0 and r2["hits"] == 5 and r2["single_line"] == 4 and r2["distinct"] == 2, r2


def t_save_gzip_read():
    p = os.path.join(TMP, "g.rws")
    with gzip.open(p, "wt") as f:
        f.write(SAVE)
    rc, out = peek(p, "--def", "Steel", "--json")
    r = json.loads(out)
    assert r["hits"] == 1 and r["lines_read"] == len(SAVE.splitlines()), r


def t_save_bare_name_resolves():
    d = os.path.join(TMP, "saves")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "Colony1.rws"), "w") as f:
        f.write(SAVE)
    rc, out = peek("Colony1", "--saves-dir", d, "--grep", "Steel")
    assert rc == 0 and "hits=2" in out, out
    rc, out = peek("Nope", "--saves-dir", d, "--grep", "x")
    assert rc == 2, rc


def main():
    tests = [(fn.__name__, fn) for fn in (
        t_log_entries_group_with_stack,
        t_log_attributes_to_mod_namespace,
        t_log_cursor_advances,
        t_log_restarts_when_truncated,
        t_log_marks,
        t_log_unreadable_exits_2,
        t_save_def_counts,
        t_save_thing_prints_element,
        t_save_field_histogram,
        t_save_gzip_read,
        t_save_bare_name_resolves,
    )]
    bad = 0
    for k, fn in tests:
        try:
            fn()
            print("PASS", k)
        except Exception as ex:  # noqa: BLE001 - report every failure
            bad += 1
            print("FAIL", k, repr(ex))
    print("%d tests, %d failed" % (len(tests), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
