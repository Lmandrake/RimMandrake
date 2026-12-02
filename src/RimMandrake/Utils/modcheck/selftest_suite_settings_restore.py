#!/usr/bin/env python3
"""Selftest for modcheck/suite.py settings restore on empty-string and dictionary-key fields.

Live RimBridge shapes verified against JawaBenchModSettingsFieldTools.cs:
- An empty string setting reads back as {"success": True, "value": None} (Greentide/Oracle)
  or {"success": True, "fieldKind": "static"} with "value" omitted (Pyrelands 2026-11-21).
- A Dictionary<string, T> entry is addressed with key=... on both action="get" and action="set";
  calling get/set without key= reads/writes the whole Dictionary object and fails coercion.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import suite as S  # noqa: E402

CHECKS = []
FAILS = []


def check(name, cond, detail=""):
    CHECKS.append(bool(cond))
    print("%-5s %s%s" % ("PASS" if cond else "FAIL", name, (" -- %s" % detail) if detail and not cond else ""))
    if not cond:
        FAILS.append("%s: %s" % (name, detail))


class BridgeSettingsSession(object):
    """Mirrors JawaBenchModSettingsFieldTools.cs for scalar, empty-string (null / omitted), and dict-key fields."""

    def __init__(self, scalars, dicts=None, omit_empty_fields=(), fail_get_fields=()):
        self.scalars = dict(scalars)
        self.dicts = {k: dict(v) for k, v in (dicts or {}).items()}
        self.omit_empty = set(omit_empty_fields)
        self.fail_get = set(fail_get_fields)
        self.calls = []
        self.bad_sets = []

    def call(self, tool, **kw):
        self.calls.append((tool, dict(kw)))
        if tool != "jawa/mod_settings_field":
            return {"success": True}
        t, f, act, key = kw["typeName"], kw["field"], kw.get("action"), kw.get("key")
        if (t, f) in self.fail_get and act == "get":
            return {"success": False, "message": "simulated unreadable field"}
        if (t, f) in self.dicts:
            if key is None:
                if act == "get":
                    return {"success": True, "value": "System.Collections.Generic.Dictionary`2[System.String,System.Boolean]"}
                self.bad_sets.append(dict(kw))
                return {"success": False, "message": "Could not coerce to Dictionary"}
            d = self.dicts[(t, f)]
            if act == "get":
                if key in d:
                    return {"success": True, "present": True, "value": d[key]}
                return {"success": True, "present": False, "value": None}
            if act == "set":
                d[key] = str(kw["value"])
                return {"success": True}
        if act == "get":
            val = self.scalars.get((t, f), "")
            if val == "" and f in self.omit_empty:
                return {"success": True, "fieldKind": "static"}
            if val == "":
                return {"success": True, "fieldKind": "static", "value": None}
            return {"success": True, "fieldKind": "static", "value": val}
        if act == "set":
            self.scalars[(t, f)] = str(kw["value"])
            return {"success": True}
        return {"success": False}


def run_chain(sess, body):
    st = S.Suite("settings_restore_test")

    @st.chain("c")
    def _c(t):
        body(t)

    ctx = S.TestContext(sess)
    try:
        st.chains[0][1](ctx)
    except RuntimeError:
        pass
    return ctx


def main():
    # 1. Empty string prior serialized as {"success": True, "value": None} (Oracle claudeCliPath / Greentide)
    sess = BridgeSettingsSession({("T", "claudeCliPath"): ""})
    run_chain(sess, lambda t: (
        t.set_setting("T", {"claudeCliPath": "C:\\does\\not\\exist\\claude.exe"}),
        (_ for _ in ()).throw(RuntimeError("component failed")),
    ))
    check("empty-string prior (value=None) restored to ''",
          sess.scalars[("T", "claudeCliPath")] == "",
          "got %r" % (sess.scalars[("T", "claudeCliPath")],))

    # 2. Empty string prior with 'value' key omitted on success=True (Pyrelands 2026-11-21)
    sess = BridgeSettingsSession({("T", "crossBiomeBiomeList"): ""}, omit_empty_fields=("crossBiomeBiomeList",))
    run_chain(sess, lambda t: (
        t.set_setting("T", {"crossBiomeBiomeList": "Desert"}),
        (_ for _ in ()).throw(RuntimeError("component failed")),
    ))
    check("empty-string prior (value key omitted) restored to ''",
          sess.scalars[("T", "crossBiomeBiomeList")] == "",
          "got %r" % (sess.scalars[("T", "crossBiomeBiomeList")],))

    # 3. Dictionary key= settings tracked and restored per key, never written without key=
    sess = BridgeSettingsSession(
        {},
        dicts={("RM_BiomesSettings", "enabled"): {"Pyrelands": "True", "Greentide": "False"}},
    )
    def _dict_body(t):
        t.bridge_call("jawa/mod_settings_field", typeName="RM_BiomesSettings", action="set",
                      field="enabled", key="Pyrelands", value="false")
        t.bridge_call("jawa/mod_settings_field", typeName="RM_BiomesSettings", action="set",
                      field="enabled", key="Greentide", value="true")
        raise RuntimeError("scene threw before manual restore")

    run_chain(sess, _dict_body)
    check("dict key= entries restored independently to their priors",
          sess.dicts[("RM_BiomesSettings", "enabled")] == {"Pyrelands": "True", "Greentide": "False"},
          "got %r" % (sess.dicts[("RM_BiomesSettings", "enabled")],))
    check("dict key= restore never calls set without key=",
          not sess.bad_sets,
          "bad sets: %r" % (sess.bad_sets,))

    # 4. Absent dictionary key (present=False) is NOT overwritten with '' on restore
    sess = BridgeSettingsSession({}, dicts={("RM_BiomesSettings", "enabled"): {}})
    def _absent_key_body(t):
        t.bridge_call("jawa/mod_settings_field", typeName="RM_BiomesSettings", action="set",
                      field="enabled", key="NewBiome", value="false")
        raise RuntimeError("scene threw")

    run_chain(sess, _absent_key_body)
    check("absent dict key is not overwritten with empty string",
          sess.dicts[("RM_BiomesSettings", "enabled")].get("NewBiome") == "false" and not sess.bad_sets,
          "got %r, bad_sets=%r" % (sess.dicts[("RM_BiomesSettings", "enabled")], sess.bad_sets))

    # 5. Genuinely unreadable prior (success=False) is still left alone, never overwritten with ''
    sess = BridgeSettingsSession({("T", "broken"): "orig"}, fail_get_fields=(("T", "broken"),))
    run_chain(sess, lambda t: (
        t.bridge_call("jawa/mod_settings_field", typeName="T", action="set", field="broken", value="changed"),
        (_ for _ in ()).throw(RuntimeError("scene threw")),
    ))
    check("unreadable prior (success=False) is left as set, not overwritten with ''",
          sess.scalars[("T", "broken")] == "changed",
          "got %r" % (sess.scalars[("T", "broken")],))

    print("%d/%d passed" % (sum(CHECKS), len(CHECKS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
