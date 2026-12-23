#!/usr/bin/env python3
"""Regression checks for RM_FoundTechStudy.cs.

Guards against:
  1. RM_CompFoundTechStudy relying solely on periodic CompTick* Refresh() calls
     (TickerType.Never items like hides never tick, and TickerType.Long plants
     lag up to 2000 ticks after a Mod Settings toggle or reveal).
  2. RM_CompFoundTechStudy / RM_FoundTechKnowledge ignoring Props.project.IsFinished
     (a project finished while the gate was off becoming studiable again when the
     gate is turned back on and firing a bogus reveal letter).
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAILS = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


def _advance_token(text, i):
    """If text[i:] begins a C# comment or string/char literal, return (end_idx, is_comment)."""
    n = len(text)
    c = text[i]
    nxt = text[i + 1] if i + 1 < n else ""
    if c == "/" and nxt == "/":
        end = text.find("\n", i + 2)
        return (n if end == -1 else end, True)
    if c == "/" and nxt == "*":
        end = text.find("*/", i + 2)
        return (n if end == -1 else end + 2, True)
    if c == "@" and nxt == '"':
        j = i + 2
        while j < n:
            if text[j] == '"':
                if j + 1 < n and text[j + 1] == '"':
                    j += 2
                    continue
                return (j + 1, False)
            j += 1
        return (n, False)
    if c in ('"', "'"):
        j = i + 1
        while j < n:
            if text[j] == "\\":
                j += 2
                continue
            if text[j] == c:
                return (j + 1, False)
            j += 1
        return (n, False)
    return (None, False)


def strip_comments(text):
    out = []
    i, n = 0, len(text)
    while i < n:
        end, is_comment = _advance_token(text, i)
        if end is not None:
            if not is_comment:
                out.append(text[i:end])
            i = end
            continue
        out.append(text[i])
        i += 1
    return "".join(out)


def extract_brace_body(text, marker):
    """Return the brace-balanced { ... } block immediately following marker (or regex match), or None."""
    if isinstance(marker, str):
        start = text.find(marker)
        if start == -1:
            return None
        i = start + len(marker)
    else:
        m = re.search(marker, text)
        if not m:
            return None
        i = m.end()
    n = len(text)
    depth = 0
    open_idx = None
    while i < n:
        end, _ = _advance_token(text, i)
        if end is not None:
            i = end
            continue
        ch = text[i]
        if ch == "{":
            if depth == 0:
                open_idx = i
            depth += 1
        elif ch == "}" and depth > 0:
            depth -= 1
            if depth == 0:
                return text[open_idx:i + 1]
        i += 1
    return None


def extract_member(text, marker):
    """Return a brace-bodied or expression-bodied (=> ...;) member following marker, or None."""
    start = text.find(marker)
    if start == -1:
        return None
    i = start + len(marker)
    n = len(text)
    while i < n:
        end, _ = _advance_token(text, i)
        if end is not None:
            i = end
            continue
        if text[i] == "{":
            return extract_brace_body(text[start:], marker)
        if text[i:i + 2] == "=>":
            j = i + 2
            while j < n:
                end2, _ = _advance_token(text, j)
                if end2 is not None:
                    j = end2
                    continue
                if text[j] == ";":
                    return text[start:j + 1]
                j += 1
            return None
        i += 1
    return None


def foundtech_findings(src):
    bad = []
    code = strip_comments(src)
    comp = extract_brace_body(code, "class RM_CompFoundTechStudy")
    if comp is None:
        return ["class RM_CompFoundTechStudy not found"]

    refresh_fn = extract_brace_body(comp, "void Refresh(")
    avail_member = extract_member(comp, "bool Available")
    if refresh_fn is None:
        bad.append("RM_CompFoundTechStudy.Refresh() not found")
    elif "IsFinished" not in refresh_fn and not (
        "Available" in refresh_fn and avail_member is not None and "IsFinished" in avail_member
    ):
        bad.append("RM_CompFoundTechStudy.Refresh()/Available does not check Props.project.IsFinished")

    study_fn = extract_brace_body(comp, "void Study(")
    if study_fn is None:
        bad.append("RM_CompFoundTechStudy.Study() not found")
    else:
        if "Refresh();" not in study_fn:
            bad.append("RM_CompFoundTechStudy.Study() does not call Refresh() after crediting points")
        if "IsFinished" not in study_fn:
            bad.append("RM_CompFoundTechStudy.Study() still credits points for an already-finished project")

    inspect_fn = extract_brace_body(comp, "string CompInspectStringExtra(")
    if inspect_fn is None:
        bad.append("RM_CompFoundTechStudy.CompInspectStringExtra() not found")
    elif "IsFinished" not in inspect_fn:
        bad.append("RM_CompFoundTechStudy.CompInspectStringExtra() still shows progress on an already-finished project")

    knowledge_cls = extract_brace_body(code, "class RM_FoundTechKnowledge")
    add_fn = extract_brace_body(knowledge_cls, "void Add(") if knowledge_cls is not None else None
    if add_fn is None:
        bad.append("RM_FoundTechKnowledge.Add() not found")
    elif "IsFinished" not in add_fn:
        bad.append("RM_FoundTechKnowledge.Add() does not guard against project.IsFinished")

    patch_cls = extract_brace_body(code, "class RM_Patch_FoundTechHidden")
    ctor = extract_brace_body(patch_cls, "static RM_Patch_FoundTechHidden(") if patch_cls is not None else None
    if patch_cls is None or ctor is None:
        bad.append("RM_Patch_FoundTechHidden static constructor not found")
    else:
        m_target = re.search(
            r"MethodBase\s+(\w+)\s*=\s*AccessTools\.Method\(\s*typeof\(\s*CompStudiable\s*\)\s*,\s*"
            r"(?:nameof\(\s*CompStudiable\.CurrentlyStudiable\s*\)|\"CurrentlyStudiable\")\s*\)",
            ctor,
        )
        if not m_target:
            bad.append("RM_Patch_FoundTechHidden does not patch CompStudiable.CurrentlyStudiable for live sync")
        else:
            var = m_target.group(1)
            m_patch = re.search(
                r"harmony\.Patch\(\s*" + re.escape(var) + r"\s*,\s*prefix\s*:\s*new\s+HarmonyMethod\(\s*"
                r"[^,]+,\s*(?:nameof\(\s*(\w+)\s*\)|\"(\w+)\")\s*\)\s*\)",
                ctor,
            )
            if not m_patch:
                bad.append("RM_Patch_FoundTechHidden does not register a prefix on CompStudiable.CurrentlyStudiable")
            else:
                handler = m_patch.group(1) or m_patch.group(2)
                handler_fn = extract_brace_body(
                    patch_cls,
                    re.compile(r"\b(?:void|bool)\s+" + re.escape(handler) + r"\s*\([^)]*\)"),
                )
                if handler_fn is None or "RM_CompFoundTechStudy" not in handler_fn or "Refresh()" not in handler_fn:
                    bad.append("CompStudiable.CurrentlyStudiable prefix does not call Refresh() on RM_CompFoundTechStudy")

    return bad


FT_SRC = open(os.path.join(HERE, "Source", "RM_FoundTechStudy.cs"), encoding="utf-8").read().replace("\r\n", "\n")

ft_bad = foundtech_findings(FT_SRC)
check("RM_FoundTechStudy.cs passes live-sync and IsFinished guards", ft_bad == [], repr(ft_bad))

# Planted-fault sanity probes on the checkers themselves (only meaningful once shipped passes).
if not ft_bad:
    for label, broken in (
        ("drop CurrentlyStudiable patch", FT_SRC.replace("CurrentlyStudiable", "RemovedMethod")),
        (
            "switch CurrentlyStudiable patch from prefix to postfix",
            FT_SRC.replace(
                "harmony.Patch(currently,\n                        prefix: new HarmonyMethod(typeof(RM_Patch_FoundTechHidden), nameof(SyncStudyEnabled)));",
                "harmony.Patch(currently,\n                        postfix: new HarmonyMethod(typeof(RM_Patch_FoundTechHidden), nameof(SyncStudyEnabled)));",
            ),
        ),
        ("drop Refresh() in CurrentlyStudiable prefix", FT_SRC.replace("found.Refresh();", "// removed")),
        ("drop Study() Refresh()", FT_SRC.replace("Refresh();\n        }\n\n        public override string CompInspectStringExtra", "}\n\n        public override string CompInspectStringExtra")),
        ("drop IsFinished guard only in Available/Refresh", FT_SRC.replace("&& !(Current.Game != null && Props.project.IsFinished)\n", "")),
        (
            "drop IsFinished guard only in Study()",
            FT_SRC.replace(
                "if (gained > 0f && GateOn && Props.project != null && !Props.project.IsFinished)",
                "if (gained > 0f && GateOn && Props.project != null)",
            ),
        ),
        (
            "drop IsFinished guard only in CompInspectStringExtra() with trailing IsFinished method",
            FT_SRC.replace(
                "if (!GateOn || Props.project == null || Props.project.IsFinished)",
                "if (!GateOn || Props.project == null)",
            ).replace(
                "            return line;\n        }\n    }",
                "            return line;\n        }\n\n        private bool TrailingCheck() => Props.project.IsFinished;\n    }",
            ),
        ),
        (
            "drop IsFinished guard only in RM_FoundTechKnowledge.Add()",
            FT_SRC.replace("if (project == null || project.IsFinished)", "if (project == null)"),
        ),
    ):
        check("sanity: planted fault mutates source (" + label + ")", broken != FT_SRC)
        check("sanity: planted fault detected (" + label + ")", bool(foundtech_findings(broken)))

print("%d failure(s)" % len(FAILS))
sys.exit(1 if FAILS else 0)
