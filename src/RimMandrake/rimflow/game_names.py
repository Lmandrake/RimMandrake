#!/usr/bin/env python3
"""game_names.py - the one map from a game's internal key to the name people and agents read and type.

The owner named the four games (card, 2026-11-22): ArchBig, ArchSmall, Steve1, Steve2; Steve3 followed the same pattern
(RIMMANDRAKE_ADD_STEVE3_AND_MEASURE_HELD_GAME_USE, 2026-12-13), then Steve4 (a trial, 2026-12-22). A new game is one line
in GAMES: every program that lists games reads it here (selftest_one_game_list.py). The internal keys do not change:
a game is a letter on its machine (`a` Steam's install, `b` its own install), a bridge key is `machine[.letter]`, a
control-store scope is `game:<letter>`. Every reader shows `show(...)`; every input goes through `letter(...)` or
`key(...)`, which take the new names in any letter case and the old keys as aliases, and refuse an unknown name by
name (never a default game).

    python3 src/RimMandrake/rimflow/game_names.py            the games, their keys and aliases

Page: design/specs/2026-11-22-game-names/boundary.md.
Tests: src/RimMandrake/rimflow/selftest_game_names.py.
"""
import os
import re
import socket
import sys

# (display name, bridge key, machine, letter). The one source: nothing else spells a game's name.
GAMES = (
    ("ArchBig", "archmagi", "archmagi", "a"),            # Steam's install on Archmagi: the full mod list, his looks
    ("ArchSmall", "archmagi.b", "archmagi", "b"),        # its own install on Archmagi (instances/b/game): tier lists
    ("Steve1", "stevedesktop", "stevedesktop", "a"),     # SteveDesktop's first game (its test lane)
    ("Steve2", "stevedesktop.b", "stevedesktop", "b"),   # SteveDesktop's second game
    ("Steve3", "stevedesktop.c", "stevedesktop", "c"),   # SteveDesktop's third game (instances/c/game)
    ("Steve4", "stevedesktop.d", "stevedesktop", "d"),   # the fourth game, a trial since 2026-12-22 (instances/d/game)
)
# The headless games: RimWorld 1.7 started with the engine's own switch -Headless, so no window, no graphics device and no
# picture; state, numbers, saves and the log work. They are apart from GAMES: a caller that asks for any game, or that
# lists the games, may need a picture and never gets one of these. A caller names one (SteveH1) to take it.
# Page: design/specs/2026-12-23-more-test-games/boundary.md.
HEADLESS = (
    ("SteveH1", "stevedesktop.h", "stevedesktop", "h"),  # instances/h/game, bridge port 5181
    ("SteveH2", "stevedesktop.i", "stevedesktop", "i"),  # instances/i/game, bridge port 5182
    ("NomadH1", "archmagi.j", "archmagi", "j"),          # instances/j on Archmagi, bridge port 5183; it runs on Nomad
    ("NomadH2", "archmagi.k", "archmagi", "k"),          # instances/k, port 5184, and so on: one letter and one port each
    ("NomadH3", "archmagi.l", "archmagi", "l"),
    ("NomadH4", "archmagi.m", "archmagi", "m"),
    ("NomadH5", "archmagi.n", "archmagi", "n"),
    ("NomadH6", "archmagi.o", "archmagi", "o"),          # the last: a seventh slowed the others (NOMAD_TRIAL.md, 2026-12-24)
)
# The machine that runs a game's process, for a game whose lock, log, mods and saves are on the machine of its row. Nomad is
# the user's work laptop: it sleeps and travels, so a reading of such a game can end as "could not look".
# Page: design/specs/2026-12-23-more-test-games/nomad_boundary.md.
RUNS_ON = {n: "Nomad" for n, _k, _m, _l in HEADLESS if n.startswith("Nomad")}
ALL = GAMES + HEADLESS                  # every game a name can reach; the lists below stay GAMES
MACHINES = ("archmagi", "stevedesktop")
# Machine key -> (the name a person reads, the name that records, settings and switches store). The user named the
# machines (2026-12-22; ~/dev/MandrakePrivateData/lodestar/machines.md §Fleet names). The stored name of Guardian is its old name,
# SteveDesktop: programs compare it. Print show_machine(...); read an input with machine_id(...) or machine_key(...).
MACHINE_NAMES = {"archmagi": ("Archmagi", "Archmagi"), "stevedesktop": ("Guardian", "SteveDesktop")}
DEFAULT_MACHINE = "archmagi"            # absent means Archmagi, as model.DEFAULT_BRIDGE_HOST


class GameNameError(ValueError):
    """A name that is no game. str() names what was typed and the names that are known."""


def keys_on(mach):
    """-> the bridge keys of machine `mach`'s games, in order ('stevedesktop', 'stevedesktop.b', 'stevedesktop.c')."""
    return tuple(k for _n, k, m, _l in GAMES if m == mach)


def letters_on(mach):
    """-> the letters of machine `mach`'s games, in order ('a', 'b', 'c' on stevedesktop): the registry's own list."""
    return tuple(l for _n, _k, m, l in GAMES if m == mach)


def names_on(mach):
    """-> the names of machine `mach`'s games, in order ('Steve1', 'Steve2', ... on stevedesktop)."""
    return tuple(n for n, _k, m, _l in GAMES if m == mach)


# The test lane's runner clone of each Guardian game, relative to the home folder: Steve1 and Steve2 on ~/rm, every later
# game on ~/rmbig, the second NVMe disk (~/rm filled to 0 bytes on 2026-12-13 with a third runner clone on it).
def lane_clone(letter):
    """-> 'rm/runner' for a, 'rm/runner_b' for b, 'rmbig/runner_<letter>' for each later game of Guardian."""
    return {"a": "rm/runner", "b": "rm/runner_b"}.get(letter) or "rmbig/runner_" + letter


def machine_key(text):
    """-> the key of a machine ('stevedesktop') for its name, its old name or its key in any letter case, else None."""
    t = str(text or "").strip().lower()
    return next((k for k, names in MACHINE_NAMES.items() if t == k or t in (n.lower() for n in names)), None)


def machine_id(text):
    """-> the stored name of a machine ('Guardian', 'stevedesktop' -> 'SteveDesktop'); any other text unchanged, so the
    tool that asked refuses it by name. The argparse type of an option that takes a machine."""
    k = machine_key(text)
    return MACHINE_NAMES[k][1] if k else text


def show_machine(text):
    """-> the name a person reads ('SteveDesktop', 'stevedesktop' -> 'Guardian'); any other text unchanged."""
    k = machine_key(text)
    return MACHINE_NAMES[k][0] if k else text


def known():
    return ", ".join(n for n, _k, _m, _l in ALL)


def is_headless(g, mach=None):
    """True when letter `g` on machine `mach` (default: this one), or the name or key `g`, is a headless game."""
    return show(g, mach) in [n for n, _k, _m, _l in HEADLESS]


def headless_on(mach):
    """-> the letters of machine `mach`'s headless games, in order ('h', 'i' on stevedesktop; 'j', 'k', ... on archmagi)."""
    return tuple(l for _n, _k, m, l in HEADLESS if m == mach)


def runs_on(g, mach=None):
    """-> the machine that runs game `g` (a name, a key, or a letter on `mach`) when it is not the machine of its lock, else
    None: NomadH1 -> 'Nomad'."""
    return RUNS_ON.get(show(g, mach))


def machine(m=None):
    """-> the machine a letter belongs to: `m`, else RM_HOST, else this host's name; a host that is not a game machine
    (a Mac, a test box) is Archmagi, the default host, as everywhere else in rimflow."""
    return machine_key(m or os.environ.get("RM_HOST") or socket.gethostname()) or DEFAULT_MACHINE


def _norm_key(text):
    k = str(text).strip().lower()
    mach, dot, inst = k.partition(".")
    mach = machine_key(mach) or mach
    if mach in MACHINES and dot and inst == "a":
        return mach                    # machine.a is the machine's first game, the same lock as no suffix
    return mach + dot + inst


def name_key(text):
    """-> the bridge key of a game NAME (any case), or None when `text` is not one of the four names. Old keys are not
    read here: their own parser (model.bridge_host_key) keeps its one rule for them."""
    t = str(text or "").strip().lower()
    for n, k, _m, _l in ALL:
        if t == n.lower():
            return k
    return None


def key(text):
    """-> the bridge key ('archmagi.b') for a name or old key, optionally prefixed with 'game:' (any case).
    None or '' -> None (the caller's default). An unknown name raises GameNameError naming it."""
    if text is None or not str(text).strip():
        return None
    t = str(text).strip()
    if t.lower().startswith("game:"):
        t = t[5:].strip()
    for n, k, _m, _l in ALL:
        if t.lower() == n.lower():
            return k
    k = _norm_key(t)
    mach, dot, inst = k.partition(".")
    if mach in MACHINES and (not dot or re.fullmatch("[a-z]", inst)):
        return k
    raise GameNameError("no game %r (games: %s; the old keys archmagi, archmagi.b, stevedesktop, stevedesktop.b "
                        "still work)" % (text, known()))


def letter(text, mach=None):
    """-> the letter of a game on machine `mach` (default: this one) for a new name (any case), a letter, a bridge
    key, or `game:<x>`. A game of another machine, or an unknown name, raises GameNameError naming it."""
    if text is None:
        raise GameNameError("no game named (games: %s)" % known())
    t = str(text).strip()
    if t.lower().startswith("game:"):
        t = t[5:].strip()
    if re.fullmatch("[a-zA-Z]", t):
        return t.lower()
    here = machine(mach)
    try:
        k = key(t)
    except GameNameError:
        raise GameNameError("no game %r (games: %s; the letters a and b still work)" % (text, known()))
    if k is None:
        raise GameNameError("no game named (games: %s)" % known())
    m, _dot, inst = k.partition(".")
    if m != here:
        raise GameNameError("%s is a game on %s, not on this machine (%s, whose games are %s)" % (
            show_key(k), show_machine(m), show_machine(here), ", ".join(show(x, here) for x in letters_on(here))))
    return inst or "a"


def elsewhere(text, mach=None):
    """-> (machine, letter) when `text` names a game of another machine than `mach` (default: this one): 'Steve2' or
    'stevedesktop.b' -> ('stevedesktop', 'b') on Archmagi. None for this machine's game, for a bare letter (a letter is
    always this machine's) and for a name that is no game (its own reader refuses it by name)."""
    t = str(text or "").strip()
    if t.lower().startswith("game:"):
        t = t[5:].strip()
    if not t or re.fullmatch("[a-zA-Z]", t):
        return None
    try:
        k = key(t)
    except GameNameError:
        return None
    if k is None:
        return None
    m, _dot, inst = k.partition(".")
    return None if m == machine(mach) else (m, inst or "a")


def game_id(text, mach=None):
    """-> the id a reader keeps for a game: its letter on this machine ('b'), else the bridge key of another machine's
    game ('stevedesktop', 'stevedesktop.b'). Raises GameNameError for a name that is no game."""
    far = elsewhere(text, mach)
    if far:
        return far[0] if far[1] == "a" else "%s.%s" % far
    return letter(text, mach)


def show_key(k):
    """-> the name of bridge key `k` ('archmagi.b' -> 'ArchSmall'); None -> ArchBig (the default host). A key the
    owner has not named (a third game) reads as itself, never as another game's name."""
    k = _norm_key(k or DEFAULT_MACHINE)
    for n, kk, _m, _l in ALL:
        if k == kk:
            return n
    return k


def show(g, mach=None):
    """-> the name of game letter `g` on machine `mach` (default: this one): 'b' -> 'ArchSmall' on Archmagi. None or
    '' is the machine's first game. A name or key is shown as its game; anything else reads as itself."""
    t = str(g or "a").strip()
    if t.lower().startswith("game:"):
        t = t[5:].strip()
    if re.fullmatch("[a-zA-Z]", t):
        return show_key("%s.%s" % (machine(mach), t.lower()))
    try:
        return show_key(key(t))
    except GameNameError:
        return t


def show_scope(scope):
    """'game:b' -> 'game:ArchSmall'; any other scope is returned as it is."""
    s = str(scope or "")
    return "game:" + show(s[5:]) if s.startswith("game:") else s


# "game a", "Game b's", "game:a" in a message our own code formatted -> the game's name. Not "game a run" / "game a live
# run" (English: "the first game a run may take"), which name no game.
_LETTER_TEXT = re.compile(r"\b([Gg])ame(:| )([%s])\b(?! (?:live )?run\b)" % "".join(sorted({g[3] for g in ALL})))


def name_text(text, mach=None):
    """-> `text` with each game letter our messages print ("game a", "game b's", "game:b") replaced by the game's name
    on machine `mach` (default: this one). For a message built from many format strings (launch, stop, the tick's
    reasons); a reader that formats one line calls show() instead."""
    if not text:
        return text

    def sub(m):
        return ("game:" if m.group(2) == ":" else "") + show(m.group(3), mach)
    return _LETTER_TEXT.sub(sub, str(text))


def main(argv=None):
    for n, k, m, l in GAMES:
        print("%-10s  bridge key %-15s  letter %s on %s" % (n, k, l, m))
    for n, k, m, l in HEADLESS:
        print("%-10s  bridge key %-15s  letter %s on %s  (headless: no pictures%s)" % (
            n, k, l, m, "; runs on " + RUNS_ON[n] if n in RUNS_ON else ""))
    print("(type any of these names, any letter case; the old keys and letters still work)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
