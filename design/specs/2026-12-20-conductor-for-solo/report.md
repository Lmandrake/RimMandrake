# The Conductor and the machinery for Solo runs (2026-12-20)

Direct line RIMMANDRAKE_RETUNE_CONDUCTOR_AND_MACHINERY_FOR_SOLO_RUNS. The user, 11:13 AM PST 2026-12-20: "evaluate your
own instructions as Conductor to optimize you more for running multiple Solo runs and the WholeGame agent [...]
evaluate remaining Pipeline machinery that is running [...] For instance, you are past your context limit right now,
and I don't know why you aren't resetting." The Maturation Pipeline's code stays; only what spends while it is stopped
is stopped or slimmed.

## The restart at his send

**Conclusion.** The Conductor window did not restart because every size line needs him away or the window idle, and
the one line that fired today was cancelled by a machine notice.

- MEASURED (Dispatcher journal, 2026-12-15..20): every size restart of the Conductor fired with him away (idle
  backstop: context over 110,000, 30 min idle, 20 min of his silence). While he talks, neither wait passes.
- MEASURED 2026-12-20 18:34Z: the idle backstop fired at 180,947 tokens; at 18:39Z a "Stop hook feedback" task
  notification cancelled it ("any input cancels a Conductor restart"). He came back, and the window ran on to 205,627
  tokens at 19:16Z.
- MEASURED (quiet_restart_replay.py gaps, 181 of his replies, 41 windows since 12-14): his reply after an ended turn
  comes at a median of 177 s; 52 of 181 come within 60 s. A restart timed by the clock after a reply would cut his
  typing about one time in four; one at 600 s (the quiet line) fires on about one break in five.
- MEASURED: a fresh window is about 85,000 tokens after its wake (median of 22 windows), and his messages cost about
  12,000 tokens each (205,627 - 88,385 over 10 of his messages in the 12-20 window).

**What changed.**
- His send is the natural break: when he sends a message to the window past `backstop_quiet_tokens`, in auto, with no
  live helper and no background command, `conductor_goodbye.py` puts CONTEXT RESTART on his prompt. The window does not
  work on the message; it runs `seat_restart.py request --ticket CONTEXT --fresh --now`, whose cursor sits before his
  message, and the kill is instant as for a goodbye. The fresh window's wake prints his message whole ("Answer these
  FIRST"). No reading and no typing is cut: he has read the reply, and the message he sent is carried.
- A machine notice no longer cancels the idle backstop (it already did not cancel the quiet and hard lines): the kill
  waits for the notice turn's end. His input still cancels it.
- Tests: `selftest_conductor_send_restart.py` (red on the old code with 4 failures, green now); two control asserts
  in `selftest_seat_restart.py` and one in `selftest_conductor_quiet_restart.py` used a notice as the cancelling input
  and now use the Dispatcher's poke or the new rule.
- The line: `backstop_quiet_tokens` 250,000 -> 150,000 (control store). At 150,000 a fresh window takes about five of
  his messages before the next restart; at 110,000 it would restart after about two, each costing him one slower
  answer (the fresh window's wake). `backstop_quiet_idle_s` stays 600 s: he kept it by card on 2026-12-07.
