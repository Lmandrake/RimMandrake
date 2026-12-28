#!/usr/bin/env python3
"""selftest_contracts -- the contracts package (CONTRACTS_BUILD_COMMON_READER_FIVE_RECORDS).

  C1  jsonl.decode never raises and every line lands as exactly one Row or Fault (hostile lines)
  C9  jsonl exact outcomes: nested overflow / NaN, duplicate keys, bad bytes inside a string, distinct byte
      fingerprints, BOM, CRLF, huge integers, a text stream that raises, scan_bytes accounting
  C10 compat.ledger_ts is the dispatcher's operand; falsey ts values are passed over without a crash
  C6  the stdlib layers and the dispatcher import nothing outside the standard library and src/RimMandrake (no
      pydantic). A module living in the interpreter's own stdlib dir is stdlib even when sys.stdlib_module_names omits it
  C3  (needs pydantic) AuditRecord == audits.schema.json: required, properties, enums, pattern, every property's JSON type

A check that cannot run is reported with the UNMEASURED phrase and the run never ends ALL PASS.
"""
import io
import json
import os
import subprocess
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
RM = os.path.dirname(HERE)
if RM not in sys.path:
    sys.path.insert(0, RM)
UNMEASURED_PHRASE = "UNMEASURED, not a pass or a fail"
fails, skipped = [], []
n_ok = 0


def check(name, cond, detail=""):
    global n_ok
    if cond:
        n_ok += 1
    else:
        fails.append(name)
        print("FAIL %s %s" % (name, detail))


def skip(name, why):
    skipped.append(name)
    print("SKIP %s: %s -- %s" % (name, why, UNMEASURED_PHRASE))


def foreign_imports(code):
    """Run `code` in a fresh interpreter (cwd src/RimMandrake) -> (ok, modules imported from outside the standard
    library and src/RimMandrake)."""
    probe = ("import sys\n_base = set(sys.modules)\n" + code + "\nimport sys, os\nrm = os.path.realpath(%r) + os.sep\nbad = []\n"
             "import sysconfig\nstd = os.path.realpath(sysconfig.get_paths()['stdlib']) + os.sep\n"
             "for k, m in list(sys.modules.items()):\n"
             "    top = k.split('.')[0]\n"
             "    if k in _base or top in sys.stdlib_module_names or k in sys.builtin_module_names:\n"
             "        continue\n"
             "    f = getattr(m, '__file__', None)\n"
             "    if f and os.path.realpath(f).startswith(std) and 'site-packages' not in f and 'dist-packages' not in f:\n"
             "        continue\n"
             "    if f and os.path.realpath(f).startswith(rm):\n"
             "        continue\n"
             "    bad.append(k)\n"
             "print('FOREIGN=' + ','.join(sorted(bad)))\n") % RM
    r = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, timeout=120, cwd=RM,
                       env=dict(os.environ, TESTQ_QUEUE=tempfile.gettempdir()))
    line = [x for x in r.stdout.splitlines() if x.startswith("FOREIGN=")]
    if r.returncode != 0 or not line:
        return False, (r.stdout + r.stderr)[-300:]
    bad = [x for x in line[-1][8:].split(",") if x]
    return not bad, bad


# ------------------------------------------------------------------ stdlib checks

def c1(CJ):
    deep = '{"a":' * 100000 + "1" + "}" * 100000
    hostile = ["", "  ", "{", "[1]", "null", "1e999", '{"a": NaN}', '{"a":1,"a":2}', "\ufffd", "\x00", deep,
               b"\xff\xfe{}", '{"x": "' + "y" * 100000 + '"}']
    raised = 0
    for strict in (False, True):
        for i, ln in enumerate(hostile):
            try:
                r = CJ.decode(ln, i, strict=strict)
                check("C1 one outcome", (r.ok and hasattr(r, "value")) or (not r.ok and r.code), repr(ln)[:60])
            except BaseException:  # noqa: BLE001
                raised += 1
    check("C1 decode never raises", raised == 0, "%d raised" % raised)
    rows, faults = CJ.scan(hostile)
    check("C1 scan accounts every line", len(rows) + len(faults) == len(hostile))
    check("C1 deep is too_deep", CJ.decode(deep).code == CJ.TOO_DEEP)


def c9(CJ):
    def both(line, lenient, strict_code, name):
        try:
            lo, st = CJ.decode(line), CJ.decode(line, strict=True)
        except Exception as e:  # noqa: BLE001
            check("C9 %s decodes without raising" % name, False, repr(e))
            return None, None
        check("C9 %s lenient" % name, (lo.ok if lenient == "row" else lo.code == lenient), lo)
        check("C9 %s strict" % name, (st.ok if strict_code == "row" else (not st.ok and st.code == strict_code)), st)
        return lo, st

    both('{"a": {"b": 1e999}}', "row", 'nonfinite', "nested overflow")          # review #6: parse_float path
    both('{"a": [1, -1e400]}', "row", 'nonfinite', "nested negative overflow")
    both('{"a": {"b": NaN}}', "row", 'nonfinite', "nested NaN")
    both('{"a": {"b": 1, "b": 2}}', "row", 'dup_key', "nested duplicate key")
    both('{"a": 1.5e10}', "row", "row", "finite float")
    lo, st = both(b'{"x": "\xff"}', "row", 'not_utf8', "bad byte inside a string")   # review #7
    check("C9 lenient keeps U+FFFD", lo is not None and lo.ok and lo.value == {"x": "\ufffd"}, getattr(lo, "value", None))
    both('{"x": "\ufffd"}', "row", 'replacement_char', "a str line holding U+FFFD")
    both("{\"x\": \"\ufffd\"}".encode(), "row", "row", "valid UTF-8 bytes of U+FFFD")  # real character, not damage
    try:
        fa, fb = CJ.decode(b'{"x": "\xff"}', strict=True), CJ.decode(b'{"x": "\xfe"}', strict=True)
    except Exception as e:  # noqa: BLE001
        fa = fb = types.SimpleNamespace(sha256=repr(e))
    check("C9 fingerprints differ for different bytes", fa.sha256 != fb.sha256, (fa.sha256, fb.sha256))
    import hashlib
    check("C9 fingerprint is over the original bytes", fa.sha256 == hashlib.sha256(b'{"x": "\xff"}').hexdigest())
    both('\ufeff{"a": 1}', 'not_json', 'not_json', "BOM (str)")
    both(b'\xef\xbb\xbf{"a": 1}', 'not_json', 'not_json', "BOM (bytes)")
    both('{"a": 1}\r\n', "row", "row", "CRLF")
    both('{"a": ' + "1" * 5000 + "}", 'not_json', 'not_json', "huge integer (int max str digits)")
    both('{"a": ' + "1" * 4000 + "}", "row", "row", "big integer under the limit")
    # review #8: a text stream that raises mid-iteration is accounted, not raised
    bad = io.TextIOWrapper(io.BytesIO(b'{"a": 1}\n' + b"\xff" * 9000 + b'\n{"b": 2}\n'), encoding="utf-8")
    try:
        rows, faults = CJ.scan(bad)
        check("C9 raising stream -> unreadable_stream fault",
              faults and faults[-1].code == 'unreadable_stream', [f.code for f in faults])
    except Exception as e:  # noqa: BLE001
        check("C9 scan over a raising stream never raises", False, repr(e))
    if not hasattr(CJ, "scan_bytes"):
        check("C9 scan_bytes exists (binary path, review #8)", False)
        return
    rows, faults = CJ.scan_bytes(b'{"a": 1}\n\xff\xff\n{"b": 2}\n\n')
    check("C9 scan_bytes accounts every physical line", len(rows) + len(faults) == 4, (rows, faults))
    check("C9 scan_bytes keeps the line after bad bytes", [r.value for r in rows] == [{"a": 1}, {"b": 2}], rows)
    rows, faults = CJ.scan_bytes(io.BytesIO(b'{"a": 1}\n{"b": "\xff"}\n'), strict=True)
    check("C9 scan_bytes strict names not_utf8", [f.code for f in faults] == ['not_utf8'], faults)


def c10(CC):
    for v in (None, 0, False, [], {}, ""):
        check("C10 ledger_ts(%r) is ''" % (v,), CC.ledger_ts({"ts": v}) == "")
    check("C10 ledger_ts absent", CC.ledger_ts({}) == "")
    check("C10 ledger_ts str", CC.ledger_ts({"ts": "2026-10-27T00:00:00Z"}) == "2026-10-27T00:00:00Z")
    check("C10 truthy non-str unusable", not CC.ledger_event_usable({"ts": 5}))
    for v in ("yesterday", "2026-99-99T99:99:99Z", "2026-10-27T00:00:00Z\n", "2026-10-27"):
        check("C10 non-ISO ts %r is passed over (LEDGER_TS_HARDEN_NONISO_AFTER_CUTOFF)" % v,
              not CC.ledger_event_usable({"ts": v}))
    check("C10 ISO ts usable", CC.ledger_event_usable({"ts": "2026-10-27T00:00:00+02:00"}))
    check("C10 absent ts usable", CC.ledger_event_usable({}))
    # review night: an offset ts is usable, so it must compare as the instant it names, not as text
    check("C10 offset ts compares as UTC (+02:00 at 12:00 is before 11:00Z)",
          not CC.ledger_ts({"ts": "2026-10-27T12:00:00+02:00"}) > "2026-10-27T11:00:00Z")
    check("C10 offset ts after the cutoff in UTC counts",
          CC.ledger_ts({"ts": "2026-10-27T05:00:00-07:00"}) > "2026-10-27T11:00:00Z")
    check("C10 fractional ts is its whole second (same-second rule)",
          CC.ledger_ts({"ts": "2026-10-27T12:00:01.500Z"}) == "2026-10-27T12:00:01Z")
    sys.path.insert(0, os.path.join(RM, "rimflow"))
    import dispatcher
    src = open(dispatcher.__file__, encoding="utf-8").read()
    check("C10 dispatcher compares the shared operand", "CC.ledger_ts(ev) > since_iso" in src)
    with tempfile.TemporaryDirectory(prefix="selftest_contracts_") as clone:
        d = os.path.join(clone, "infrastructure", "state", "ledger", "events")
        os.makedirs(d)
        with open(os.path.join(d, "BENCH.jsonl"), "w", encoding="utf-8") as f:
            for v in (None, 0, False, [], {}):
                f.write(json.dumps({"ts": v, "seat": "BENCH", "event": "note"}) + "\n")
            f.write(json.dumps({"ts": "2026-10-27T12:00:00Z", "seat": "BENCH", "event": "note"}) + "\n")
        with open(os.path.join(d, "BENCH.jsonl"), "ab") as f:
            # a bad byte inside a VALUE: the line is skipped whole, never accepted with U+FFFD in its id (commissioning)
            f.write(b'{"ts": "2026-10-27T13:00:00Z", "seat": "BENCH", "event": "note", "id": "X_\xff_Y"}\n')
            # a lone CR splits lines as text mode did (the old reader), so both events are seen
            f.write(b'{"ts": "2026-10-27T14:00:00Z", "seat": "BENCH", "event": "a"}\r'
                    b'{"ts": "2026-10-27T15:00:00Z", "seat": "BENCH", "event": "b"}\r\n')
        try:
            got = dispatcher.seat_events_since(clone, "BENCH", "2026-10-27T00:00:00Z")
            check("C10 falsey ts and a damaged line passed over, CR splits like text mode", [e["ts"] for e in got] == ["2026-10-27T12:00:00Z", "2026-10-27T14:00:00Z", "2026-10-27T15:00:00Z"], got)
        except Exception as e:  # noqa: BLE001
            check("C10 falsey ts never crash the tick", False, repr(e))


def c6():
    for code in ("from contracts import jsonl, compat, blind_core",
                 "import sys; sys.path.insert(0, 'rimflow'); import dispatcher"):
        ok, bad = foreign_imports(code)
        check("C6 stdlib + RimMandrake only: " + code.split(";")[-1].strip(), ok, bad)
    ok, bad = foreign_imports("import zoneinfo")
    name = "C6 a stdlib import that loads _sysconfigdata (zoneinfo) is not foreign"
    check(name, ok, bad)
    if ok:
        print("PASS " + name)
    ok, bad = foreign_imports("from contracts import models")
    check("C6 the instrument sees a foreign import (models -> pydantic)", not ok and "pydantic" in bad, bad)


# ------------------------------------------------------------------ pydantic checks

def c3(CM):
    sys.path.insert(0, os.path.join(RM, "rimflow"))
    import audits
    sch = audits.schema()
    fields = CM.AuditRecord.model_fields
    req = sorted(k for k, f in fields.items() if f.is_required())
    check("C3 required", req == sorted(sch["required"]), (req, sch["required"]))
    check("C3 properties", sorted(fields) == sorted(sch["properties"]), sorted(set(fields) ^ set(sch["properties"])))
    for k in ("why_picked", "verdict"):
        lit = fields[k].annotation.__args__
        check("C3 enum " + k, list(lit) == sch["properties"][k]["enum"], (lit, sch["properties"][k]["enum"]))
    check("C3 sha pattern", sch["properties"]["sha"]["pattern"] == CM.HEX7_40)
    # every property's JSON type, value by value (review #16): the model's type errors == the schema's type rule
    import pydantic
    base = {"ts": "2026-10-27T00:00:00Z", "item": "X_Y_Z", "sha": "abcdef1", "run": "r1", "why_picked": "rank",
            "flags": [], "verdict": "UNRESOLVED", "defect_class": None, "evidence": ["D:\\a"], "waiting_for": None}
    samples = {"string": "x", "number": 1.5, "integer": 2, "boolean": True, "null": None, "array": ["x"],
               "object": {"k": "v"}}
    jtype = {"string": str, "null": type(None), "array": list, "object": dict}
    typed = 0
    for k, p in sch["properties"].items():
        if "type" not in p:
            continue
        allowed = p["type"] if isinstance(p["type"], list) else [p["type"]]
        for sname, sval in list(samples.items()) + [("array_of_int", [1])]:
            want = any(isinstance(sval, jtype.get(t, ())) and not isinstance(sval, bool) or
                       (t == "boolean" and isinstance(sval, bool)) for t in allowed)
            if sname == "array_of_int":
                want = "array" in allowed and p.get("items", {}).get("type") != "string"
            d = dict(base, **{k: sval})
            try:
                CM.AuditRecord.model_validate(d)
                type_err = False
            except pydantic.ValidationError as e:
                type_err = any(x["loc"] and x["loc"][0] == k and x["type"].endswith("_type") for x in e.errors())
            check("C3 type %s=%s" % (k, sname), want == (not type_err), (allowed, type_err))
            typed += 1
    check("C3 type checks ran", typed >= 50, typed)


def guard(name, fn, *a):
    try:
        return fn(*a)
    except Exception as e:  # noqa: BLE001 - a check that crashes is a failure, never a silent stop
        import traceback
        traceback.print_exc()
        check(name + " ran to the end", False, repr(e))


def main():
    from contracts import jsonl as CJ, compat as CC
    guard('C1', c1, CJ)
    guard('C9', c9, CJ)
    guard('C10', c10, CC)
    guard('C6', c6)
    try:
        import pydantic  # noqa: F401
    except ImportError:
        skip("C3", "pydantic missing (pip install --user -r src/RimMandrake/contracts/requirements.lock)")
        return finish()
    from contracts import models as CM
    guard('C3', c3, CM)
    return finish()


def finish():
    if fails:
        print("selftest_contracts: %d ok, %d fail" % (n_ok, len(fails)))
        return 1
    if skipped:
        print("selftest_contracts: %d ok, 0 fail, %d checks skipped (%s): %s" % (n_ok, len(skipped),
                                                                               " ".join(skipped), UNMEASURED_PHRASE))
        return 0
    print("selftest_contracts: %d ok, 0 fail -- ALL PASS" % n_ok)
    return 0


if __name__ == "__main__":
    sys.exit(main())
