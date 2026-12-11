#!/usr/bin/env python3
"""T_MSG_COUNTERS_RESET: Graffiti's message counters start at zero in every game (item
RIMMANDRAKE_RESET_GRAFFITI_MESSAGE_COUNTERS_EACH_GAME; bundle step 3 of Graffiti 0.1.0).

`GraffitiSocial.messagesSent` and `messagesKept` are static: the process keeps them from game to game, so a scene's message
count carried an earlier game's messages. A source read of the shipped C# (no game): PASS when GraffitiSocial has a reset
that zeroes messagesSent and clears messagesKept, and a GameComponent calls it both in StartedNewGame and in LoadedGame.
The planted faults (--plant): the reset leaves messagesSent; the reset is not called at a load; it is not called at a new
game. Each must read FAIL. Exit 0 PASS, 1 FAIL, 2 could not read."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "Utils"))  # the shared helpers stay in src/RimMandrake/Utils
import os
import re
import sys

from graffiti_src_read import strip_comments

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SRC = os.path.join(ROOT, "src", "RimMandrake", "Graffiti", "Source")


def body(text, header_re):
    """-> the brace-balanced body after the first match of header_re, or None."""
    m = re.search(header_re, text)
    if not m:
        return None
    i = text.find("{", m.end())
    depth, j = 0, i
    while j < len(text):
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        if depth == 0:
            return text[i:j + 1]
        j += 1
    return None


def judge(social, comps):
    social = strip_comments(social)
    comps = [strip_comments(c) for c in comps]
    why = []
    reset = None
    for name in re.findall(r"internal static void (\w*Reset\w*)\s*\(", social):
        b = body(social, r"internal static void %s\s*\(" % re.escape(name)) or ""
        if re.search(r"messagesSent\s*=\s*0\s*;", b) and re.search(r"messagesKept\s*\.\s*Clear\s*\(\s*\)", b):
            reset = name
    if not reset:
        return ["no GraffitiSocial reset zeroes messagesSent and clears messagesKept"]
    call = re.compile(r"GraffitiSocial\s*\.\s*%s\s*\(" % re.escape(reset))
    for hook in ("StartedNewGame", "LoadedGame"):
        if not any(call.search(body(c, r"public override void %s\s*\(" % hook) or "") for c in comps):
            why.append("GraffitiSocial.%s is not called in a GameComponent's %s" % (reset, hook))
    return why


PLANTS = {
    "reset_keeps_messages": lambda s, c: (re.sub(r"(messagesKept\s*\.\s*Clear\s*\(\s*\)\s*;)", r"/* \1 */", s, count=1), c),
    "reset_keeps_count": lambda s, c: (re.sub(r"messagesSent\s*=\s*0\s*;", "", s, count=1), c),
    "not_at_load": lambda s, c: (s, [re.sub(r"(override void LoadedGame\s*\(\)\s*\{[^}]*?)GraffitiSocial\.\w*Reset\w*\(\);", r"\1", x, flags=re.S) for x in c]),
    "not_at_new_game": lambda s, c: (s, [re.sub(r"(override void StartedNewGame\s*\(\)\s*\{[^}]*?)GraffitiSocial\.\w*Reset\w*\(\);", r"\1", x, flags=re.S) for x in c]),
}


def main(argv):
    try:
        social = open(os.path.join(SRC, "GraffitiSocial.cs"), encoding="utf-8").read()
        comps = [open(os.path.join(SRC, f), encoding="utf-8").read() for f in sorted(os.listdir(SRC)) if f.endswith(".cs")]
    except OSError as e:
        print("UNMEASURED: %s" % e)
        return 2
    comps = [c for c in comps if re.search(r":\s*GameComponent\b", c)]
    if "--plant" in argv:
        bad = []
        for name, plant in PLANTS.items():
            s, c = plant(social, comps)
            if not judge(s, c):
                bad.append(name)
        print("planted faults caught %d of %d%s" % (len(PLANTS) - len(bad), len(PLANTS), "; MISSED %s" % bad if bad else ""))
        return 1 if bad else 0
    why = judge(social, comps)
    if why:
        print("T_MSG_COUNTERS_RESET: FAIL (%s)" % "; ".join(why))
        return 1
    print("T_MSG_COUNTERS_RESET: PASS (the message counters are reset at a new game and at a load)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
