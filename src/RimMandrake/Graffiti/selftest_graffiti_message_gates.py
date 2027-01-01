#!/usr/bin/env python3
"""sc_message_counts (stories_not_tax, offline; split from sc_lived_in_soak): Graffiti's messages stay few because every message site
is gated to one message per event or per day, and the counters start at zero in each game.

Every call of GraffitiSocial.Tell (the one door of the mod's messages; it counts each one in messagesSent) is found in the mod's source.
Each site must carry its own gate in the lines before the call, as listed in SITES: the per-day logs (LoggedToday, MournedAloudToday),
the raid letter's spacing (RaidMessageDue), one summary per spree (spreeOver.Remove), one line per fit (fitState.told), and so on. A
Tell site that SITES does not list is red: a new message with no gate read. The day windows are read from the source too: each per-day
gate compares against GenDate.TicksPerDay and RaidMessageDue against its spacing, so a gate that lost its clock is red. The counters'
reset at each new or loaded game is T_MSG_COUNTERS_RESET (selftest_graffiti_message_counters.py), run here as its last part.

--plant runs the read on planted copies (a gate removed, a window shortened, a new ungated site) and requires each to go red.

    python3 src/RimMandrake/Graffiti/selftest_graffiti_message_gates.py [--plant]

Exit 0 = every check green; 1 = a check red; 2 = a source file could not be read (UNMEASURED).
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "Utils"))  # the shared helpers stay in src/RimMandrake/Utils
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

from graffiti_src_read import strip_comments

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
SOURCE = os.path.join(REPO, "src", "RimMandrake", "Graffiti", "Source")
WINDOW = 9          # lines before a Tell call that must hold its gate (a site may name a wider one, as its 4th field)

# (file, a piece of the message text on the call's line or the line after, the gate that must stand before the call[, window]). A text that
# the source sends from two places is listed twice, in the order of the source.
SITES = [
    ("GraffitiSocial.cs", "string.Format(log, v.LabelShort, makerName)", r"MournedAloudToday\(|LoggedToday\("),
    ("GraffitiSocial.cs", "read the insult on your wall", r"!letterSent\)"),     # a remembered insult: each faction reads a mark once (NoteFactionRead)
    ("GraffitiSocial.cs", "read the insult on your wall", r"if \(delta == 0\) return false", 12),
    ("GraffitiSocial.cs", "Tell(painter.LabelShort + what", r"painter\.Faction == Faction\.OfPlayer"),
    ("GraffitiSocial.cs", "left their mark on your walls.", r"RaidMessageDue\(\)"),
    ("GraffitiSocial.cs", "'s spree painted over ", r"spreeOver\.Remove\("),
    ("GraffitiSocial.cs", " painted over \" + maker.LabelShort + \"'s work.\"", r"toldToday = by != null && LoggedToday\(.*\n(?:.*\n)*.*&& !toldToday\)"),
    ("GraffitiSocial.cs", "Tell(text, WallTarget(mark)", r"fitState\.told = true"),
    ("GraffitiSocial.cs", "Tell(blows", r"TryStartMentalState\(MentalStateDefOf\.SocialFighting"),
    ("GraffitiSocial.cs", " confronted \" + painter.LabelShort + \" about\" + where + \".\", about", r"Log\(by, painter, by\.LabelShort \+ \" confronted"),
    ("GraffitiCompulsiveClean.cs", "has calmed down after scrubbing", r"public override void PostEnd\(\)"),
    # 0.2 to 0.3: an order is told once because the same step takes the order away
    ("JobDriver_PaintGraffiti.cs", "No room left for a mark at a paint order", r"TryRemoveDesignation\(cell, "),
    ("JobDriver_PaintGraffiti.cs", "Tell(told, GraffitiSocial.WallTargetOf(struck)", r"CrossOutOrderActs\(", 20),
    ("MapComponent_GraffitiOrders.cs", "Tell(text, new LookTargets(first, map)", r"if \(text == null\) return"),
    # the end of a remembered insult, the switch-off charge, a lure's end: each on the one pass that changes the record
    ("RM_GraffitiDream.cs", "Tell(lastEase", r"mem\.goneSince < 0\)(?:.*\n)*.*mem\.goneSince = now;"),
    ("RM_GraffitiDream.cs", "Tell(lastOff", r"if \(charge > 0\)", 14),
    ("RM_GraffitiDream.cs", "painted over the bloody claim", r"internal static void PaintedOver\(", 30),
    ("RM_GraffitiDream.cs", "Tell(LastGone", r"internal static void BloodGone\("),
    ("RM_GraffitiDream.cs", "are making for the wall they marked", r"parms\.spawnCenter = edge;"),
]
# a one-time event whose message rests on what follows it: (file, the step that tells, the step that must come after it, lines between)
ENDS = [
    ("JobDriver_PaintGraffiti.cs", "if (told != null) GraffitiSocial.Tell(told", r"TryRemoveDesignation\(cell, ", 8),
    ("GraffitiSocial.cs", "RaiderLure.BloodGone(m);", r"m\.Destroy\(\);", 3),
    ("MapComponent_GraffitiOrders.cs", "map.designationManager.TryRemoveDesignation(cell, RMGraffitiDefOf.RM_PaintGraffitiHere);", r"TellWithdrawn\(", 5),
]
# the clocks of the periodic gates: (file, method, the comparison its body must hold)
CLOCKS = [
    ("GraffitiSocial.cs", "LoggedToday", r"now - at < GenDate\.TicksPerDay"),
    ("GraffitiSocial.cs", "MournedAloudToday", r"now - at < GenDate\.TicksPerDay"),
    ("GraffitiSocial.cs", "RaidMessageDue", r"now - lastRaidMessage < (\d+)"),
]
TELL = re.compile(r"(?<![\w.])(?:GraffitiSocial\.)?Tell\(")


def read_sources():
    project = os.path.join(SOURCE, "Graffiti.csproj")
    try:
        includes = [entry.attrib["Include"].replace("\\", "/") for entry in ET.parse(project).iterfind(".//Compile")]
        if not includes:
            raise ValueError("no Compile entries in " + project)
        out = {}
        for name in includes:
            with open(os.path.join(SOURCE, name), encoding="utf-8-sig") as fh:
                out[name] = strip_comments(fh.read())
        return out
    except (OSError, ValueError, ET.ParseError) as e:
        raise SystemExit("UNMEASURED: %s" % e) from e


def tell_calls(text):
    """[(line index, line)] of each call of Tell in this file (its declaration excluded)."""
    lines = text.splitlines()
    return [(i, ln) for i, ln in enumerate(lines) if TELL.search(ln) and "static void Tell(" not in ln]


def check(sources):
    """-> list of failures (empty = every message site holds its gate and every clock its window)."""
    fails, claimed = [], set()
    seen = {}
    for f, piece, gate, *wide in SITES:
        lines = sources[f].splitlines()
        hits = [i for i, _ in tell_calls(sources[f]) if piece in lines[i] or (i + 1 < len(lines) and piece in lines[i + 1])]
        want = sum(1 for s in SITES if s[:2] == (f, piece))
        if len(hits) != want:
            fails.append("%s: %d Tell call(s) carry %r, want exactly %d" % (f, len(hits), piece, want))
            continue
        nth = seen.get((f, piece), 0)
        seen[(f, piece)] = nth + 1
        i = hits[nth]
        claimed.add((f, i))
        before = "\n".join(lines[max(0, i - (wide[0] if wide else WINDOW)):i + 1])
        if not re.search(gate, before):
            fails.append("%s:%d: the message %r has lost its gate /%s/" % (f, i + 1, piece, gate))
    for f in sorted(sources):
        for i, ln in tell_calls(sources[f]):
            if (f, i) not in claimed:
                fails.append("%s:%d: a Tell call with no gate listed: %s" % (f, i + 1, ln.strip()[:120]))
    for f, step, after, span in ENDS:
        lines = sources[f].splitlines()
        at = [i for i, ln in enumerate(lines) if step in ln]
        if len(at) != 1 or not re.search(after, "\n".join(lines[at[0]:at[0] + span + 1])):
            fails.append("%s: %r is not followed by /%s/: the message could repeat" % (f, step, after))
    for f, method, clock in CLOCKS:
        m = re.search(r"\b%s\s*\([^)]*\)\s*\{(.*?)\n        \}" % re.escape(method), sources[f], re.S)
        if not m:
            fails.append("%s: no body of %s to read" % (f, method))
            continue
        c = re.search(clock, m.group(1))
        if not c:
            fails.append("%s: %s has lost its clock /%s/" % (f, method, clock))
        elif c.groups() and int(c.group(1)) < 2500:
            fails.append("%s: %s spaces its message %s ticks apart, under an in-game hour" % (f, method, c.group(1)))
    return fails


def plants(sources):
    """Planted copies, each of which the read must call red."""
    out = []
    s = dict(sources)
    s["GraffitiSocial.cs"] = s["GraffitiSocial.cs"].replace("&& MapComponent_GraffitiSocial.For(mark.Map)?.RaidMessageDue() == true", "", 1)
    out.append(("raid letter gate removed", s))
    s = dict(sources)
    s["GraffitiSocial.cs"] = s["GraffitiSocial.cs"].replace("now - lastRaidMessage < 5000", "now - lastRaidMessage < 50", 1)
    out.append(("raid spacing cut to 50 ticks", s))
    s = dict(sources)
    s["GraffitiSocial.cs"] = s["GraffitiSocial.cs"].replace("now - at < GenDate.TicksPerDay", "now - at < 0", 1)
    out.append(("per-day log window gone", s))
    s = dict(sources)
    s["GraffitiSocial.cs"] = s["GraffitiSocial.cs"].replace("            if (spree) NoteSpreeOver(by, maker);",
                                                            "            if (spree) NoteSpreeOver(by, maker);\n            Tell(\"spam\", null, null);", 1)
    out.append(("a new ungated message site", s))
    s = dict(sources)
    s["GraffitiSocial.cs"] = s["GraffitiSocial.cs"].replace("bool toldToday = by != null && LoggedToday(maker, by, RM_Reaction.WorkDestroyed);",
                                                            "bool toldToday = false;", 1).replace("&& !spree && !toldToday)", "&& !spree)", 1)
    out.append(("painted-over day gate removed", s))
    s = dict(sources)
    s["GraffitiSocial.cs"] = s["GraffitiSocial.cs"].replace("RaiderLure.BloodGone(m);\n                    m.SkipCleanNotice();\n                    m.Destroy();",
                                                            "RaiderLure.BloodGone(m);", 1)
    out.append(("a dried lure told and not ended", s))
    s = dict(sources)
    s["RM_GraffitiDream.cs"] = s["RM_GraffitiDream.cs"].replace("mem.goneSince = now;", "", 1)
    out.append(("the end of an insult never recorded", s))
    s = dict(sources)
    s["MapComponent_GraffitiOrders.cs"] = s["MapComponent_GraffitiOrders.cs"].replace(
        "map.designationManager.TryRemoveDesignation(cell, RMGraffitiDefOf.RM_PaintGraffitiHere);", "", 1)
    out.append(("a faceless order told and not removed", s))
    s = dict(sources)
    f = "RaidExitTagger.cs"
    if f in s:
        m = re.search(r"\bTryTagNear\([^;{}]*\)\s*\{", s[f])
        if m:
            s[f] = s[f][:m.end()] + '\n            GraffitiSocial.Tell("spam", null, null);' + s[f][m.end():]
    out.append(("an ungated message in another compiled file", s))
    return out


def main(argv):
    try:
        sources = read_sources()
    except SystemExit as e:
        print(e)
        return 2
    fails = check(sources)
    for f in fails:
        print("FAIL %s" % f)
    if "--plant" in argv:
        for name, s in plants(sources):
            if s == sources:
                print("FAIL plant %r did not apply: the source it plants into moved" % name)
                fails.append(name)
            elif not check(s):
                print("FAIL plant %r stayed green: the read cannot see it" % name)
                fails.append(name)
            else:
                print("ok   plant %r is red" % name)
    counters = os.path.join(HERE, "selftest_graffiti_message_counters.py")
    r = subprocess.run([sys.executable, counters], capture_output=True, text=True)
    print("counters (T_MSG_COUNTERS_RESET): rc %d %s" % (r.returncode, (r.stdout.strip().splitlines() or [""])[-1]))
    if r.returncode == 2:
        return 2
    if r.returncode != 0:
        fails.append("counters")
    print("PASS sc_message_counts: %d message sites gated, %d clocks read" % (len(SITES), len(CLOCKS)) if not fails
          else "FAIL sc_message_counts: %d" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
