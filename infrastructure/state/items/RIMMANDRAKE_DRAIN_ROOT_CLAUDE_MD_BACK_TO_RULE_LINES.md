# RIMMANDRAKE_DRAIN_ROOT_CLAUDE_MD_BACK_TO_RULE_LINES

The root `CLAUDE.md` is loaded at the start of every window and every helper of every seat. It holds 87,402 bytes
on 2026-12-04. His drain of 2026-11-19 left it at 41,213 characters (`design/RimMandrake/standing_rulings.md` §The root
CLAUDE.md holds rule lines and pointers only). Found by `RIMMANDRAKE_FIND_CONDUCTOR_CONTEXT_GREW_EIGHTY_ONE_K`: the
instruction files at the start of a Conductor session grew by 9.4k tokens a turn (window A) and 11.8k (window B),
12% to 15% of the Conductor's growth (`design/specs/2026-11-23-agent-work-to-code/conductor_context_cause.md`).

## Finding `[measured]`

- Size of `CLAUDE.md` on origin/main, in bytes (`wc -c`): 35,069 (2026-11-17), 40,887 (2026-11-20), 58,778 (2026-11-24), 67,830
  (2026-11-28), 76,680 (2026-12-01), 86,998 (2026-12-04 at 00:00), 87,402 (2026-12-04 at 11:30 PM PST).
- The five largest sections on 2026-12-04 (body characters, `awk` over `## ` headings): §Touching code has a cost (7,039),
  §Code is clean when its promises are tested (4,910), §A live test declares its kind (4,090), §Facts you cannot guess
  (3,796), §What is where (3,593). Each holds steps or lists of cases beside its pointer to the full text.

## spec

1. For each section, keep the plain heading, the rule in Simplified Technical English and the pointer to its full text
   (his ruling of 2026-11-19). Move all other text (steps, lists of cases, commands, examples) to the home that the
   section names. Evidence moves to a home and never vanishes: check each moved sentence is in its home.
2. Delete text that is a copy of a user-level rule; keep only the line that says what is particular to this repo.
3. Change no rule's meaning. Loosen no rule.

## verify

`cmd:test $(wc -c < CLAUDE.md) -le 55000` (exit 0 holds). It fails on 2026-12-04 (87,402 bytes; seen). The target
is a guess: 41,213 characters at his drain, a rule line and a pointer (about 400 characters) for each of the 14 sections
added since (48 -> 62 `## ` headings), and room for the rule lines that older sections gained. Fooled by: a run that
deletes rules to meet the size. The fresh reader of the change checks that each removed sentence is in its home or was a
copy.

## criteria

- Each section of `CLAUDE.md` is a heading, rule lines and a pointer.
- Every moved sentence is in the home that its section names.
