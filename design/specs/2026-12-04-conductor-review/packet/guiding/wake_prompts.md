> HISTORY: retired era, see design/RimMandrake/retired_eras_index_2026-11-18.md. This file's mentions of Relentless, Artisan, Whittle, FOUNDRY, RimPulse or rimflow v3 are history (that machinery no longer runs); the rest is as current as its own status says.

# The Conductor's wake prompts and launch line

Copied whole from the source at commit 9be3db467a4 (this clone, level with origin/main at 2026-12-04 5:15 AM PST).

## 1. The launch command line of the CONDUCTOR tile, as built by the installer

MEASURED: `python3 -c 'import install_wt_seat_profiles as m; print(m.build("BENCH")[0]["commandline"])'` run in src/RimMandrake/Utils on 2026-12-04.

```
wsl.exe -d Ubuntu -- bash -lc "cd /home/mandrake/rm/bench && export AGENT_SEAT=BENCH && /home/mandrake/rm/bench/src/RimMandrake/Utils/seat_loop.sh BENCH /home/mandrake/rm/bench/src/RimMandrake/Utils/claude_bounded.sh --dangerously-skip-permissions --name 'CONDUCTOR' --model claude-fable-5-2 --effort low --remote-control 'CONDUCTOR' 'wake. Fresh CONDUCTOR window, session name CONDUCTOR, seat key BENCH, from a fleet launch, boot or account switch: nobody typed this. You are the v3 Conductor. Do the Start of turn in infrastructure/agents/CONDUCTOR.md: python3 src/RimMandrake/Utils/handoff.py --wake, which prints the owed list and the Conductor log tail: read them there, once. Then python3 src/RimMandrake/rimflow/cli.py seat ready. Then report in a few lines what is open, what needs the owner and what the last quick check found, and wait for the owner.'"
```

Model: `claude-fable-5-2` (Fable 5.2). Effort: `low`. Flags: `--dangerously-skip-permissions --name 'CONDUCTOR' --model claude-fable-5-2 --effort low --remote-control 'CONDUCTOR'`, run through `claude_bounded.sh` inside `seat_loop.sh BENCH` (the loop relaunches the tile after a Dispatcher restart). The last quoted argument is the first prompt (WAKE_PROMPT["BENCH"]).

## 2. src/RimMandrake/Utils/install_wt_seat_profiles.py, lines 140-196 (LAUNCH, WAKE_PROMPT, RESTART_WAKE_PROMPT, OWN_WAKE)

```python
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
# (selftest_install_wt_seat_profiles.py enforces it). It opens with the word "wake", which fires the handoff skill.
# HESTIA, EMERGENCY, SERVER and ARTIST get none: they are not seats of this project's queue.
WAKE_PROMPT = {
    # v3 (V3_ROLES_BUILD_EIGHT_CHAIRS_ONE_TABLE, 2026-10-28): the BENCH tile wakes as the Conductor. Still seat KEY
    # BENCH; since CONDUCTOR_NAME_RENAME_BENCH_STEPS_ASIDE the tile, the prompt and the identity SAY Conductor, and
    # since CONDUCTOR_RCNAME_RENAME_DISPATCHER_ALIAS the session --name and --remote-control name are CONDUCTOR too.
    "BENCH": ("wake. Fresh CONDUCTOR window, session name CONDUCTOR, seat key BENCH, from a fleet launch, boot or "
              "account switch: nobody "
              "typed this. You are the v3 Conductor. Do the Start of turn in infrastructure/agents/CONDUCTOR.md: python3 "
              "src/RimMandrake/Utils/handoff.py --wake, which prints the owed list and the Conductor log tail: read them "
              "there, once. Then python3 src/RimMandrake/rimflow/cli.py seat ready. Then report in a few lines what is open, what needs "
              "the owner and what the last quick check found, and wait for the owner."),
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
```

RESTART_WAKE_PROMPT is the first prompt of a doorbell seat (not BENCH): BENCH is in OWN_WAKE, so its first launch carries WAKE_PROMPT["BENCH"].

## 3. src/RimMandrake/rimflow/seat_restart.py, lines 115-141: the prompts that a RELAUNCHED Conductor window receives

After a Dispatcher restart (context backstop, goodbye, stop), seat_loop.sh relaunches the tile with one of these prompts instead of WAKE_PROMPT. The kind "conductor" is used for BENCH; "conductor_stop" when the prior window was stopped.

```python
# budget: danger=a restart is reclaimed beside a launch; ends no work: the reclaim waits
FALLBACK_GRACE_S = 200                          # past run_fallback's own 180 s timeout: no reclaim beside a launch
TELL_RETRY_S = 300
# budget: danger=two rings in one tick; ends no work: the ring waits a tick
TELL_RING_HOLD_S = 60                           # under a tick: the doorbell polls every 3 s, so one tick clears it
MAX_CLAIMS = 3                                  # tile relaunches of one restart, the first included
BOUNDED = "{clone}/src/RimMandrake/Utils/claude_bounded.sh"
MACHINE = os.path.expanduser("~/.claude-accounts/machine.json")
PROMPT = ("[RimFlow seat restart] You are a FRESH {seat} window: the last one was restarted "
          "({why}). Run `python3 src/RimMandrake/rimflow/seat_restart.py wake --seat {seat}{gen}`, read what it prints, "
          "then end your turn: the Dispatcher hands you your next ticket through the doorbell.")
# kind "conductor" (CONDUCTOR_GOODBYE_DESIGN_FRESH_EACH_TIME): the BENCH window is the owner's Conductor. It has no
# doorbell (doorbell.py is FOUNDRY's Stop hook only) and no ticket to wait for: it wakes as the Conductor, answers any
# message he sent the old window after its close-out, and waits for him.
CONDUCTOR_PROMPT = ("[RimFlow seat restart] You are a FRESH Conductor window (session CONDUCTOR, seat key {seat}): the "
                    "last one closed out ({why}) and the Dispatcher restarted it; nobody typed this. Do the Start of "
                    "turn in infrastructure/agents/CONDUCTOR.md, and run `python3 src/RimMandrake/rimflow/seat_restart.py "
                    "wake --seat {seat}{gen}`: answer FIRST any owner message it lists as sent to the old window after the "
                    "close-out. Then report in a few lines what is open and what needs him, and wait for him.")
CONDUCTOR_STOP_PROMPT = CONDUCTOR_PROMPT.replace(
    "last one closed out ({why}) and the Dispatcher restarted it", "prior window was stopped ({why})")
PROMPTS = {"doorbell": PROMPT, "conductor": CONDUCTOR_PROMPT, "conductor_stop": CONDUCTOR_STOP_PROMPT}
# The whole text of a first prompt, built from the templates so it cannot drift; a person quoting one among his own words
# does not match. Claude Code stamps an argv prompt exactly as it stamps typing, so structure cannot tell them apart.
RESTART_PROMPT_RE = re.compile("|".join(
    ".*?".join(re.escape(x) for x in re.split(r"\{(?:seat|why|gen)\}", t)) for t in PROMPTS.values()), re.S)
TELL = ("[RimFlow context] This window is at {ctx} tokens, over the {soft} line (backstop_ctx_tokens). Reach a stopping "
```

## 4. A real relaunch prompt as received (window 9ecc6950, 2026-12-04 01:47 UTC)

```
[RimFlow seat restart] You are a FRESH Conductor window (session CONDUCTOR, seat key BENCH): the last one closed out (hard context limit: 415837 tokens >= 400000) and the Dispatcher restarted it; nobody typed this. Do the Start of turn in infrastructure/agents/CONDUCTOR.md, and run `python3 src/RimMandrake/rimflow/seat_restart.py wake --seat BENCH --gen 2d3b9349c80c`: answer FIRST any owner message it lists as sent to the old window after the close-out. Then report in a few lines what is open and what needs him, and wait for him.
```
