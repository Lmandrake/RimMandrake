# MONOLITH_HANDOFF_202612260233 — READ FIRST on wake

Follows `MONOLITH_HANDOFF_202612252231`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
After the 2026-12-25 security incident (the Machinist run that removed Homebrew zsh and other tools, as before), RimMandrake on Monolith and Nomad is whole: full `git fsck` clean on Monolith, `--connectivity-only` clean on Nomad, no tracked file missing, no sync-commit deletions since 2026-12-24, origin/main only fast-forwarded, no broken Homebrew links on either Mac. (filed: lessons)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- Homebrew `node` on Monolith was reinstalled at 16:10 PST today (its Cellar and log folders are stamped then). If neither he nor an agent did that, the incident reached Monolith too.
- Write access on the public GitHub repo: collaborator `bannigan` (Steven Lewis) and deploy key "SteveDesktop runner (write)" (Guardian). Expected, but the keys to rotate if Guardian or Steven's accounts were involved.
- Not checked: GitHub account SSH keys and security log (`gh` lacks `admin:public_key`), the Guardian and Archmagi clones, the side branches.
- Homebrew zsh is absent on both Macs; whether to reinstall it is his call. `dotnet` is missing from Nomad's PATH (unknown whether it was ever there).

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `RIMMANDRAKE_REPAIR_RIMSAGE_LOCAL_SERVER_PATHS` — local rimsage16/17 servers cannot start on the Macs; NEXT: ask him whether to clone RimSage16/17 into ~/checkout and point `.mcp.json` at a PATH-resolved bun, or drop the two local servers

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- RimMandrake `.mcp.json` names a bun and RimSage checkouts that exist on neither Mac (filed: LESSONS)
- A full `git fsck` here outruns a 120 s Bash timeout; use `--connectivity-only` first (filed: LESSONS)

## Commits

```
7ff4cf6ba6 Job watcher page: the replay of a week, the three cases, ten cases read
f0f764b388 Close test gaps in biome art rounds and bulk accept selftests
4caf694a34 Fix fixture_made rough seam taper and fixture_redraw mask/crumb fitting
fdebecb497 ledger: DISPATCHER notes (1)
fbf47e9919 ledger: RIMMANDRAKE_READ_OLD_OPEN_DIRECT_LINES_AGAINST_MAIN_HALF_B claim
751e1c9cd5 ledger: RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM note
b01dafaf85 ledger: RIMMANDRAKE_READ_OLD_OPEN_DIRECT_LINES_AGAINST_MAIN_HALF_A claim
86ce99f4eb ledger: DISPATCHER notes (3)
10f1a6c7a6 ledger: RIMMANDRAKE_READ_OLD_OPEN_DIRECT_LINES_AGAINST_MAIN_HALF_B file
c6dbe43d8a Job watcher: the two faults of its first live tick, and a sleep that holds a game is never ended
82798d4b2e ledger: RIMMANDRAKE_READ_OLD_OPEN_DIRECT_LINES_AGAINST_MAIN_HALF_A file
e7d01c540b Biome art: 62 more drawings installed: corpses, grounds, the piinnok, the mantrap, the sand stalker, the krenna bramble
0450e19eeb Biome art tools: a second pose or a corpse gets a path of its own, and a redraw counts on from the round it starts at
288db63e8a art(Armoury): our own knife bandolier; straps end at the body they are worn on
b5dd25efe4 ledger: DISPATCHER notes (1)
89b8acd5f8 Job watcher: a command whose sleep has run its whole length is no case
d1da5a8d7d ledger: RUNNER ingest of 1 testq job(s)
4f53a381ee art(Armoury): our own walls, pipes, floors, gas works, kolto tank and hoppers
d92ddefdcb Job watcher: honor daemon holds/pauses in art(), guard short and unit-suffixed sleeps in find_sleep(), close test gaps
72acfca55e ledger: live sweep LIVE_RESTORE_RM_JOB_WATCH broken
... 134 more: git log --oneline 9b5dc738b9..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Uncommitted (replace each marker below with whose it is — yours, another agent's, generated):

```
?? infrastructure/state/lessons/2026-12-25-MONOLITH_HANDOFF_202612252231-1.md   mine: the predecessor MONOLITH handoff's lesson file (says none new); committed with this handoff
```

