# BOUNDARY: a judge's NO stands only on the bar's words or on a fault a player would mind

Code: `src/RimMandrake/rimflow/refusal_grounds.py` (the reader), `src/RimMandrake/rimflow/judge_beside.py`
(`normalize_and_classify_verdict`, `JUDGE_INSTRUCTIONS`, the sealed record's `notes`), `src/RimMandrake/rimflow/walk_look.py`
(`read_answer` tags each fault `grounds: player`), and a visit's free-text judge scripts (first:
`design/concepts/Pyrelands/version/in_game/visit_6/scripts/judge_blind.py` and `rows.py`). Tests:
`src/RimMandrake/rimflow/selftest_refusal_grounds.py`. Line: `RIMMANDRAKE_MAKE_JUDGES_FAIL_A_CHECK_ONLY_FOR_WHAT_ITS`.
Rule: `design/RimMandrake/standing_rulings.md` §A judge says NO only for the bar's words or a fault a player minds.

## Why (2026-12-14, PST, Archmagi)

Pyrelands visit 6, check `sc_grass_regreens`: every program component read PASS (day 7: 0.781 of the burned patch
regrown, measured), and a blind GPT judge said `VERDICT: NO` because the regrown grass was drawn ash-dusted grey. Its
question asked for "green or living grass ... rather than grey ash over bare ground", and `rows.py` read any answer
without `VERDICT: YES` as FAIL. The NO cost a mod fix (9a272ac658), a redeploy and a rerun batch. The user overruled it
(commit dc323d717f): no bar states the colour of regrown grass.

Offline simulation: yes. The selftest plants judge answers (the regrow answer of 2026-12-14 word for word, a NO quoting
the bar, a NO with a quote that is not in the bar, a player-grounded NO, a malformed refusal, a walk-look fault) and
reads them through the real readers: no model and no game.

## PROMISES

- **a-groundless-no-is-a-note.** A refusal with a clause and an observation but no valid grounds moves from
  `refusals` to `notes`; its bar goes to `passed` unless a grounded refusal holds it; a REFUSE with no refusal left
  becomes PASS (or the bucket verdict). The move is listed in `reclassified_refusals` (`to: note`).
- **a-bar-no-quotes-the-bar.** Grounds `bar` stand only with a `bar_quote` of at least two content words that stands in
  the bar's text from the packet (normalized: case and punctuation dropped). When the packet holds only the bar's id,
  the quote is unchecked and the refusal stands.
- **a-player-no-says-what-the-player-sees.** Grounds `player` stand only with a `player_sees` of at least four content
  words.
- **a-form-fault-is-asked-again.** A refusal record with no clause or no observation is left for `validate_verdict`
  (the existing re-ask); it never becomes a note.
- **a-free-text-no-needs-a-grounds-line.** `read_text`: the wanted reply reads PASS; a `VERDICT/DISTINCT: NO` with a
  valid `GROUNDS: BAR "<quote>"` or `GROUNDS: PLAYER <sentence>` reads FAIL; without one, NOTE; a choice answer that
  misses its key reads FAIL; an answer with no reply line reads UNMEASURED, never FAIL.
- **the-walk-look-standard-stands.** A walk-look FAULT stays a FAULT, tagged `grounds: player`.

## REFUSES / DOES NOT

- It changes no recorded verdict or row. It judges no picture: whether a player would mind is the judge's call, led by
  `RULE_TEXT` in its prompt.
