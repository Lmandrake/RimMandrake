#!/usr/bin/env python3
"""install_wt_seat_profiles.py — give each seat its own Windows Terminal profile.

WHY THIS EXISTS RATHER THAN AN ESCAPE SEQUENCE
==============================================
`set_agent_window.sh` emits OSC 10/12 to tint the foreground. **Measured
2026-08-13: Windows Terminal ignores it** — the owner ran `--preview` and all
five lines rendered in the default colour. The escape is kept for other
terminals; it does nothing here.

Two things escapes could never do anyway:

  * **Font.** There is no way to READ the current font. A terminal's reply to a
    query goes to Claude Code's stdin, not to a script's, so "match this window"
    is unavailable by construction. `OSC 50` is also an xterm extension Windows
    Terminal does not implement.
  * **Tab colour.** The tab strip is what the owner actually scans with four
    seats open, and no escape sequence addresses it.

Profiles do all of it, before the shell even starts.

WHAT IT WRITES
==============
One profile per window — `CONDUCTOR` (seat BENCH), the non-seat Claude
windows `HESTIA`, `EMERGENCY` and `MESSENGER`, and the two non-Claude tiles `Artist` (artpipe
daemon) and `Server` (the standalone Remote Control server) — each with

  * a colour scheme cloned from Campbell with the seat's foreground,
  * `tabColor`, so the tab strip is colour-coded,
  * a `commandline` that opens WSL in the repo, exports `AGENT_SEAT` and execs
    Claude Code — so **opening the tab is the whole startup**, nothing typed,
  * `suppressApplicationTitle` + `tabTitle`, so the tab keeps the seat name,
  * a fixed `guid`, derived from the seat name, so re-running UPDATES the
    profile instead of adding a duplicate.

WHY THE TAB USED TO SAY `wsl.exe`
=================================
`wsl.exe` sets its own window title, and Windows Terminal lets an application
win while `suppressApplicationTitle` is false — so the profile `name` was
overwritten within a second of the tab opening. `true` pins it; `tabTitle` is
set as well so the tab carries the seat name even if a future default overrides
`name`.

WHY THE COMMANDLINE LAUNCHES CLAUDE DIRECTLY
============================================
It used to run `set_agent_window.sh <SEAT>` in a bare shell, *before* Claude
Code existed. `CLAUDE_CODE_SESSION_ID` is unset there, so the script recorded no
role: the conversation was never named, the identity file never injected, and
peers could not address the seat. Only the window title worked — and that was
then lost to `wsl.exe` anyway.

Now the tab exports `AGENT_SEAT` and execs Claude Code. The SessionStart hook
(`.claude/hooks/set_session_title.py`) reads that variable, records the role
itself, and everything downstream follows. `set_agent_window.sh` remains the
manual path for a window opened without a profile, or a seat changing role.

Font is deliberately left inherited: the owner's `profiles.defaults` is empty,
so every window already shares one font, and pinning a face here would be the
first thing to go stale if they ever change it.

USAGE
=====
    python3 src/RimMandrake/Utils/install_wt_seat_profiles.py            # show the diff, write nothing
    python3 src/RimMandrake/Utils/install_wt_seat_profiles.py --apply    # back up, then write
    python3 src/RimMandrake/Utils/install_wt_seat_profiles.py --only BENCH,ARTIST --apply   # touch only those tiles

A live profile can drift from this file (2026-10-28: the live Artist tile had no `cd` and a D:\\ startingDirectory),
and a bare --apply rewrites every tile to match. Use --only to change just the tiles you mean to.

A SINGLE rolling backup (`settings.json.bak`) is written before any change and
overwritten each run. A malformed settings.json makes Windows Terminal fall back
to defaults silently, so that one file is the whole recovery path.
"""
import sys as _rm_sys, pathlib as _rm_pl  # noqa: E401
_rm_sys.path.insert(0, str(_rm_pl.Path(__file__).resolve().parents[3] / "src" / "RimMandrake" / "Utils"))
from rmpaths import rm_path, rm_str, rm_win  # noqa: E402,F401  (data root: rmpaths.py)
_rm_sys.path.append(str(_rm_pl.Path(__file__).resolve().parents[3] / "src" / "RimMandrake" / "rimflow"))
from settings_source import settings_path  # noqa: E402
import effort as EF  # noqa: E402  the one effort table (RIMMANDRAKE_PASS_EFFORT_ON_EVERY_LAUNCH_STEVEDESKTOP_RAN_MEDIUM)
import argparse
import glob
import json
import os
import re
import shutil
import sys
import uuid

SETTINGS = ("/mnt/c/Users/Mandrake/AppData/Local/Packages/"
            "Microsoft.WindowsTerminal_8wekyb3d8bbwe/LocalState/settings.json")

# 🔴 EACH SEAT RUNS IN ITS OWN ext4 CLONE since 2026-10-02 (GIT_WORKFLOW_MIGRATION_1,
# design/RimMandrake/git_workflow_plan_2026-10-01.md §2.1) — never the D:\ tree, which
# becomes a writer-less exported mirror. A seat launches the claude_bounded.sh in ITS
# OWN clone. Non-seat Claude tiles (SERVER, HESTIA, EMERGENCY) use BENCH's clone's copy,
# a path that keeps existing; the Windows spelling is only WT's startingDirectory (the
# `cd` inside the commandline is what actually sets the cwd).
SEAT_CLONES = {
    "BENCH":   ("/home/mandrake/rm/bench",   r"\\wsl.localhost\Ubuntu\home\mandrake\rm\bench"),
}
BOUNDED = "{home}/src/RimMandrake/Utils/claude_bounded.sh"
SHARED_BOUNDED = BOUNDED.format(home=SEAT_CLONES["BENCH"][0])
# The artpipe daemon runs BENCH's clone's code; its queue state lives outside git, under the data root's artpipe
# folder (Phase 5, design/RimMandrake/git_migration_phase5_artpipe_2026-10-02.md).
# It writes nothing into the clone, so sharing BENCH's tree dirties nothing.
ARTIST_HOME = SEAT_CLONES["BENCH"]
DISTRO = "Ubuntu"

# How the owner launches Claude Code. There is no `claude` alias in ~/.zshrc —
# checked — so this is the bare binary plus the flag they always pass. Change it
# HERE if the launch line ever changes; four profiles read it.
#
# ⭐ `--name` IS WHAT MAKES A SEAT ADDRESSABLE. It is not decoration and it is not
# a duplicate of `tabTitle`. Measured 2026-08-13, three live seats at once: the
# SessionStart hook's `sessionTitle` sets the CONVERSATION title only, and the
# name peers address with `SendMessage` is a DIFFERENT field —
# `~/.claude/sessions/<pid>.json` `name`, which stayed `rimworld-1b` /
# `rimworld-64` / `rimworld-b8` with `nameSource: "derived"` while all three role
# files read `AGENT <retired seat>` / `AGENT <retired seat>` / `AGENT <retired seat>` correctly.
# In the 2.1.231 binary the hook path reaches `saveCustomTitle(title, "hook")`
# and never the pid-file writer; only `--name`, `/rename` and the agent-name
# setter reach it. So the flag is the ONLY zero-typing route to an addressable
# seat. Do not drop it to shorten the line.
#
# Single quotes, deliberately: this is interpolated into `bash -lc "…"` inside a
# JSON string, so a double-quoted argument would terminate the command early.
#
# 🔴 LAUNCHED THROUGH claude_bounded.sh, NOT bare `claude` — 2026-08-14.
# Bare `claude` under `wsl.exe -- bash -lc` lands every seat in ONE shared,
# unbounded cgroup (`/init.scope`, `memory.max=max`). On 2026-08-14 one seat
# reached 27.4 GB of the VM's 31.7 GB and the kernel logged
# `constraint=CONSTRAINT_NONE, global_oom` — a whole-VM kill, which takes init
# and therefore ALL FOUR SEATS. Twice in one day. The wrapper puts each seat in
# its own `systemd-run --user --scope` with MemoryMax/MemorySwapMax, which turns
# that into `constraint=CONSTRAINT_MEMCG`: the offending seat dies alone and the
# other three never notice. Full evidence: observed/2026-08-14_wsl_oom.md.
# Arguments pass through untouched, so `--name` still does its job below.
#
# 🔴 `--remote-control` ON EVERY CLAUDE INSTANCE — owner, 2026-09-19: the fleet was
# "regularly experiencing sudden disconnects from the rc server", so each session
# now enables Remote Control itself instead of relying on one shared server. The
# flag takes an OPTIONAL name (`--remote-control [name]`), so it is given the label
# explicitly — a bare `--remote-control` followed by another token could swallow
# it as the name. The standalone server is the separate SERVER tile below.
# {effort} is the tile's own level from the one effort table (rimflow/effort.py, seat_effort below): the Conductor's
# Fable window low, the Messenger low (a named window), an Opus tile high (owner 2026-12-03 1:57 PM PST).
LAUNCH = ("{script} "
          "--dangerously-skip-permissions --name '{label}' --model {model} --effort {effort} "
          "--remote-control '{label}'")

# 🔴 THE TWO SEATS LAUNCH WITH A FIRST PROMPT — owner, 2026-10-28 14:13 PDT: "Why did we not start up bench or
# foundry upon wake? The agents reappered but static. ... Then let's fix the wake ritual to start the agent."
# Every launch of these tiles (cold boot via the Start Agent Fleet shortcut, `claude-account use` -> launch_fleet.ps1
# after an account switch, seat_loop.sh's first launch) used to open an idle window that waited for someone to type
# "wake". The prompt rides AFTER LAUNCH, as Claude Code's positional `[prompt]` (`Usage: claude [options] [command]
# [prompt]`); `--remote-control` is given its label explicitly, so the prompt is not swallowed as the name — measured
# 2026-10-28 on 2.1.308 in a pty (`--remote-control 'WAKEPROBE' '<prompt>'` -> "/rc connecting…" AND the prompt ran
# as the first turn; /mnt/d/ClaudeWork/rimmandrake/wake_fix/probe_pty.txt). LAUNCH itself stays prompt-less:
# seat_restart.relaunch_argv and the dispatcher's recover argv are compared against it by their selftests.
# The text sits single-quoted inside `bash -lc "…"` inside a JSON string, so it may use only [A-Za-z0-9 .,:/_-]
# (selftest_install_wt_seat_profiles.py enforces it). It opens with the word "wake".
# HESTIA, EMERGENCY, SERVER and ARTIST get none: they are not seats of this project's queue.
WAKE_PROMPT = {
    # The BENCH tile wakes as the Conductor (seat KEY BENCH; the tile, the session name and the prompt say CONDUCTOR).
    # The fresh window reads the wake once, answers a message of his that has no answer, else writes one line and ends
    # the turn. It orders no status report (the owner's card of 2026-12-04, item
    # RIMMANDRAKE_REWRITE_CONDUCTOR_IDENTITY_AND_SPLIT_ROLE_FILE_INTO_CARDS). seat_restart.RESTART_PROMPT_RE reads this
    # text as a machine prompt, never as his words.
    "BENCH": ("wake. Fresh CONDUCTOR window from a fleet launch, boot or account switch: nobody typed this. Run python3 "
              "src/RimMandrake/rimflow/seat_restart.py wake --seat CONDUCTOR once and read what it prints. If it shows "
              "a message of the owner with no answer, answer that message first. Next, act on any Conductor log lines "
              "it prints. If it shows none of either, write one line and end the turn. Write no status report."),
}
# With seat_restart on, seat_loop.sh's FIRST launch follows the fresh-window ritual (FOUNDRY.md, "A fresh window per
# ticket"): the wake read, then end the turn so the Stop hook arms the doorbell and the Dispatcher hands the ticket.
# Relaunches after a restart carry seat_restart.PROMPT instead; this is only the tile's first launch.
RESTART_WAKE_PROMPT = ("wake. Fresh AGENT {seat} window from a fleet launch, boot or account switch: nobody typed "
                       "this. seat_restart is on: run python3 src/RimMandrake/rimflow/seat_restart.py wake --seat "
                       "{seat}, then python3 src/RimMandrake/rimflow/cli.py seat ready, read what they print, then "
                       "end your turn: the Dispatcher hands you your next ticket through the doorbell.")
# Seats that keep WAKE_PROMPT under seat_loop.sh: no doorbell, so nothing to arm (the Conductor waits for the owner).
OWN_WAKE = ("BENCH",)

# The standalone Remote Control server (owner, 2026-09-19: "launched each time
# independent of any one seat"). `claude remote-control` is a SUBCOMMAND, not a
# session: it sits in the repo and spawns sessions on demand from claude.ai/code
# or the phone, so it outlives any seat's disconnect. Through claude_bounded.sh
# like everything else — its spawned sessions inherit the scope, hence the higher
# MEM_MAX. `--permission-mode bypassPermissions` matches the seats' launch line.
SERVER_CMD = ("MEM_MAX=16G " + SHARED_BOUNDED + " "
              "remote-control --name '{label}' --permission-mode bypassPermissions")

# Hue-distinct and legible on Campbell's near-black background.
# Redesign #4 (2026-08-27): two windows. BENCH keeps BUILD's green, FOUNDRY keeps
# REP's amber — the owner's choice, so the colours he knows survive the rename.
#
# The model is per-seat and rides the commandline (owner, 2026-08-28: "Do it").
# Per Agent_Policy.md's ladder (owner, 2026-11-12/13): BENCH, the Conductor's window, runs Fable 5.2 (the field holds the
# tier; seat_model turns it into its id through role_launch.launch_model, read from the environment: the alias `fable`
# launched 5.1 on CLI 2.1.311, measured 2026-11-13;
# it orchestrates and backgrounds work to Opus/Sonnet subagents); the other Claude tiles keep their own rung. The `--model` FLAG outranks every settings
# file including a /model saved default, which is the point: opening the tab is
# the whole startup, and a seat never inherits whatever model the last session
# left behind. In-session /model still switches live when an item needs more.
#
# ⭐ THE FOURTH FIELD IS A HOME OVERRIDE, and `None` means "a RimWorld seat".
# HESTIA (owner, 2026-09-02) is a window in this fleet's tab strip but NOT a seat
# of this project — her work is the separate Hestia project — so she gets the same
# launch mechanics and a different working directory, and `AGENT_SEAT` is NOT
# exported for her. That variable is what makes `.claude/hooks/set_session_title.py`
# inject `infrastructure/agents/<SEAT>.md` and hand a window this project's identity;
# exporting it for a window that is not a seat here would tell her she is one.
#
# ⭐ THE FIFTH FIELD IS A COMMANDLINE OVERRIDE, and a non-None value marks a tile
# that is NOT a Claude seat: bare capitalised name, no AGENT_SEAT export, no
# LAUNCH. `{label}` is interpolated. The model field is ignored for those.
SEATS = {
    "BENCH":   ("#7BC96F", "fable", "green — with the owner, permanent bench", None, None),
    # ⭐ ARTIST IS NOT A CLAUDE SEAT. The override routes build() to the daemon
    # commandline: the tile is the artpipe daemon's live console
    # (ART_PIPELINE_DAEMON_1: "dumb local Python daemon, no LLM"), so it gets no
    # AGENT prefix, no AGENT_SEAT export, no claude launch. On 2026-09-09 this
    # window was briefly converted into a Claude seat on a mistaken premise and
    # reverted the same day — the daemon console IS the design, don't "fix" it.
    "ARTIST":  ("#B48EFF", None, "purple — the artpipe daemon's console, NOT a Claude seat", ARTIST_HOME,
                # The daemon itself is the systemd user service rm-artpiped.service (2026-10-02,
                # git_migration_freeze_2026-10-02.md); the tile only follows its journal, so
                # opening it can never start a second daemon.
                "journalctl --user -fu rm-artpiped"),
    # ⭐ SERVER IS NOT A CLAUDE SEAT EITHER — it is the standalone Remote Control
    # server (owner, 2026-09-19), white so it reads as infrastructure in the tab
    # strip, not as a voice. It spawns sessions on demand; it never holds a role.
    "SERVER":  ("#FFFFFF", None, "white — the standalone `claude remote-control` server, NOT a seat",
                SEAT_CLONES["BENCH"], SERVER_CMD),
    "HESTIA":  ("#FFC83D", "opus", "gold-amber — the Hestia project, not a seat here",
                ("/mnt/d/Luke/dev/Hestia", r"D:\Luke\dev\Hestia"), None),
    # EMERGENCY was a hand-made profile (guid in STALE_GUIDS) until 2026-09-19, when
    # the `--remote-control` change had to reach it too; folded in like Artist was.
    # A Claude window over the whole dev tree, not a seat of this project — same
    # non-seat mechanics as HESTIA (no AGENT_SEAT), just a different home.
    "EMERGENCY": ("#FF4444", "opus", "red — the floating emergency window, not a seat here",
                  ("/mnt/d/Luke/dev", r"D:\Luke\dev"), None),
    # MESSENGER (RIMMANDRAKE_BUILD_OWNER_MESSAGE_DOOR_CONDUCTOR_BUSY_OR_OVER_CONTEXT, 2026-12-03): the owner's small Sonnet
    # window for status questions, the owner door and his urgent stops; not a seat (no AGENT_SEAT). Its home is outside
    # the repo, so the project's CLAUDE.md is not loaded and a fresh window stays small; messenger_loop.sh writes the
    # home (the role and its two hooks) and restarts the window at its context line. Role: rimflow/roles/messenger.md.
    "MESSENGER": ("#5FD7FF", "sonnet", "cyan — the owner's messenger: status, the door, his stops; NOT a seat",
                  (rm_str("messenger"), rm_win("messenger")), None),
    # HANSOLO (owner, 2026-12-16): the console of the HanSolo experiment, a separate repo (git@github.com:Lmandrake/HanSolo,
    # cloned at /home/mandrake/hansolo). Not a seat (no AGENT_SEAT): its home is HanSolo's console/ folder, whose
    # CLAUDE.md makes it a reporter of the solo run, not a builder. It opens over MESSENGER's tile (his card answer).
    # Since 2026-12-16 ~11 PM (owner: "Start it as the pink Hansolo terminal ok?") the tile runs the solo agent itself, live:
    # hansolo_tile.sh -> window_loop.sh launches an interactive claude that restarts itself fresh on its own goodbye.
    # A commandline override (like ARTIST/SERVER), so this installer adds no claude launch of its own.
    "HANSOLO": ("#FF79C6", None, "pink-magenta — the HanSolo solo agent, live (window_loop.sh); NOT a seat here",
                ("/home/mandrake/hansolo", r"\\wsl.localhost\Ubuntu\home\mandrake\hansolo"),
                "/home/mandrake/hansolo/harness/hansolo_tile.sh"),
}
# Tiles whose launch runs inside their own loop script (it writes the home and restarts the window), from BENCH's clone.
LOOP_TILES = {"MESSENGER": SEAT_CLONES["BENCH"][0] + "/src/RimMandrake/Utils/messenger_loop.sh"}

# Profiles of retired seats (the four-seat fleet, then FOUNDRY), removed on --apply.
import model as _rm_model  # noqa: E402  model.RETIRED_SEATS is the one copy of the retired seat names (FOUNDRY)
RETIRED = ("DECIDE", "BUILD", "CHECK", "REP") + tuple(_rm_model.RETIRED_SEATS)   # retired seat: owner by card 2026-11-02

# Hand-made drafts replaced by installer-owned profiles. Matched by their literal
# guids — they predate seat_guid() so the derived form cannot find them — and
# removed on --apply exactly like RETIRED. The 2026-09-09 hand-made 'Artist'
# draft and the 'EMERGENCY' draft (folded 2026-09-19) live on as installer-owned
# entries above, with stable derived guids.
STALE_GUIDS = ("{95f50bf2-5cff-4e02-866c-a04b142b4b17}",    # 'Artist', hand-made
               "{ea3b103e-8f3d-5f0c-8b6a-7f866d2c79b4}")    # 'EMERGENCY', hand-made

# Campbell, Windows Terminal's default scheme. Only `foreground` and
# `cursorColor` differ per seat; everything else is left identical so ordinary
# ANSI output looks exactly as it does now.
CAMPBELL = {
    "background": "#0C0C0C", "black": "#0C0C0C", "blue": "#0037DA",
    "brightBlack": "#767676", "brightBlue": "#3B78FF", "brightCyan": "#61D6D6",
    "brightGreen": "#16C60C", "brightPurple": "#B4009E", "brightRed": "#E74856",
    "brightWhite": "#F2F2F2", "brightYellow": "#F9F1A5", "cyan": "#3A96DD",
    "green": "#13A10E", "purple": "#881798", "red": "#C50F1F",
    "selectionBackground": "#FFFFFF", "white": "#CCCCCC", "yellow": "#C19C00",
}

# A fixed namespace so a seat's guid is stable across runs and machines.
NS = uuid.UUID("6ba7b812-9dad-11d1-80b4-00c04fd430c8")


def seat_guid(seat):
    return "{%s}" % uuid.uuid5(NS, "rimworld-seat-" + seat)


# The tile a human reads (WT profile name + tabTitle) AND, since CONDUCTOR_RCNAME_RENAME_DISPATCHER_ALIAS (owner
# 2026-10-29: "So it's called bench again instead of conductor."), the session `--name` / `--remote-control` name the
# Remote Control list shows. Seat BENCH is shown as CONDUCTOR (rimflow/model.py SEAT_DISPLAY). The Dispatcher
# and seat_restart match dispatcher_schedule seats.BENCH.session_name "CONDUCTOR" plus session_aliases
# ["AGENT BENCH"] (a window launched before the rename), rimflow/session_match.names_of. Never "AGENT CONDUCTOR": that
# is the Conductor role's window_name HOLD. The profile guid derives from the seat KEY, so the rename updates in place.
# launch_fleet.ps1 $titleFor must name the same string (it opens `-p <name>` and waits for that window title).
TILE_NAME = {"BENCH": "CONDUCTOR", "HANSOLO": "HANSOLO"}   # HANSOLO keeps its capitals although it is a commandline tile


def tile_name_for(seat):
    return TILE_NAME.get(seat, label_for(seat))


def session_name_for(seat):
    """-> the `--name` / `--remote-control` label of a seat's Claude session (== dispatcher_schedule session_name)."""
    return TILE_NAME.get(seat, label_for(seat))


def label_for(seat):
    # ⭐ `AGENT` is this fleet's prefix, so only a seat of this fleet carries it
    # (owner, 2026-09-02, on HESTIA: "Just HESTIA"). The label is the tab name AND
    # the `--name` peers address, and those two must not drift apart.
    # A commandline override marks a non-Claude tile (ARTIST, SERVER): bare
    # capitalised name.
    _, _, _, home, cmd = SEATS[seat]
    if cmd is not None:
        return seat.capitalize()
    return seat if home else f"AGENT {seat}"


def restart_seats(path=None):
    """Seats whose tile relaunches itself after a seat restart: dispatcher_schedule.json seat_restart (from control
    store when default), only when enabled. Unreadable -> none (the plain launch line, as before)."""
    read_errors = (OSError, ValueError)
    try:
        if path is None:
            rimflow = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rimflow"))
            if rimflow not in sys.path:
                sys.path.insert(0, rimflow)
            import control as C
            import dispatcher as D
            read_errors += (C.Unreadable, C.Refused, D.ScheduleInvalid)
            sr = D.load_schedule().get("seat_restart") or {}
        else:
            with open(settings_path(path), encoding="utf-8") as f:
                sr = json.load(f).get("seat_restart") or {}
    except read_errors:
        return set()
    if sr.get("enabled") is not True:
        return set()
    return {k for k, v in (sr.get("seats") or {}).items() if isinstance(v, dict) and v.get("enabled") is not False}


# FLEET_RELAUNCH_FIX_ELEVEN_GHOST_TABS: `claude-account use` / fleet-stop SIGTERMs every Claude, and Claude exits 143
# (MEASURED 2026-10-28, pty + SIGTERM). claude_bounded.sh passes that status through, so a seat ended by the fleet stop
# CLOSES its tab (exit 0; WT closeOnExit=graceful keeps only non-zero exits). A human quit (0), a crash (1) and an OOM
# kill (137) still drop to a login shell so the output stays readable.
SHELL_TAIL = "; [ $? -eq 143 ] && exit 0; exec $SHELL -l"


def seat_model(seat):
    """-> the `--model` argument of a Claude seat's tile: store-managed seat windows (BENCH, MESSENGER) read the
    control store first, then turn a tier into its id through role_launch.launch_model (the one alias table; it raises
    naming the variable when a Fable seat's is unset), or None for a non-Claude tile."""
    model = SEATS[seat][1]
    if model is None:
        return None
    if _RL_DIR not in sys.path:
        sys.path.insert(0, _RL_DIR)
    import seat_model as SEAT_M
    if SEAT_M.seat_for_schedule_key(seat) is not None:
        model = SEAT_M.read_seat(seat)["model"]
    import role_launch
    return role_launch.launch_model(model)


_RL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rimflow")


def seat_effort(seat):
    """-> the `--effort` level of a Claude tile: its named window's level (effort.WINDOWS, by the tile's lower-case
    name), else its model tier's (Fable low, Opus and Sonnet high)."""
    window = seat.lower() if seat.lower() in EF.WINDOWS else None
    return EF.level(SEATS[seat][1], window=window)


def launch_line(seat, script=None):
    """-> the tile's LAUNCH line with its own model, label and effort filled in (no first prompt, no loop wrapper)."""
    home = SEATS[seat][3]
    home_wsl = (home if home else SEAT_CLONES[seat])[0]
    if script is None:
        script = BOUNDED.format(home=home_wsl) if not home else SHARED_BOUNDED
    return LAUNCH.format(script=script, label=session_name_for(seat), model=seat_model(seat), effort=seat_effort(seat))


def build(seat):
    colour, _, _, home, cmd = SEATS[seat]
    model = seat_model(seat)
    effort = seat_effort(seat) if model is not None else None
    home_wsl, home_win = home if home else SEAT_CLONES[seat]
    # A seat runs its own clone's wrapper; every other Claude tile runs BENCH's.
    script = BOUNDED.format(home=home_wsl) if not home else SHARED_BOUNDED
    label = session_name_for(seat)
    scheme = dict(CAMPBELL, name=f"Seat {seat}", foreground=colour,
                  cursorColor=colour)
    # A LOGIN shell, so the owner's PATH applies and `claude` resolves exactly as
    # when they type it (~/.local/bin/claude, verified present on a `bash -lc`).
    # AGENT_SEAT is exported before the exec, so Claude Code and every hook it
    # spawns inherit it — that variable is the whole zero-typing mechanism.
    # Claude Code is NOT exec'd into: when the owner quits it the tab drops to a
    # login shell that still carries AGENT_SEAT, rather than closing the window.
    if cmd is not None:
        # A daemon's console, not a session. `exec $SHELL -l` keeps the tab
        # alive when the daemon exits, same as the seat tabs.
        inner = f"cd {home_wsl} && {cmd.format(label=label)}; exec $SHELL -l"
    elif seat in LOOP_TILES:
        # the first launch makes the home (it lives outside the repo; messenger_loop.sh writes what is in it)
        inner = (f"mkdir -p {home_wsl} && cd {home_wsl} && export MESSENGER_HOME={home_wsl} && {LOOP_TILES[seat]} "
                 f"{LAUNCH.format(script=script, label=label, model=model, effort=effort)}")
    elif seat in restart_seats():
        # seat_restart (FOUNDRY_CONTEXT_BUILD_FRESH_PER_TICKET): seat_loop.sh runs the same LAUNCH line and, when the
        # Dispatcher kills the window for a fresh-per-ticket restart, relaunches it in THIS tile; any other exit drops
        # to the login shell as before. Only while the schedule key is on and lists the seat.
        # The Conductor (BENCH) has no doorbell: its first launch keeps its own wake (CONDUCTOR_GOODBYE_DESIGN_FRESH_EACH_
        # TIME); only a doorbell seat's first launch ends its turn to arm the doorbell.
        first = WAKE_PROMPT[seat] if seat in OWN_WAKE else RESTART_WAKE_PROMPT.format(seat=seat)
        inner = (f"cd {home_wsl} && export AGENT_SEAT={seat} && {home_wsl}/src/RimMandrake/Utils/seat_loop.sh {seat} "
                 f"{LAUNCH.format(script=script, label=label, model=model, effort=effort)} '{first}'")
    else:
        export = "" if home else f"export AGENT_SEAT={seat} && "
        first = f" '{WAKE_PROMPT[seat]}'" if seat in WAKE_PROMPT else ""
        inner = (f"cd {home_wsl} && {export}"
                 f"{LAUNCH.format(script=script, label=label, model=model, effort=effort)}{first}{SHELL_TAIL}")
    profile = {
        "guid": seat_guid(seat),
        "name": tile_name_for(seat),
        "tabTitle": tile_name_for(seat),
        "commandline": f'wsl.exe -d {DISTRO} -- bash -lc "{inner}"',
        # a loop tile's home may not exist before its first launch: Windows Terminal starts in BENCH's clone
        "startingDirectory": SEAT_CLONES["BENCH"][1] if seat in LOOP_TILES else home_win,
        "colorScheme": f"Seat {seat}",
        "tabColor": colour,
        # false let `wsl.exe` overwrite the tab with its own path. See the
        # module docstring — this is the fix for "the tab says wsl.exe".
        "suppressApplicationTitle": True,
    }
    return profile, scheme


def load(path):
    raw = open(path, encoding="utf-8-sig").read()
    # Windows Terminal permits // comments; json does not.
    stripped = re.sub(r"^\s*//.*$", "", raw, flags=re.M)
    return json.loads(stripped)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true",
                    help="write the change (default: plan only)")
    ap.add_argument("--settings", default=SETTINGS)
    ap.add_argument("--font-size", type=float, default=12,
                    help="point size written to profiles.defaults, so it applies "
                         "to EVERY window, not just the seats. Default 12, which "
                         "is Windows Terminal's own default and what the owner "
                         "settled on after trying 6 and 18. Use 0 to leave the "
                         "font untouched.")
    ap.add_argument("--only", default="",
                    help="comma-separated SEATS keys (e.g. BENCH,ARTIST): update only those profiles and "
                         "schemes, leaving every other tile exactly as it is live. Default: all.")
    args = ap.parse_args()
    only = [x.strip().upper() for x in args.only.split(",") if x.strip()]
    unknown = [x for x in only if x not in SEATS]
    if unknown:
        sys.exit(f"--only names no seat: {', '.join(unknown)} (known: {', '.join(SEATS)})")

    if not os.path.exists(args.settings):
        sys.exit(f"settings.json not found: {args.settings}")

    d = load(args.settings)
    profiles = d.setdefault("profiles", {})
    plist = profiles.setdefault("list", [])
    schemes = d.setdefault("schemes", [])

    added = updated = 0
    for seat in (only or SEATS):
        profile, scheme = build(seat)

        i = next((n for n, p in enumerate(plist)
                  if p.get("guid") == profile["guid"]), None)
        if i is None:
            plist.append(profile)
            added += 1
        else:
            before = dict(plist[i])
            plist[i].update(profile)
            updated += plist[i] != before   # a tile that already matches is not an update

        j = next((n for n, s in enumerate(schemes)
                  if s.get("name") == scheme["name"]), None)
        if j is None:
            schemes.append(scheme)
        else:
            schemes[j] = scheme

    # The retired four-seat profiles and schemes are removed, matched by their
    # stable guids / scheme names so a hand-made profile is never touched.
    removed = 0
    for g in ([] if only else [seat_guid(seat) for seat in RETIRED] + list(STALE_GUIDS)):
        n0 = len(plist)
        plist[:] = [p for p in plist if p.get("guid") != g]
        removed += n0 - len(plist)
    for seat in ([] if only else RETIRED):
        schemes[:] = [s for s in schemes if s.get("name") != f"Seat {seat}"]

    # Font size goes in profiles.defaults, NOT in the seat profiles. The owner's
    # complaint is that windows start too big generally, and defaults is the one
    # place that fixes every profile at once — including the Ubuntu and
    # PowerShell tabs they open by hand. Seats then inherit it, so there is a
    # single value to change later instead of six.
    if args.font_size and not only:      # --only touches the named tiles and nothing else
        font = profiles.setdefault("defaults", {}).setdefault("font", {})
        font["size"] = args.font_size

    print(f"{'APPLY' if args.apply else 'PLAN'}: {added} profile(s) to add, "
          f"{updated} to update, {removed} retired profile(s) to remove, "
          f"{len(only or SEATS)} scheme(s) synced")
    for seat, (colour, model, why, home, cmd) in SEATS.items():
        if only and seat not in only:
            continue
        label = tile_name_for(seat)
        shown = "none (daemon)" if cmd is not None else seat_model(seat)
        print(f"  {label:<14} {colour}  model {shown:<15} tab+text  {why}")
        if home:
            print(f"  {'':<14}opens in {home[1]}, and does NOT export AGENT_SEAT")
    if only:
        print("  font and retired profiles: untouched (--only)")
    elif args.font_size:
        print(f"  font size: {args.font_size:g} pt -> profiles.defaults, so EVERY "
              f"window, not just the seats")
        if args.font_size != 12:
            print(f"             (Windows Terminal's own default is 12, which is "
                  f"what the owner settled on)")
        if args.font_size <= 8:
            print(f"             ⚠️ {args.font_size:g} pt is small; 6 was rejected "
                  f"as unreadable on this display")
    else:
        print("  font: untouched")
    print("  font FACE: left inherited deliberately — pinning one here would be "
          "the first thing to go stale if you change it")

    if not args.apply:
        print("\nnothing written. re-run with --apply")
        return

    # One backup, not a pile. The owner tunes font size by re-running this, and
    # each run used to leave another .bak beside their settings — four after one
    # sizing session. A single rolling backup keeps the recovery path (a
    # malformed settings.json drops Windows Terminal to defaults silently)
    # without the litter.
    backup = f"{args.settings}.bak"
    shutil.copy2(args.settings, backup)
    for stale in glob.glob(f"{args.settings}.*-*.bak"):    # timestamped, pre-2026-08-13
        os.remove(stale)

    text = json.dumps(d, indent=4, ensure_ascii=False)
    json.loads(text)                       # never write what will not parse back
    with open(args.settings, "w", encoding="utf-8") as fh:
        fh.write(text + "\n")

    print(f"\nwritten. backup: {backup}")
    print("Windows Terminal picks this up on save — open the tab dropdown.")
    print("⚠️ COMMENTS ARE STRIPPED: settings.json is rewritten as plain JSON.")


if __name__ == "__main__":
    main()
