#!/usr/bin/env python3
"""Selftest for proof_restore_check.py: a live proof must undo every def / Mod Settings poke on EVERY exit path,
putting back the value it found (never a hard-coded default).

1. The two proofs fixed at 0a6567cce8 (RM_KineticArmsProof, RM_KnockbackProof) are flagged as they were before the
   fix and are clean as fixed (fixtures under selftest_fixtures/proof_restore/).
2. The Python detector on small synthetic drivers: unguarded write, try/finally restore of the captured prior,
   DEFAULTS restore, Settings("reset") with and without t.remember_settings, a static-call write the suite cannot
   see, a waiver, a captured prior that starts as None.
3. modcheck/suite.py itself, with a fake session: a chain that writes settings through set_setting AND through a
   script's own t.session.call, then fails a component and throws, leaves every field at the player's value.
4. The whole repo: no hit outside proof_restore_check.BASELINE (each baseline key names its filed item).
5. A waiver is a claim, and the scanner takes it on trust: `restore-check: ok` silences a hit whether or not the restore
   exists (blind check of NIGHTLY_COP_FIX_RED_CYJJIB_ARBP, a real leak with the comment left in stayed green). So the
   waivers that item wrote are proved here. The LeaningScrub repros run their real live() against a fake bridge; every
   touched setting must end at its prior, on a full run, a throw, a refused spawn and a write that did not take. Each C#
   waiver is read structurally: every caller of the waived write sits in a try whose finally writes the captured prior.
6. The mutants of that blind check, and their neighbours, applied to the real sources in memory: each must go red.
"""
import contextlib
import io
import os
import re
import sys
import textwrap
import types
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import proof_restore_check as prc  # noqa: E402

FIX = os.path.join(HERE, "selftest_fixtures", "proof_restore")
fails = []


def check(name, ok, detail=""):
    print("%s  %s%s" % ("ok  " if ok else "FAIL", name, ("  -- %s" % detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


def kinds(hits):
    return sorted({h["kind"] for h in hits})


# ---------------------------------------------------------------- 1. C# fixtures: old flagged, fixed clean
def cs(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return prc.check_cs(name, f.read())


ka_pre, ka_at = cs("RM_KineticArmsProof_pre0a6567cce8.cs.fixture"), cs("RM_KineticArmsProof_at0a6567cce8.cs.fixture")
kb_pre, kb_at = cs("RM_KnockbackProof_pre0a6567cce8.cs.fixture"), cs("RM_KnockbackProof_at0a6567cce8.cs.fixture")
check("KineticArms pre-fix: pokes flagged (>= 5)", len(ka_pre) >= 5, [h["line"] for h in ka_pre])
check("KineticArms pre-fix: strength 0 unrestored on throw",
      any(h["kind"] == "unrestored-on-throw" and "kineticStrength" in h["target"] for h in ka_pre), ka_pre)
check("KineticArms fixed: clean", not ka_at, ka_at)
check("Knockback pre-fix: flagged (>= 4)", len(kb_pre) >= 4, [h["line"] for h in kb_pre])
check("Knockback pre-fix: hard-coded restore (=60 / =true) flagged",
      sum(h["kind"] == "restores-fixed-value" for h in kb_pre) >= 2, kinds(kb_pre))
check("Knockback pre-fix: restore delegate never run on a throw",
      any(h["kind"] == "restore-delegate-not-run-on-throw" for h in kb_pre), kinds(kb_pre))
check("Knockback fixed: clean", not kb_at, kb_at)

# a minimal C# poke: before the try it leaks; inside a try whose finally writes it back it does not
LEAK_CS = textwrap.dedent("""
    public static class P {
        public static string Run() {
            bool was = FooSettings.enabled;
            FooSettings.enabled = false;
            Build();
            try { Check(); } finally { FooSettings.enabled = was; }
            return "";
        }
    }""")
OK_CS = LEAK_CS.replace("FooSettings.enabled = false;\n        Build();\n        try { Check(); }",
                        "try { FooSettings.enabled = false; Build(); Check(); }")
assert OK_CS != LEAK_CS
check("C#: poke followed by a call before the try is a leak", kinds(prc.check_cs("x.cs", LEAK_CS)) == ["unrestored-on-throw"],
      prc.check_cs("x.cs", LEAK_CS))
check("C#: poke inside the try is clean", prc.check_cs("x.cs", OK_CS) == [], prc.check_cs("x.cs", OK_CS))

# a private helper that pokes, whose every caller in the file holds the call in a try whose finally writes the target
# back (RM_GraffitiProof_Bundle.cs Pick, 2026-12-05: a false red on origin that refused every publish touching the
# check's inputs); a caller outside such a try, or a helper other files can call, still leaks
HELPER_CS = textwrap.dedent("""
    public static class P {
        public static string Run() {
            bool had = FooSettings.enabled;
            try { Pick(true); Pick(false); return ""; }
            finally { FooSettings.enabled = had; }
        }
        private static int Pick(bool bias) {
            FooSettings.enabled = bias;
            return 1;
        }
    }""")
HELPER_BARE_CS = HELPER_CS.replace("return \"\";\n            }\n", "return \"\";\n            }\n") \
    .replace("public static string Run() {", "public static string Run() {\n            Pick(true);")
HELPER_PUBLIC_CS = HELPER_CS.replace("private static int Pick", "public static int Pick")
assert HELPER_BARE_CS != HELPER_CS and HELPER_PUBLIC_CS != HELPER_CS
check("C#: a private helper whose every caller restores in a finally is clean",
      prc.check_cs("x.cs", HELPER_CS) == [], prc.check_cs("x.cs", HELPER_CS))
check("C#: a private helper with one caller outside the guarding try leaks",
      kinds(prc.check_cs("x.cs", HELPER_BARE_CS)) == ["unrestored-on-throw"], prc.check_cs("x.cs", HELPER_BARE_CS))
HELPER_QUALIFIED_CS = HELPER_CS.replace(
    "    private static int Pick", "    public static int Unguarded() { return P.Pick(true); }\n    private static int Pick")
qualified_hits = prc.check_cs("x.cs", HELPER_QUALIFIED_CS)
check("C#: an unguarded class-qualified call to a private helper leaks",
      kinds(qualified_hits) == ["unrestored-on-throw"], qualified_hits)
check("C#: a public helper leaks (callers in other files are not read)",
      kinds(prc.check_cs("x.cs", HELPER_PUBLIC_CS)) == ["unrestored-on-throw"], prc.check_cs("x.cs", HELPER_PUBLIC_CS))


# ---------------------------------------------------------------- 2. Python detector
def py(src, harness=True, tracks=True):
    src = textwrap.dedent(src)
    return [h for h in prc.check_py("x.py", src, harness, tracks) if not prc.waived(src, h["line"])]


RAW = 'b.call("jawa/mod_settings_field", typeName=T, action="set", field="on", value="false")'
check("py: raw write outside any try is unrestored",
      kinds(py("def run(b):\n    %s\n    scenes(b)\n" % RAW)) == ["unrestored-on-throw"])
check("py: write inside try whose finally restores the captured prior is clean",
      py('''
         def run(b):
             old = b.call("jawa/mod_settings_field", typeName=T, action="get", field="on")["value"]
             try:
                 %s
                 scenes(b)
             finally:
                 b.call("jawa/mod_settings_field", typeName=T, action="set", field="on", value=str(old))
         ''' % RAW) == [])
check("py: a finally that writes DEFAULTS[...] restores a fixed value",
      kinds(py('''
         def run(b):
             try:
                 %s
             finally:
                 b.call("jawa/mod_settings_field", typeName=T, action="set", field="on", value=str(DEFAULTS["on"]))
         ''' % RAW)) == ["restores-fixed-value"])
check("py: a local bound to DEFAULTS is still a fixed restore",
      kinds(py('''
         def restore(b, f):
             want = P.DEFAULTS[f]
             b.call("jawa/mod_settings_field", typeName=T, action="set", field=f, value=str(want))
         ''')) == ["restores-fixed-value"])
check("py: `prior if prior is not None else DEFAULT` restores the prior",
      py('''
         def restore(b, changed):
             for f, before in changed.items():
                 want = before if before is not None else P.DEFAULTS[f]
                 b.call("jawa/mod_settings_field", typeName=T, action="set", field=f, value=str(want))
         ''') == [])
check("py: a prior that starts as None and is then read is not fixed",
      py('''
         def run(b):
             old = None
             try:
                 old = b.call("jawa/mod_settings_field", typeName=T, action="get", field="on").get("value")
                 %s
             finally:
                 if old is not None:
                     b.call("jawa/mod_settings_field", typeName=T, action="set", field="on", value=str(old))
         ''' % RAW) == [])
check("py: setter wrapper call sites are the pokes",
      [h["line"] for h in py('''
         def _sset(b, field, value):
             b.call("jawa/mod_settings_field", typeName=T, action="set", field=field, value=str(value))
         def run(b):
             _sset(b, "on", False)
             scenes(b)
         ''')] == [5])
check("py: a setter-wrapper poke restored by a setter-wrapper call in the finally is clean; without the finally it is a hit",
      [py('''
         def _sset(b, field, value):
             b.call("jawa/mod_settings_field", typeName=T, action="set", field=field, value=str(value))
         def run(b, prior):
             try:
                 _sset(b, "on", False)
                 scenes(b)
             finally:
                 _sset(b, "on", prior)
         '''), [h["line"] for h in py('''
         def _sset(b, field, value):
             b.call("jawa/mod_settings_field", typeName=T, action="set", field=field, value=str(value))
         def run(b, prior):
             _sset(b, "on", False)
             scenes(b)
             _sset(b, "on", prior)
         ''')]] == [[], [5, 7]])
POSITIONAL = '''
         def setting(field, value):
             b.call("jawa/mod_settings_field", typeName=T, action="set", field=field, value=str(value))
         def run(b, f, was):
             try:
                 setting(f, False)
                 scenes(b)
             finally:
                 setting(f, %s)
         '''
check("py: a setter wrapper called in a finally with a POSITIONAL literal restores a fixed value (repro_crown_mob shape)",
      [(h["line"], h["kind"]) for h in py(POSITIONAL % "True")] == [(9, "restores-fixed-value")])
check("py: the same finally with a positional captured prior is clean; a keyword literal is still a hit",
      [py(POSITIONAL % "was"), kinds(py(POSITIONAL.replace("setting(f, %s)", "setting(f, value=True)")))]
      == [[], ["restores-fixed-value"]])
# A wrapper is a setter by its shape, not its name: the nine ExplosiveKnockback scenes of 2026-11-25 write through
# `def put(s, field, value, strict=True)` (the session's driver, read back) and every call sits in a guarded try; the name
# rule (set|poke|flip|toggle) missed `put` and judged the write inside it (RIMMANDRAKE_GREEN_EXPLOSIVEKNOCKBACK_T_RESTORE_RED_DECIDER).
PUT = '''
         def put(s, field, value, strict=True):
             r = s.raw("jawa/mod_settings_field", typeName=T, action="set", field=field, value=value, driver=s.id) or {}
             if strict and r.get("success") is not True:
                 raise RuntimeError("SETTING_REFUSED")
             return r
         def run(s):
             prior = s.raw("jawa/mod_settings_field", typeName=T, action="get", field="on").get("value")
             %s
         '''
check("py: a setter wrapper of any name (put) is judged at its call sites: guarded calls restoring the prior are clean",
      py(PUT % 'try:\n                 put(s, "on", "False")\n                 scenes(s)\n             finally:\n'
                '                 put(s, "on", str(prior), strict=False)') == [])
check("py: the same put with no finally is a hit at each call site, not inside put",
      [(h["line"], h["kind"]) for h in py(PUT % 'put(s, "on", "False")\n             scenes(s)\n'
                                                '             put(s, "on", str(prior), strict=False)')]
      == [(9, "unrestored-on-throw"), (11, "unrestored-on-throw")])
check("py: put called in the finally with a literal restores a fixed value",
      [(h["line"], h["kind"]) for h in py(PUT % 'try:\n                 put(s, "on", "False")\n             finally:\n'
                                                '                 put(s, "on", "True", strict=False)')]
      == [(12, "restores-fixed-value")])
check("py: a function of any name that guards its own write in its own try is not a wrapper: its calls are clean",
      py('''
         def lane(s, value, prior):
             try:
                 s.raw("jawa/mod_settings_field", typeName=T, action="set", field="on", value=value)
                 scenes(s)
             finally:
                 s.raw("jawa/mod_settings_field", typeName=T, action="set", field="on", value=prior)
         def run(s, prior):
             lane(s, "False", prior)
         ''') == [])
check("py: a wrapper of any name never called by name is judged where it writes",
      [(h["line"], h["kind"]) for h in py('''
         def put(s, field, value):
             s.raw("jawa/mod_settings_field", typeName=T, action="set", field=field, value=value)
         HOOKS = {"put": put}
         ''')] == [(3, "unrestored-on-throw")])
OVER = PUT.replace("         def run(s):", "         def setting(s, field, value):\n             put(s, field, value)\n"
                                         "             return value\n         def run(s):")
check("py: a wrapper over a wrapper (setting -> put, the settings sweep scene) is judged at its own call sites",
      [py(OVER % 'try:\n                 setting(s, "on", "False")\n             finally:\n'
                 '                 setting(s, "on", prior)'),
       [(h["line"], h["kind"]) for h in py(OVER % 'setting(s, "on", "False")')],
       [(h["line"], h["kind"]) for h in py(OVER % 'try:\n                 setting(s, "on", "False")\n             finally:\n'
                                                  '                 setting(s, "on", "True")')]]
      == [[], [(12, "unrestored-on-throw")], [(15, "restores-fixed-value")]])
check("py: a wrapper of any name whose write carries a reviewed waiver keeps it: its callers are not judged",
      py('''
         def sfield(b, field, value):
             # restore-check: ok every call site sits in main's try
             b.call("jawa/mod_settings_field", typeName=T, action="set", field=field, value=value)
         def main(b):
             sfield(b, "on", "False")
         ''') == [])
check("py: a method that shares a setter's name is judged on its own (concept_scenes.py shape)",
      py('''
         def setting(s, field, value):
             s.raw("jawa/mod_settings_field", typeName=T, action="set", field=field, value=value)
         class R:
             def setting(self, name, value):
                 self.B.call("jawa/mod_settings_field", typeName=T, field=name, action="set", value=str(value))
         ''') == [])
CLOSURE = '''
         def main(b):
             def setf(f, v):
                 b.call("jawa/mod_settings_field", {"typeName": T, "action": "set", "field": f, "value": str(v)})
             def lane(on):
                 setf("wind", on)
                 scenes(b)
             prior = {"wind": b.call("jawa/mod_settings_field", {"typeName": T, "action": "get", "field": "wind"})}
             try:
                 lane(True)
                 lane(False)
             finally:
                 for f, v in prior.items():
                     setf(f, v)
             %s
         '''
check("py: a closure's poke is judged at its call sites: every call inside the guarded try is clean "
      "(Pyrelands wind_burn_live.py shape, RIMMANDRAKE_TEACH_RESTORE_CHECK_CLOSURES_PYRELANDS_TRIPPED_EK)",
      py(CLOSURE % "pass") == [])
check("py: the same closure called once after the try is still a hit, at the poke inside it",
      [(h["line"], h["kind"]) for h in py(CLOSURE % "lane(True)")] == [(6, "unrestored-on-throw")])
check("py: a closure never called is still judged where it pokes",
      [(h["line"], h["kind"]) for h in py(CLOSURE.replace("lane(True)\n", "scenes(b)\n")
                                           .replace("lane(False)", "scenes(b)") % "pass")] == [(6, "unrestored-on-throw")])
check("py: the mailbox field `request` is not a setting",
      py('def run(b):\n    b.call("jawa/mod_settings_field", typeName=T, action="set", field="request", value="x")\n') == [])
check("py: Settings(\"reset\") outside any guard loses the player's values",
      kinds(py('def run(b):\n    call(b, "Settings", "reset")\n')) == ["reset-loses-player-values"])
check("py: static_call Settings with variable args outside any try is unrestored",
      kinds(py('def arm(kv):\n    c("jawa/static_call", type=KP, method="Settings", args=kv)\n')) == ["unrestored-on-throw"])
SUITE_SRC = '''
    from modcheck import Suite
    suite = Suite("x")
    @suite.chain("c")
    def c(t):
        %s
        _call(t, "Settings", "reset")
    '''
check("py: reset in a suite chain without remember_settings is flagged",
      kinds(py(SUITE_SRC % "pass")) == ["reset-loses-player-values"])
check("py: reset after t.remember_settings in a suite chain is clean",
      py(SUITE_SRC % 't.remember_settings("T", ["on"])') == [])
T_RAW = '''
    from modcheck import Suite
    suite = Suite("x")
    def _put(t, f, v):
        t.session.call("jawa/mod_settings_field", typeName=T, action="set", field=f, value=v)
    @suite.chain("c")
    def c(t):
        t.session.call("jawa/mod_settings_field", typeName=T, action="set", field="on", value="false")
        _put(t, "on", "true")
    '''
check("py: a settings write through t in a suite chain is restored by the harness", py(T_RAW) == [], py(T_RAW))
check("py: ... and is a leak when the harness does not track it", len(py(T_RAW, tracks=False)) == 2,
      py(T_RAW, tracks=False))
check("py: a static-call Settings(\"f=v\") through t is invisible to the harness: still flagged",
      kinds(py(SUITE_SRC.replace('_call(t, "Settings", "reset")', '_call(t, "Settings", "enabled=false")') % "pass"))
      == ["unrestored-on-throw"])
check("py: harness set_setting is guarded only when suite.py restores",
      py("def c(t):\n    t.set_setting(T, {'on': False})\n") == [] and
      kinds(py("def c(t):\n    t.set_setting(T, {'on': False})\n", harness=False)) == ["unrestored-on-throw"])
check("py: a `restore-check: ok` waiver on the line above silences one hit",
      py("def run(b):\n    # restore-check: ok -- caller restores\n    %s\n" % RAW) == [])
# A throw's restore can live in a catch-all handler, and a revert of the session's deviations is a restore: range_live's
# load-tick hold writes inside `try: ... except BaseException: end_hold(); raise`, and end_hold() sends
# `jawa/mod_settings_field` action=revert. The check read neither and rang the tip check red five times on 2026-12-14
# (RIMMANDRAKE_FIX_TIP_CHECK_RED_DAF43402).
HELD = '''
         def guard(session, rows):
             def end_hold():
                 session._call("jawa/mod_settings_field", action="revert")
             def held_load(p):
                 try:
                     for row in rows:
                         session._call("jawa/mod_settings_field", typeName=row["type"], action="set", field=row["field"],
                                       value=str(row["value"]))
                 %s
                 return load(p)
         '''
check("py: a write whose catch-all handler runs a helper that reverts is restored on a throw (range_live load-tick hold)",
      py(HELD % "except BaseException:\n                     end_hold()\n                     raise") == [])
check("py: a bare `except:` that reverts restores a throw too",
      py(HELD % "except:\n                     end_hold()\n                     raise") == [])
check("py: a handler that does not catch every throw (`except Exception`) is still a hit",
      kinds(py(HELD % "except Exception:\n                     end_hold()\n                     raise")) == ["unrestored-on-throw"])
check("py: a catch-all handler that writes nothing back is still a hit",
      kinds(py(HELD % "except BaseException:\n                     log(p)\n                     raise")) == ["unrestored-on-throw"])
check("py: a finally that sends the revert itself restores the write",
      py('def run(b):\n    try:\n        %s\n        scenes(b)\n    finally:\n'
         '        b.call("jawa/mod_settings_field", action="revert")\n' % RAW) == [])
check("py: a finally that calls a helper which only READS a setting is still a hit",
      kinds(py('def peek(b):\n    return b.call("jawa/mod_settings_field", typeName=T, action="get", field="on")\n'
               'def run(b):\n    try:\n        %s\n        scenes(b)\n    finally:\n        peek(b)\n' % RAW))
      == ["unrestored-on-throw"])

# ---------------------------------------------------------------- 3. suite.py restores the PRIOR value
from modcheck import suite as S  # noqa: E402


class FakeSession(object):
    def __init__(self, values):
        self.values = dict(values)
        self.calls = []

    def call(self, tool, **kw):
        self.calls.append((tool, kw))
        if tool == "jawa/mod_settings_field":
            key = (kw["typeName"], kw["field"])
            if kw.get("action") == "set":
                self.values[key] = str(kw["value"])
                return {"success": True}
            return {"success": True, "value": self.values.get(key)}
        return {"success": True}


check("suite.py source: restore in chain's finally + tracking session",
      prc.suite_restores(open(S.__file__, encoding="utf-8").read()) and
      prc.suite_tracks(open(S.__file__, encoding="utf-8").read()))
sess = FakeSession({("T", "a"): "7", ("T", "b"): "True", ("T", "c"): "0.5", ("U", "r"): "3"})
st = S.Suite("restore_selftest")


@st.chain("pokes_then_throws")
def _chain(t):
    t.set_setting("T", {"a": 1})
    t.session.call("jawa/mod_settings_field", typeName="T", action="set", field="b", value="False")
    t.bridge_call("jawa/mod_settings_field", typeName="T", action="set", field="c", value="9")
    t.remember_settings("U", ["r"])
    sess.values[("U", "r")] = "0"                     # a proof's Settings("reset") rewriting it behind the bridge
    t.upstream_failed = True                          # a failed component: every later verb is a no-op ...
    raise RuntimeError("scene threw")                 # ... and then the script throws


ctx = S.TestContext(sess)
try:
    st.chains[0][1](ctx)
    check("suite: chain threw", False)
except RuntimeError:
    pass
want = {("T", "a"): "7", ("T", "b"): "True", ("T", "c"): "0.5", ("U", "r"): "3"}
check("suite: every field the chain touched is back at the player's value", sess.values == want, sess.values)
check("suite: the context's session is the caller's again", ctx.session is sess)
sess2 = FakeSession({("T", "a"): "7"})
ctx2 = S.TestContext(sess2)
ctx2._restore_touched_settings()
check("suite: nothing touched, nothing written", not any(k.get("action") == "set" for _, k in sess2.calls))

# ---------------------------------------------------------------- 4. the repo
hits, seen, harness = prc.scan()
new = prc.new_hits(hits)
check("repo: the scanner sees proofs (sanity: >= 40 C#, >= 100 py)", seen["cs"] >= 40 and seen["py"] >= 100, seen)
check("repo: no restore-leak outside the filed baseline", not new,
      "; ".join("%s:%d %s" % (h["path"], h["line"], h["kind"]) for h in new[:10]))
have = {}
for h in hits:
    have[prc.key(h)] = have.get(prc.key(h), 0) + 1
stale = sorted(k for k, (_, n) in prc.BASELINE.items() if have.get(k, 0) < n)
check("repo: no stale baseline entry (a fixed hit lowers or removes its count)", not stale, stale)
fake = [{"path": "a.py", "kind": "unrestored-on-throw", "target": "raw", "line": i} for i in (3, 9, 12)]
check("baseline: a filed key hides only as many hits as it had when filed",
      [h["line"] for h in prc.new_hits(fake, {"a.py::unrestored-on-throw::raw": ("X", 2)})] == [12])

# ---------------------------------------------------------------- 5. the waived restores exist and put back the prior
SRC = os.path.normpath(os.path.join(HERE, ".."))
CROWN = os.path.join(SRC, "LeaningScrub", "repro_crown_mob.py")
LEAN = os.path.join(SRC, "LeaningScrub", "Source", "RM_TheLeanProof.cs")
LUMINOUS = os.path.join(SRC, "LuminousPigment", "Source", "RM_LuminousFamilySettingsProbe.cs")
VERBS = os.path.join(SRC, "RimProperty", "Source", "RM_SettlementVerbsProof.cs")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class BridgeError(Exception):
    pass


class FakeGame(object):
    """The bridge as far as the repros use it. `fail` = (tool, nth, mode), one shot: 'raise' throws after the call took
    effect (a settings write has landed), 'refuse' answers {} and 'drop' ignores a settings write. A settings tool is
    named 'set' for this count, so a get never spends the shot."""

    def __init__(self, priors, fail=None):
        self.values = dict(priors)
        self.fail, self.seen, self.fired = fail, {}, False
        self.tick, self.next_id, self.pawns = 1000, 1, {}
        self.weather, self.locked = "Clear", False
        self.spawned, self.diverged = 0, set()
        self.priors = dict(priors)

    def call(self, tool, kw):
        name = "set" if tool == "jawa/mod_settings_field" and kw.get("action") == "set" else tool
        self.seen[name] = self.seen.get(name, 0) + 1
        mode = None
        if self.fail and not self.fired and self.fail[0] == name and self.fail[1] == self.seen[name]:
            self.fired, mode = True, self.fail[2]
        if mode == "refuse":
            return {}
        out = self.answer(tool, kw, drop=mode == "drop")
        if mode == "raise":
            raise RuntimeError("fake throw at %s #%d" % (name, self.seen[name]))
        return out

    def answer(self, tool, kw, drop=False):
        if tool == "jawa/mod_settings_field":
            if kw.get("action") == "get":
                return {"success": True, "value": self.values.get(kw["field"])}
            if not drop:
                self.values[kw["field"]] = str(kw["value"])
                if str(kw["value"]) != self.priors.get(kw["field"]):
                    self.diverged.add(kw["field"])
            return {"success": True}
        if tool == "rimworld/get_game_info":
            return {"ticksGame": self.tick}
        if tool == "rimworld/step_game_ticks":
            self.tick += kw["ticks"]
        elif tool == "jawa/map_info":
            return {"sizeX": 250, "sizeZ": 250, "mapBiome": "AridShrubland", "tile": 1}
        elif tool == "jawa/weather_set":
            if kw.get("weather"):
                self.weather = kw["weather"]
            if kw.get("lockWeather"):
                self.locked = True
            if kw.get("unlock"):
                self.locked = False
        elif tool == "jawa/weather_get":
            return {"weather": self.weather}
        elif tool == "jawa/list_things":
            return {"things": [{"def": kw["defName"]}] if kw.get("defName") == "RM_CrownVenomvine" else []}
        elif tool == "jawa/spawn_pawn":
            pid = "p%d" % self.next_id
            self.next_id += 1
            self.spawned += 1
            self.pawns[pid] = {"id": pid, "x": kw["x"], "z": kw["z"], "kindDef": kw["kindDef"], "intelligence": "Animal"}
            return {"pawns": [{"id": pid}]}
        elif tool == "jawa/list_pawns":
            return {"pawns": list(self.pawns.values())}
        elif tool == "jawa/site_state":
            return {"pawns": [{"id": k, "job": "Wait_Wander"} for k in self.pawns]}
        elif tool == "jawa/pawn_force_incapacitate":
            self.pawns.pop(kw["pawn"], None)
        return {"success": True}


def run_live(source, path, game):
    """The file's real live(), from `source` (the file or a mutant of it), on the fake bridge. -> exit code or the throw."""
    fake = types.ModuleType("rimbridge_client")
    fake.RimBridgeError = BridgeError
    fake.resolve_endpoint = lambda: ("fake", 0, "fake")

    class Client(object):
        def __init__(self, **_):
            pass

        def connect(self):
            pass

        def call(self, tool, kw):
            return game.call(tool, kw)

    fake.RimBridge = Client
    mod = types.ModuleType("repro_under_test")
    mod.__file__ = path
    was, path_was = sys.modules.get("rimbridge_client"), list(sys.path)
    sys.modules["rimbridge_client"] = fake
    try:
        exec(compile(source, path, "exec"), mod.__dict__)
        with contextlib.redirect_stdout(io.StringIO()):
            return mod.live(None)
    except RuntimeError as e:
        return e
    finally:
        sys.path[:] = path_was
        if was is None:
            del sys.modules["rimbridge_client"]
        else:
            sys.modules["rimbridge_client"] = was


CROWN_FIELDS = ("crownMobEnabled", "runwayBloomEnabled", "stallFreezeEnabled")
# where a run can go wrong after the first poke: (tool, nth, mode, expected end). 'throws' must propagate as the throw.
CROWN_ENDS = [("set", 1, "raise", "throws"), ("set", 3, "raise", "throws"), ("set", 6, "raise", "throws"),
              ("rimworld/step_game_ticks", 1, "raise", "throws"), ("rimworld/step_game_ticks", 90, "raise", "throws"),
              ("jawa/spawn_pawn", 1, "raise", "throws"), ("jawa/spawn_pawn", 8, "raise", "throws"),
              ("jawa/pawn_force_incapacitate", 1, "raise", "throws"),
              ("jawa/spawn_pawn", 2, "refuse", "code2"), ("set", 4, "drop", "code2")]     # #4 is mob_off's crownMob=False


def live_problems(source, path, fields, ends, full_spawns):
    """Every way the repro left the game not as it found it, on every prior and exit path. [] = it held."""
    out = []
    for prior in ("False", "True"):
        priors = dict((f, prior) for f in fields)
        for end in [None] + ends:
            game = FakeGame(priors, end[:3] if end else None)
            got = run_live(source, path, game)
            tag = "prior=%s %s" % (prior, "full run" if end is None else "%s #%d %s" % end[:3])
            if end is None:
                if isinstance(got, Exception):
                    out.append("%s: threw %s" % (tag, got))
                if game.spawned != full_spawns:          # the fake must have driven every arm, or this row is blind
                    out.append("%s: %d spawns, want %d" % (tag, game.spawned, full_spawns))
            elif not game.fired:
                out.append("%s: the failure never fired, so this row proved nothing" % tag)
            elif end[3] == "throws" and not isinstance(got, Exception):
                out.append("%s: the throw did not propagate (%r)" % (tag, got))
            elif end[3] == "code2" and got != 2:
                out.append("%s: exit %r, want 2 (UNMEASURED)" % (tag, got))
            elif end[3] == "returns" and isinstance(got, Exception):
                out.append("%s: threw %s" % (tag, got))
            if game.values != priors:
                out.append("%s: settings left at %s" % (tag, game.values))
            if game.locked:
                out.append("%s: weather left locked" % tag)
            if prior == "False" and not game.diverged:
                out.append("%s: no setting ever left its prior, so this row proved nothing" % tag)
    return out


def crown_problems(source):
    return live_problems(source, CROWN, CROWN_FIELDS, CROWN_ENDS, 12)


def method_of(f, p):
    """The method body around position p: the outermost enclosing block with a parameter list."""
    return next((b for b in f.enclosing(p) if re.search(r"\b(static|private|public|internal)\b.*\(", b[2])), None)


def caller_restore_problems(text, callee, field, prior, also=()):
    """Every call of `callee` sits in a try whose finally writes `field = prior`; `prior` is captured once from `field`
    before that try and never reassigned. `also`: regexes that finally must match too. Comments and strings are blanked
    first, so a commented-out restore is no restore."""
    f = prc.CsFile(text)
    sites = [m for m in re.finditer(r"(?<![\w.])%s\s*\(" % re.escape(callee), f.s)
             if not re.search(r"\b(void|string|bool|int)\s+$", f.s[max(0, m.start() - 12):m.start()])]
    out = [] if sites else ["%s: no call site" % callee]
    write = r"(?<![\w.])%s\s*=(?!=)\s*%s\s*;" % (re.escape(field), re.escape(prior))
    for m in sites:
        at = f.line(m.start())
        guard = None
        for b in reversed(f.enclosing(m.start())):
            if b[2] == "try":
                fin = f.after_try(b[1])[1]
                if fin and re.search(write, f.s[fin[0]:fin[1]]):
                    guard = (b, fin)
                    break
        if guard is None:
            out.append("%s at line %d: no enclosing try whose finally writes %s = %s" % (callee, at, field, prior))
            continue
        tail = f.s[guard[1][0]:guard[1][1]]
        out += ["%s at line %d: the finally lacks %s" % (callee, at, rx) for rx in also if not re.search(rx, tail)]
        meth = method_of(f, m.start())
        body = f.s[meth[0]:meth[1]]
        capture = r"(?<![\w.])%s\s*=\s*(?:\([^)]*\)\s*)?%s\b" % (re.escape(prior), re.escape(field))
        if not re.search(capture, f.s[meth[0]:guard[0][0]]):
            out.append("%s at line %d: %s is not captured from %s before the try" % (callee, at, prior, field))
        if len(re.findall(r"(?<![\w.])%s\s*(?:=(?!=)|\+=|-=)" % re.escape(prior), body)) != 1:
            out.append("%s at line %d: %s is written more than once" % (callee, at, prior))
    return out


def lean_problems(text):
    return caller_restore_problems(text, "Arm", "RM_LeaningScrubSettings.leanFireEnabled", "savedFire")


def luminous_problems(text):
    return caller_restore_problems(text, "SetAllOnExcept", "LuminousPigmentSettings.familyEnabled", "snapshot",
                                   also=[r"File\.WriteAllText\(\s*file\s*,\s*pre\s*\)",
                                         r"LoadedModManager\.ReadModSettings<LuminousPigmentSettings>\(",
                                         r"LuminousPigmentMod\.settings\.Write\(\s*\)"])


VERB_FIELDS = {"salvageClaimFeeEnabled", "walkableCommerceEnabled", "pickpocketEnabled", "bribeEnabled"}


def verbs_problems(text):
    """The setter lambdas only reach ToggleOff, paired with a getter of the SAME field; ToggleOff captures on entry,
    writes false, and its finally puts back what it captured."""
    f = prc.CsFile(text)
    calls = re.findall(r"(?<![\w.])ToggleOff\(\s*\(\)\s*=>\s*PropertySettings\.(\w+)\s*,\s*v\s*=>\s*PropertySettings\.(\w+)"
                       r"\s*=\s*v\s*,", f.s)
    out = ["ToggleOff getter %s paired with setter %s" % c for c in calls if c[0] != c[1]]
    if {c[1] for c in calls} != VERB_FIELDS or len(calls) != len(VERB_FIELDS):
        out.append("ToggleOff callers are %s, want one each of %s" % (calls, sorted(VERB_FIELDS)))
    if len(re.findall(r"=>\s*PropertySettings\.\w+\s*=", f.s)) != len(calls):
        out.append("a setter lambda exists outside a ToggleOff call")
    d = re.search(r"\bstring\s+ToggleOff\s*\(\s*Func<bool>\s+get\s*,\s*Action<bool>\s+set\b[^{]*\{", f.s)
    meth = f.block_at(d.end() - 1) if d else None
    if meth is None:
        return out + ["ToggleOff's definition is gone"]
    body = f.s[meth[0]:meth[1]]
    t = re.search(r"\btry\s*\{", body)
    fin = f.after_try(f.block_at(meth[0] + t.end() - 1)[1])[1] if t else None
    if fin is None:
        return out + ["ToggleOff has no try/finally"]
    before = body[:t.start()]
    if not re.search(r"\bbool\s+was\s*=\s*get\(\s*\)\s*;", before):
        out.append("ToggleOff does not capture get() before the try")
    if not re.search(r"(?<![\w.])set\(\s*was\s*\)\s*;", f.s[fin[0]:fin[1]]):
        out.append("ToggleOff's finally does not set(was)")
    sets = re.findall(r"(?<![\w.])set\(\s*(\w+)\s*\)", body)
    if sorted(sets) != ["false", "was"]:
        out.append("ToggleOff's writes are %s, want false then was" % sets)
    if re.search(r"(?<![\w.])was\s*=(?!=)", body.replace("bool was =", "")):
        out.append("ToggleOff reassigns was")
    return out


# A waiver is only audited where the row above reads its restore: a new one in these files must be audited too, not
# copied. path -> the WHOLE line (stripped) each waiver must sit directly above, in order. Whole-line equality, not a
# search: a second write tacked onto the audited line (blind check 3a033c99: `leanFireEnabled = leanOn;
# leanPlantsEnabled = leanOn;` stayed green) is code the waiver never audited. The waiver itself must be a comment-only
# line, so it cannot ride on the end of another write either.
_VERB = ('string off = ToggleOff(() => PropertySettings.{0}, v => PropertySettings.{0} = v, map, actor, {1});')
WAIVERS = {CROWN: ["if not setting(f, v):"],
           LEAN: ["RM_LeaningScrubSettings.leanFireEnabled = leanOn;"],
           LUMINOUS: ["LuminousPigmentSettings.familyEnabled = arr;"],
           VERBS: [_VERB.format(*a) for a in
                   (("salvageClaimFeeEnabled", 'gun, "Pay salvage claim fee"'),
                    ("walkableCommerceEnabled", 'ware, "Buy " + ware.LabelShort + " ("'),
                    ("pickpocketEnabled", 'mark, "Pickpocket "'),
                    ("bribeEnabled", 'drinker, "Buy " + drinker.LabelShort + " a round"'))]}


def waiver_problems(path, text):
    lines = text.split("\n")
    at = [i for i, ln in enumerate(lines) if prc.WAIVER in ln]
    want = WAIVERS[path]
    name = os.path.basename(path)
    if len(at) != len(want):
        return ["%s: %d waivers, %d audited" % (name, len(at), len(want))]
    out = ["%s line %d: the waiver shares its line with code" % (name, i + 1)
           for i in at if not re.match(r"\s*(#|//)", lines[i])]
    out += ["%s line %d: the line under the waiver is not exactly %r" % (name, i + 2, w)
            for i, w in zip(at, want) if not (i + 1 < len(lines) and lines[i + 1].strip() == w)]
    return out


TEXT = dict((p, read(p)) for p in (CROWN, LEAN, LUMINOUS, VERBS))
for label, got in (("crown repro: every touched field back at its prior, on every prior and exit path",
                    crown_problems(TEXT[CROWN])),
                   ("RM_TheLeanProof: every Arm call inside a try whose finally writes the captured savedFire",
                    lean_problems(TEXT[LEAN])),
                   ("RM_LuminousFamilySettingsProbe: every SetAllOnExcept inside the try that reloads the file and "
                    "writes snapshot", luminous_problems(TEXT[LUMINOUS])),
                   ("RM_SettlementVerbsProof: 4 same-field lambdas reach only ToggleOff, whose finally does set(was)",
                    verbs_problems(TEXT[VERBS]))):
    check(label, not got, "; ".join(got[:6]))
for path in TEXT:
    got = waiver_problems(path, TEXT[path])
    check("waivers in %s are the audited ones" % os.path.basename(path), not got, "; ".join(got))


# ---------------------------------------------------------------- 6. each row above goes red when its clause is broken
def red(name, audit, path, old, new):
    """Apply one mutant to the real source; a mutant that no longer applies fails too, so it can never rot into a pass."""
    text = TEXT[path]
    if text.count(old) != 1:
        check("mutant %s applies" % name, False, "%d matches of %r in %s" % (text.count(old), old, path))
        return
    got = audit(text.replace(old, new))
    check("mutant %s goes red" % name, bool(got), "the audit stayed green")


CROWN_RESTORE = "            setting(f, was)\n"
red("crown: finally restore -> pass", crown_problems, CROWN, CROWN_RESTORE, "            pass\n")
red("crown: finally restore -> setting(f, True)", crown_problems, CROWN, CROWN_RESTORE, "            setting(f, True)\n")
red("crown: finally restore -> setting(f, False)", crown_problems, CROWN, CROWN_RESTORE, "            setting(f, False)\n")
red("crown: restore runs only when no arm threw", crown_problems, CROWN,
    "    finally:\n        for f, was in priors.items():",
    "    except ZeroDivisionError:\n        pass\n    if True:\n        for f, was in priors.items():")
red("crown: stallFreezeEnabled dropped from TOUCHED", crown_problems, CROWN,
    '"runwayBloomEnabled", "stallFreezeEnabled")\n\n', '"runwayBloomEnabled")\n\n')
red("crown: weather left locked", crown_problems, CROWN,
    '        setting(f, was)\n        call("jawa/weather_set", weather="Clear", lockWeather=True)\n'
    '        call("jawa/weather_set", unlock=True)\n',
    '        setting(f, was)\n        call("jawa/weather_set", weather="Clear", lockWeather=True)\n')
LEAN_RESTORE = "                RM_LeaningScrubSettings.leanFireEnabled = savedFire;\n"
red("Lean: the finally's savedFire write deleted", lean_problems, LEAN, LEAN_RESTORE, "")
red("Lean: the finally's write commented out", lean_problems, LEAN, LEAN_RESTORE, "                //" + LEAN_RESTORE.lstrip())
red("Lean: the finally writes true", lean_problems, LEAN, LEAN_RESTORE, LEAN_RESTORE.replace("savedFire", "true"))
red("Lean: savedFire captured from the wrong field", lean_problems, LEAN,
    "savedFire = RM_LeaningScrubSettings.leanFireEnabled;", "savedFire = RM_LeaningScrubSettings.leanEnabled;")
red("Lean: an Arm call before the try", lean_problems, LEAN, "            List<Thing> bed = new List<Thing>();\n",
    "            List<Thing> bed = new List<Thing>();\n            Arm(map, at, dir, true, out int a1, out int a2, out int a3);\n")
LUM_RESTORE = "                LuminousPigmentSettings.familyEnabled = snapshot;\n"
red("Luminous: the finally's snapshot write deleted", luminous_problems, LUMINOUS, LUM_RESTORE, "")
red("Luminous: the file is not put back", luminous_problems, LUMINOUS, "                    File.WriteAllText(file, pre);\n", "")
red("Luminous: the settings are not re-read", luminous_problems, LUMINOUS,
    "File.WriteAllText(file, pre);\n                    LoadedModManager.ReadModSettings<LuminousPigmentSettings>(folder, handle);",
    "File.WriteAllText(file, pre);")
red("Luminous: a SetAllOnExcept after the finally", luminous_problems, LUMINOUS,
    "            // the file as left must carry exactly the pre-test toggles, by key\n", "            SetAllOnExcept(-1);\n")
red("Verbs: ToggleOff's finally does nothing", verbs_problems, VERBS, "                set(was);\n", "")
red("Verbs: ToggleOff's finally writes true", verbs_problems, VERBS, "                set(was);\n", "                set(true);\n")
red("Verbs: a getter reads another field", verbs_problems, VERBS,
    "ToggleOff(() => PropertySettings.bribeEnabled,", "ToggleOff(() => PropertySettings.pickpocketEnabled,")
red("Verbs: a setter lambda outside ToggleOff", verbs_problems, VERBS,
    "        private static string ToggleOff(",
    "        private static Action<bool> Leak = v => PropertySettings.bribeEnabled = v;\n        private static string ToggleOff(")
for path, anchor in ((LEAN, "            List<Thing> bed = new List<Thing>();\n"),):
    red("a copied waiver in %s" % os.path.basename(path), lambda t: waiver_problems(path, t), path, anchor,
        anchor + "            // restore-check: ok copied\n")
check("a waiver moved off its write is caught",
      bool(waiver_problems(LEAN, TEXT[LEAN].replace("RM_LeaningScrubSettings.leanFireEnabled = leanOn;", "Other();"))))

LEAN_WAIVED = "            RM_LeaningScrubSettings.leanFireEnabled = leanOn;\n"
red("the blind check's same-line second write under the Lean waiver", lambda t: waiver_problems(LEAN, t), LEAN,
    LEAN_WAIVED, LEAN_WAIVED.rstrip("\n") + " RM_LeaningScrubSettings.leanPlantsEnabled = leanOn;\n")
red("a call tacked onto the Luminous waived write", lambda t: waiver_problems(LUMINOUS, t), LUMINOUS,
    "LuminousPigmentSettings.familyEnabled = arr;\n", "LuminousPigmentSettings.familyEnabled = arr; Leak();\n")
red("a second write tacked onto a Verbs waived ToggleOff", lambda t: waiver_problems(VERBS, t), VERBS,
    '"Pickpocket ");\n', '"Pickpocket "); PropertySettings.bribeEnabled = true;\n')
red("a second statement tacked onto the crown waived line", lambda t: waiver_problems(CROWN, t), CROWN,
    "            if not setting(f, v):\n", "            if not setting(f, v) or setting(\"crownMobEnabled\", True):\n")
red("the Lean waiver riding on the end of a write", lambda t: waiver_problems(LEAN, t), LEAN,
    "            // restore-check: ok only ProofFire",
    "            RM_LeaningScrubSettings.leanPlantsEnabled = leanOn; // restore-check: ok only ProofFire")

# ---------------------------------- 7. ExplosiveKnockback's storeroom proof: its settings waiver, run for real
# storeroom_pit_proof.py waives its resets on "the run snapshots every saved setting before its first reset and
# restore_player_settings puts each back in its finally". The waiver was taken on trust (blind cycle 3 of Explosive
# Knockback: a partial snapshot and a swallowed failed write both stayed green), so its two functions run here, from the
# real source, against a fake bridge: the snapshot holds every saved field, an unreadable field refuses it (None, so the
# run changes nothing), every field goes back, and a write that does not take is named.
import ast  # noqa: E402

SPP = os.path.join(SRC, "ExplosiveKnockback", "proof", "storeroom_pit_proof.py")
EK_MODCS = os.path.join(SRC, "ExplosiveKnockback", "Source", "RM_KnockbackMod.cs")


def spp_problems(text):
    fns = [n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name in ("player_settings", "restore_player_settings")]
    if len(fns) != 2:
        return ["player_settings / restore_player_settings not found"]
    fields = re.findall(r"Scribe_Values\.Look\(ref (\w+),", read(EK_MODCS))
    if len(fields) < 2:
        return ["cannot read the saved fields of %s" % EK_MODCS]
    game, refuse_get, refuse_set = {f: "v_" + f for f in fields}, set(), set()

    def c(tool, **kw):
        f = kw.get("field")
        if kw.get("action") == "get":
            return {"success": False} if f in refuse_get else {"success": True, "value": game.get(f)}
        if f in refuse_set:
            return {"success": False}
        game[f] = kw.get("value")
        return {"success": True}
    ns = {"c": c, "os": os, "MODCS": EK_MODCS, "SETTINGS": "S"}
    exec(compile(ast.Module(body=fns, type_ignores=[]), SPP, "exec"), ns)
    got = []
    snap = ns["player_settings"]()
    if not snap or sorted(snap) != sorted(fields):
        got.append("the snapshot does not hold every saved field")
    for f in fields:
        game[f] = "reset"
    refuse_set.add(fields[0])
    bad = ns["restore_player_settings"](snap or {})
    if bad != [fields[0]]:
        got.append("a write that did not take is not named (got %r)" % (bad,))
    if any(game[f] != "v_" + f for f in fields[1:]):
        got.append("restore did not put every field back")
    refuse_get.add(fields[1])
    if ns["player_settings"]() is not None:
        got.append("an unreadable field gave a partial snapshot")
    return got



WAIVERS[SPP] = [
    'c("jawa/static_call", type=KP, method="Settings", args="reset")',
    'r = str(c("jawa/static_call", type=KP, method="Settings", args=kv).get("result"))',
    'c("jawa/static_call", type=KP, method="Settings", args="reset")',
    'r = str(c("jawa/static_call", type=KP, method="Settings", args=kv).get("result"))',
    'c("jawa/static_call", type=KP, method="Settings", args="reset")',
]


def spp_throw_problems(text):
    """Run the real command through its first reset, failing both at the reset itself and at census before cleanup."""
    fields = re.findall(r"Scribe_Values\.Look\(ref (\w+),", read(EK_MODCS))
    if len(fields) < 2:
        return ["cannot read the saved fields of %s" % EK_MODCS]
    priors = {f: "v_" + f for f in fields}
    out = []

    class ResetFailure(BaseException):
        pass

    for fail_at in ("census", "reset"):
        values = dict(priors)
        reset = False
        failure = RuntimeError("fake storeroom census failed") if fail_at == "census" else ResetFailure("fake throw at reset")

        class FailedCensus:
            def __iter__(self):
                raise failure

        class StoreroomBridge:
            def call(self, tool, **kw):
                nonlocal reset
                if tool == "jawa/mod_settings_field":
                    field = kw["field"]
                    if kw["action"] == "get":
                        return {"success": True, "value": values[field]}
                    values[field] = kw["value"]
                elif tool == "jawa/static_call" and kw["method"] == "Settings" and kw["args"] == "reset":
                    reset = True
                    values.update(dict.fromkeys(fields, "reset"))
                    if fail_at == "reset":
                        raise failure
                elif tool == "jawa/list_things":
                    return {"things": FailedCensus()}
                return {"success": True}

        hose = types.ModuleType("proof_hose")
        hose.PB = StoreroomBridge
        hose.V = types.SimpleNamespace(_wait_playing=lambda *args, **kw: None)
        argv = [SPP, "--out", os.devnull]
        try:
            with patch.dict(sys.modules, {"proof_hose": hose}), patch.object(sys, "argv", argv), \
                    patch.object(sys, "path", list(sys.path)), contextlib.redirect_stdout(io.StringIO()):
                exec(compile(text, SPP, "exec"), {"__file__": SPP, "__name__": "__main__"})
        except (RuntimeError, ResetFailure) as exc:
            if exc is not failure:
                raise
        except SystemExit as exc:
            out.append("%s: the command exited with %r before propagating the failure" % (fail_at, exc.code))
            continue
        else:
            out.append("%s: the failure did not propagate" % fail_at)
            continue
        if not reset:
            out.append("%s: failed before any settings reset" % fail_at)
            continue
        leaked = sorted(f for f in fields if values[f] != priors[f])
        if leaked:
            out.append("%s: settings left changed after throw: %s" % (fail_at, ", ".join(leaked)))
    return out


def spp_unreadable_problems(text):
    """When one saved setting cannot be read, the real command must exit without resetting or changing any setting."""
    fields = re.findall(r"Scribe_Values\.Look\(ref (\w+),", read(EK_MODCS))
    if len(fields) < 2:
        return ["cannot read the saved fields of %s" % EK_MODCS]
    priors = {f: "v_" + f for f in fields}
    values = dict(priors)
    reset = False
    writes = []

    class StoreroomBridge:
        def call(self, tool, **kw):
            nonlocal reset
            if tool == "jawa/mod_settings_field":
                field = kw["field"]
                if kw["action"] == "get":
                    if field == fields[1]:
                        return {"success": False}
                    return {"success": True, "value": values[field]}
                writes.append((field, kw["value"]))
                values[field] = kw["value"]
            elif tool == "jawa/static_call" and kw["method"] == "Settings":
                if kw["args"] == "reset":
                    reset = True
                    values.update(dict.fromkeys(fields, "reset"))
                writes.append(("Settings", kw["args"]))
            return {"success": True}

    hose = types.ModuleType("proof_hose")
    hose.PB = StoreroomBridge
    hose.V = types.SimpleNamespace(_wait_playing=lambda *args, **kw: None)
    argv = [SPP, "--out", os.devnull]
    code = None
    try:
        with patch.dict(sys.modules, {"proof_hose": hose}), patch.object(sys, "argv", argv), \
                patch.object(sys, "path", list(sys.path)), contextlib.redirect_stdout(io.StringIO()):
            exec(compile(text, SPP, "exec"), {"__file__": SPP, "__name__": "__main__"})
    except SystemExit as exc:
        code = exc.code
    out = []
    if code == 0:
        out.append("unreadable setting exited 0")
    if reset:
        out.append("unreadable setting still ran Settings('reset')")
    if writes:
        out.append("unreadable setting wrote settings: %r" % (writes,))
    leaked = sorted(f for f in fields if values[f] != priors[f])
    if leaked:
        out.append("unreadable setting left fields changed: %s" % ", ".join(leaked))
    return out


SPP_TEXT = read(SPP)

got = spp_throw_problems(SPP_TEXT)
check("storeroom: a throw after reset restores every saved setting", not got, "; ".join(got))
unreadable_got = spp_unreadable_problems(SPP_TEXT)
check("storeroom: an unreadable field exits without changing any setting", not unreadable_got, "; ".join(unreadable_got))
check("storeroom_pit_proof's settings waiver holds when run", not spp_problems(SPP_TEXT), "; ".join(spp_problems(SPP_TEXT)))
spp_waiver_got = waiver_problems(SPP, SPP_TEXT)
check("waivers in %s are the audited ones" % os.path.basename(SPP), not spp_waiver_got, "; ".join(spp_waiver_got))
SPP_TAIL_RESET = (
    '        load()  # leave the scene as saved, defaults restored\n'
    '        # restore-check: ok -- the run snapshots every saved setting before its first reset and restore_player_settings puts each back in its finally\n'
    '        c("jawa/static_call", type=KP, method="Settings", args="reset")\n'
)
for name, audit, old, new in (
        ("a failed write swallowed", spp_problems, "            bad.append(f)\n", "            pass\n"),
        ("an unreadable field skipped", spp_problems, "            return None\n        snap[f]",
         "            continue\n        snap[f]"),
        ("the finally skips restoring settings", spp_throw_problems,
         "unset = restore_player_settings(PLAYER)", "unset = []"),
        ("a reset before try leaks on throw", spp_throw_problems,
         "PLAYER = player_settings()\n",
         'PLAYER = player_settings()\nc("jawa/static_call", type=KP, method="Settings", args="reset")\n'),
        ("an unreadable snapshot still resets settings", spp_unreadable_problems,
         "try:\n    if PLAYER is not None:\n", "try:\n    if True:\n"),
        ("a waived reset after finally", lambda t: waiver_problems(SPP, t),
         "sys.exit(0 if rows",
         '# restore-check: ok copied\nc("jawa/static_call", type=KP, method="Settings", args="reset")\nsys.exit(0 if rows'),
        ("a second write tacked onto a waived reset", lambda t: waiver_problems(SPP, t),
         SPP_TAIL_RESET,
         SPP_TAIL_RESET.rstrip("\n") + '; c("jawa/mod_settings_field", action="set", field="enabled", value="False")\n')):
    if SPP_TEXT.count(old) != 1:
        check("mutant storeroom: %s applies" % name, False, "%d matches of %r" % (SPP_TEXT.count(old), old))
        continue
    check("mutant storeroom: %s goes red" % name, bool(audit(SPP_TEXT.replace(old, new))), "the audit stayed green")

print("selftest_proof_restore_check: %s (%d failure(s))" % ("PASS" if not fails else "FAIL", len(fails)))
sys.exit(1 if fails else 0)
