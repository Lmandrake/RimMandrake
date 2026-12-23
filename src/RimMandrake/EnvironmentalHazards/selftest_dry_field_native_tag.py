#!/usr/bin/env python3
"""Regression check for RM_CompDryFieldEmitter.TryRepel respecting CompProperties_DryFieldEmitter.nativeTag.

CompProperties_DryFieldEmitter declares `public string nativeTag;` promising that a pawn whose race carries
RM_HazardNativeExtension listing that tag is not affected (replacing hand-kept immuneThingDefs lists).
TryRepel must check Props.nativeTag via RM_HazardNativeExtension.IsNativeTo(animal.def, Props.nativeTag)
before applying aversionHediff or PanicFlee.

Green on the repaired source; each planted break turns _native_tag_findings red.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EMITTER_CS = os.path.join(HERE, "Source", "RM_CompDryFieldEmitter.cs")
NATIVE_EXT_CS = os.path.join(HERE, "Source", "RM_HazardNativeExtension.cs")

FAILS = []


def check(name, cond, detail=""):
    print("%s  %s%s" % ("ok  " if cond else "FAIL", name, "" if cond else " | " + detail))
    if not cond:
        FAILS.append(name)


def _strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return "\n".join(ln.split("//", 1)[0] for ln in text.splitlines())


def _method_body(text, signature):
    i = text.find(signature)
    if i < 0:
        return None
    j = text.find("{", i)
    if j < 0:
        return None
    depth = 0
    for k in range(j, len(text)):
        if text[k] == "{":
            depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0:
                return _strip_comments(text[j + 1:k])
    return None


def _native_tag_findings(emitter_src, native_ext_src):
    errs = []
    if not re.search(r"\bpublic\s+string\s+nativeTag\s*;", _strip_comments(emitter_src)):
        errs.append("CompProperties_DryFieldEmitter no longer declares public string nativeTag")
    if not re.search(r"\bpublic\s+static\s+bool\s+IsNativeTo\s*\(\s*ThingDef\s+\w+\s*,\s*string\s+\w+\s*\)",
                     _strip_comments(native_ext_src)):
        errs.append("RM_HazardNativeExtension.IsNativeTo(ThingDef, string) not found")
    body = _method_body(emitter_src, "void TryRepel(")
    if body is None:
        return errs + ["TryRepel method not found in RM_CompDryFieldEmitter.cs"]
    m_gate = re.search(
        r"if\s*\((?:[^()]|\([^()]*\))*RM_HazardNativeExtension\.IsNativeTo\s*\(\s*animal\.def\s*,\s*Props\.nativeTag\s*\)(?:[^()]|\([^()]*\))*\)\s*\{[^}]*\breturn\s*;",
        body,
        flags=re.S,
    )
    if not m_gate:
        errs.append("TryRepel does not return early when RM_HazardNativeExtension.IsNativeTo(animal.def, Props.nativeTag)")
        return errs
    m_apply = re.search(r"\bAddHediff\s*\(|\bTryStartMentalState\s*\(", body)
    if not m_apply:
        errs.append("TryRepel no longer applies aversionHediff / PanicFlee")
    elif m_gate.start() > m_apply.start():
        errs.append("TryRepel checks Props.nativeTag after applying aversionHediff / PanicFlee")
    return errs


def main():
    emitter_src = open(EMITTER_CS, encoding="utf-8").read().replace("\r\n", "\n")
    native_ext_src = open(NATIVE_EXT_CS, encoding="utf-8").read().replace("\r\n", "\n")

    errs = _native_tag_findings(emitter_src, native_ext_src)
    check("shipped RM_CompDryFieldEmitter.TryRepel honours Props.nativeTag", not errs, "; ".join(errs))

    if not FAILS:
        gate_rx = re.compile(
            r"if\s*\((?:[^()]|\([^()]*\))*RM_HazardNativeExtension\.IsNativeTo\s*\(\s*animal\.def\s*,\s*Props\.nativeTag\s*\)(?:[^()]|\([^()]*\))*\)\s*\{[^}]*\breturn\s*;\s*\}",
            flags=re.S,
        )
        m = gate_rx.search(emitter_src)
        check("sanity: located nativeTag gate in RM_CompDryFieldEmitter.cs", m is not None)
        if m is not None:
            gate = m.group(0)
            plants = [
                ("plant: remove nativeTag check", emitter_src.replace(gate, "", 1)),
                ("plant: comment out nativeTag check",
                 emitter_src.replace(gate, "\n".join("// " + ln for ln in gate.splitlines()), 1)),
                ("plant: hardcode tag instead of Props.nativeTag",
                 emitter_src.replace("IsNativeTo(animal.def, Props.nativeTag)", 'IsNativeTo(animal.def, "HardcodedTag")', 1)),
                ("plant: check nativeTag after AddHediff",
                 emitter_src.replace(gate, "", 1).replace(
                     "animal.health.AddHediff(hediff);",
                     "animal.health.AddHediff(hediff);\n            " + gate,
                     1,
                 )),
            ]
            for label, broken in plants:
                check("sanity changed: " + label, broken != emitter_src)
                perrs = _native_tag_findings(broken, native_ext_src)
                check(label + " -> fails as expected", bool(perrs), "planted defect went uncaught")

    print("%s (%d failure(s))" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
