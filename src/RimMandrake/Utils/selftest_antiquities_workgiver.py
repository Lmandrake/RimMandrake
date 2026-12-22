#!/usr/bin/env python3
"""selftest_antiquities_workgiver.py -- regression check for WorkGiver_ExamineAntiquity.JobOnThing.

Guards against two defects in src/RimUtinni/Antiquities/Source/WorkGiver_ExamineAntiquity.cs:
  1. Ignoring `forced` on CanReserveAndReach (antiquity) and CanReserve (reading station), which
     prevents right-click prioritizing a skilled colonist over another pawn's reservation.
  2. Hardcoding Danger.None instead of `forced ? Danger.Deadly : pawn.NormalMaxDanger()`, which
     blocks fetching an antiquity or reaching a station across Danger.Some cells during normal work
     and even when explicitly forced by the player.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
WORKGIVER = os.path.join(
    REPO, "src", "RimUtinni", "Antiquities", "Source", "WorkGiver_ExamineAntiquity.cs"
)


def _strip_cs_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def _extract_brace_block(text, header_pattern):
    m = re.search(header_pattern, text)
    if not m:
        return None
    brace = text.find("{", m.end() - 1)
    if brace < 0:
        return None
    depth = 0
    for idx in range(brace, len(text)):
        ch = text[idx]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[brace + 1:idx]
    return None


def _extract_call_args(text, call_pattern):
    m = re.search(call_pattern, text)
    if not m:
        return None
    lparen = text.find("(", m.start())
    if lparen < 0:
        return None
    depth = 0
    for idx in range(lparen, len(text)):
        ch = text[idx]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return text[lparen + 1:idx]
    return None


def _split_top_level_args(arg_str):
    parts, cur, depth = [], [], 0
    for ch in arg_str:
        if ch in "([{":
            depth += 1
            cur.append(ch)
        elif ch in ")]}":
            depth -= 1
            cur.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        parts.append(tail)
    return parts


def check_workgiver(source_text):
    clean = _strip_cs_comments(source_text)
    errs = []
    body = _extract_brace_block(
        clean, r"\bpublic\s+override\s+Job\s+JobOnThing\s*\([^)]*\)\s*\{"
    )
    if body is None:
        return ["WorkGiver_ExamineAntiquity.JobOnThing not found"]

    if re.search(r"\bDanger\.None\b", body):
        errs.append("JobOnThing hardcodes Danger.None instead of forced ? Danger.Deadly : pawn.NormalMaxDanger()")

    m_danger = re.search(
        r"\bDanger\s+(\w+)\s*=\s*forced\s*\?\s*Danger\.Deadly\s*:\s*pawn\.NormalMaxDanger\s*\(\s*\)\s*;",
        body,
    )
    danger_var = m_danger.group(1) if m_danger else None
    if not danger_var:
        errs.append("JobOnThing does not compute Danger maxDanger = forced ? Danger.Deadly : pawn.NormalMaxDanger()")

    # Antiquity reservation + reachability
    ant_args_raw = _extract_call_args(body, r"\bpawn\.CanReserveAndReach\s*\(")
    if ant_args_raw is None:
        errs.append("JobOnThing does not call pawn.CanReserveAndReach")
    else:
        ant_args = _split_top_level_args(ant_args_raw)
        if len(ant_args) < 3 or (danger_var and ant_args[2] != danger_var):
            errs.append("CanReserveAndReach does not pass %s as maxDanger: %r" % (danger_var or "maxDanger", ant_args))
        has_forced = (
            (len(ant_args) >= 7 and ant_args[6] == "forced")
            or any(re.match(r"^ignoreOtherReservations\s*:\s*forced$", a) for a in ant_args)
        )
        if not has_forced:
            errs.append("CanReserveAndReach does not forward forced to ignoreOtherReservations: %r" % (ant_args,))

    # TraverseParms for station search
    tp_args_raw = _extract_call_args(body, r"\bTraverseParms\.For\s*\(")
    if tp_args_raw is None:
        errs.append("JobOnThing does not call TraverseParms.For")
    else:
        tp_args = _split_top_level_args(tp_args_raw)
        if len(tp_args) < 2 or (danger_var and tp_args[1] != danger_var):
            errs.append("TraverseParms.For does not pass %s as maxDanger: %r" % (danger_var or "maxDanger", tp_args))

    # Station reservation
    st_args_raw = _extract_call_args(body, r"\bpawn\.CanReserve\s*\(")
    if st_args_raw is None:
        errs.append("JobOnThing does not call pawn.CanReserve for station")
    else:
        st_args = _split_top_level_args(st_args_raw)
        has_st_forced = (
            (len(st_args) >= 5 and st_args[4] == "forced")
            or any(re.match(r"^ignoreOtherReservations\s*:\s*forced$", a) for a in st_args)
        )
        if not has_st_forced:
            errs.append("station CanReserve does not forward forced to ignoreOtherReservations: %r" % (st_args,))

    return errs


def main():
    text = open(WORKGIVER, encoding="utf-8").read()
    errs = check_workgiver(text)
    if errs:
        for e in errs:
            print("FAIL " + e)
        return 1
    print("ok   WorkGiver_ExamineAntiquity.JobOnThing respects forced and maxDanger")

    # Mutant checks: reverting any of the repaired clauses must fail check_workgiver.
    mutants = [
        (
            "hardcoded Danger.None",
            re.sub(
                r"\bDanger\s+\w+\s*=\s*forced\s*\?\s*Danger\.Deadly\s*:\s*pawn\.NormalMaxDanger\s*\(\s*\)\s*;",
                "Danger maxDanger = Danger.None;",
                text,
            ),
        ),
        (
            "drop forced from CanReserveAndReach",
            re.sub(
                r"pawn\.CanReserveAndReach\([^)]*\)",
                "pawn.CanReserveAndReach(t, PathEndMode.ClosestTouch, maxDanger)",
                text,
            ),
        ),
        (
            "drop maxDanger from TraverseParms.For",
            re.sub(r"TraverseParms\.For\([^)]*\)", "TraverseParms.For(pawn)", text),
        ),
        (
            "drop forced from station CanReserve",
            re.sub(r"pawn\.CanReserve\([^)]*\)", "pawn.CanReserve(s)", text),
        ),
    ]
    for label, mtext in mutants:
        if mtext == text:
            print("FAIL mutant setup did not change source for: " + label)
            return 1
        merrs = check_workgiver(mtext)
        if not merrs:
            print("FAIL mutant not caught: " + label)
            return 1
        print("ok   mutant %s -> FAIL (%s)" % (label, merrs[0]))

    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
