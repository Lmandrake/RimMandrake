# Who starts next: a waiting start is ranked by what it holds up

Design of 2026-12-10, from the user's talk with the Conductor and the user's card of 9:50 AM PST that day. The item:
RIMMANDRAKE_RANK_WAITING_STARTS_BY_WHAT_EACH_HOLDS_UP. The card, whole, is on the item.

## The fault this removes

- Each lane has its own cap: mod runs, ticket runs, red-test runs, Codex jobs, Gemini jobs, Designer runs. No rule
  ranks one lane's waiting start against another lane's.
- The lanes share one machine. The machine load line is the one rule that they share. When the load of Archmagi
  falls under the line, the first lane whose timer ticks takes the room.
- Measured on 2026-12-10: a judge look beside a staged game on ArchSmall was refused by the load line from 6:38 AM
  to after 9:40 AM PST. Its builder run held the game for that time. In those hours Gemini review jobs and two
  later mod runs started on the same machine.

## The user's decisions (card of 2026-12-10)

1. Rank key: "What waits on it". A program counts what each waiting start holds up. The user's order of kinds breaks
   ties: judge, repair, build, design, review.
2. A full machine: "Lower start lines and freeze reviews." Lower-ranked kinds start only under lower load lines.
   A running review job is frozen when a judge or a repair waits.
3. Long waits: "No limit, but shown". Design and review may wait without limit. The status page shows the oldest
   waiting design and the oldest waiting review, each with its age.

## The mechanism

### Rank classes

A waiting start gets one class from facts that a program reads. Emergency repairs start first, followed by live
judging, repair and retest (`design/specs/2026-12-10-lean-live-visits/design.md`, Part F). For starts with the same
priority, a lower letter starts first.

| class | the start holds up | examples |
|---|---|---|
| A | a live run, or a game that a live run holds | a judge look beside a staged game; a repair that a live run waits for |
| B | each mod behind an open pipeline fault on its readiness path | the repair of a BLOCKS ticket |
| C | one stage of one mod | a build; a mod fix; a blind judge of a stage; an in-game visit |
| D | a design only | a Designer stage; a coverage judge of a design |
| E | nothing that is running or staged | a review read of unread code; a polish change |

- A start whose facts cannot be read gets class C and one line that names the unread fact. An unread fact never
  reads as class E.
- A fresh read that gates the close of a fix has the class of that fix. It is not a review.
- Ties inside a class: first the user's order of kinds (judge, repair, build, design, review). Then the mod with
  the fewest stages left before the user's walk; this second tie-break is the Conductor's addition, not the user's
  word. Then the oldest wait.

### One place decides

Every start already asks the work router (`design/specs/2026-12-07-one-decider/step3_every_start_asks_the_router.md`).
The start priority, class and tie-breaks become the router's order for all lanes. A lane's own cap still holds inside the lane.

### Start lines

- The machine load line (`ticket_lane.machine_load_per_core`) does not change. No start of any class passes it.
- Classes A and B may start at any load under the machine line.
- Classes C, D and E each get a lower start line: a share of the machine line, kept in the control store.
- The three shares come from a replay of real days (below), not from a guess. Until the replay has run, the
  worker proposes shares with the replay's evidence; the Conductor sets them with `./pipe`.
- Danger that each lower line guards: a class A or B start finds the machine full of work that holds nothing up.
  Evidence: the hours of 2026-12-10 above.

### Freeze of review jobs

- When a class A or B start has been refused by a load line for longer than a set wait, the router freezes the
  running class E jobs on that machine. The freeze uses the unit's cgroup (`systemctl --user freeze <unit>`), so the
  whole job stops, not one process.
- The router thaws the frozen jobs when no class A or B start waits on that machine and the load is under the
  class E start line.
- A frozen job that ends by the freeze (a provider call that timed out, a dropped session) is recorded with that
  cause and starts again as a new job. That end is a system failure: it spends no trial and no retry count.
- Before the freeze is switched on, the worker freezes and thaws one real Gemini review job and one real Codex job
  and records what happened to each. This is the test that the card named as untested.
- Only class E is frozen. No builder, driver, judge, Designer run or repair is ever frozen by this rule.
- Danger that the set wait guards: a freeze for a load swing of seconds would churn jobs. Its value comes from the
  replay.

### Long waits are shown

`MATURATION_NOW` gets one line: the oldest waiting class D start and the oldest waiting class E start, each with its
age and the reason it waits. No age raises a rank. No share of the machine is reserved for a class.

## Offline simulation: yes

The logic is a pure ordering over recorded facts, and one day holds hundreds of start requests. The router has a
simulator (`design/specs/2026-12-01-router-simulator/`) and `work_router.py replay`. The replay takes the start requests
and load readings of 2026-12-09 4:20 PM PST to 2026-12-10 10:00 AM PST and answers: when would each start have
begun under this rule, how long did the judge look of 6:38 AM wait, and how many review starts were put off. The same
replay sets the three shares and the freeze wait.

## What stays as it is

The machine load line, each account line and leave line, the disk floor, every hold and `./pipe` stop of the user, the
blind rules of judges, and each lane's own cap.

## Switch-on

The built rule is switched on, not left in shadow. The first day live, the Conductor reads the status line of long
waits and the router's plan log twice.
