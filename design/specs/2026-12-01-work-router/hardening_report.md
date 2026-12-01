# Work Router hardening report

Run on 2026-12-01. The catalogue and invariants landed at `a6f2ae528b1`. The simulations use fake time, hosts, meters, stop transport and
worker receipts. They invoke the production account projection, Router offer builder,
shadow planner, Codex lane, starter checks and scope-stop fan-out. The worker-effect
model records starts and quota truth so that an accepted but wrong meter can still
produce a violation. A normal invocation runs no provider, SSH session, game or switch.

## Results and calibration

- **Dec 1, 10:42:48 PST.** The dispatcher tick recorded six built Codex results and 17
  Codex waits. With the recorded load of 22 on 14 cores, the real Codex planner
  reproduced both counts. Ticket-level effect timings and the later reset outcome
  were absent from that tick.
- **Dec 1, stale Codex meter.** Executing the old lane from `1430fbbdfd^` and the current
  lane with zero ready tickets produced zero and one refresh requests respectively.
  The replay also reproduces the idle page with 56% last seen and an old sample.
- **Dec 1, four wrong-provider runs.** The Conductor log records 498, 1,139, 690 and
  738 seconds of Claude runs on SteveDesktop. Four fixtures verify that the
  current production starter guard refuses the same provider mismatch once the
  structured order is visible. Their elapsed seconds are historical observations.
  The Gemini timer was the product of a Codex assignment. The Conductor's stop
  receipt and the owner's brief identify the assigned provider.
- **Dec 1, 00:00–12:35 PST.** Replayed 152 account-plan passes from raw meter
  observations and accepted revisions 6, 7, 9 and 10. Compared the action, effective
  line and reported weekly reading. 140 match. Eight deliberately restore the 3%
  dated line after reset day begins. Four differ in normal versus soft with the
  same line and reading. Those passes did not preserve the actuator's in-flight
  context, so their action is unresolved.
- **Dec 1, switch flurry.** The easy-spot stop precedes the 11:34:58 PST line
  change. At 12:29 the shadow page displayed 1%. The actuator applied its 2%
  last-account floor. The owner had ordered 3%. After the fix, the real rule
  shows 3% through the dated interval and restores the usual rule after expiry.
- **Earlier days.** The existing account replay still matches all 1,321 frozen comparison
  frames from the Nov 26 plan. The account sweep, production starter guard and stop checks pass.
  The catalogue maps observed older incidents to focused traces when only the
  incident summary survives. Those traces check the named mechanism.
- **Search.** 54 named fixtures cover all 33 catalogue rows. The search ran 512 seeded batches and 330 exhaustive two-order placements. There are
  11 event forms in the pair sweep, with pickup before, between and after the
  two events. The suite checks reproducibility, typed order at pickup and quota
  truth. Named fixtures cover lost replies, stale then fresh readings, a hanging
  remote attempt, checks that pass before continuation, a Gemini pilot sharing
  one pool, and game-lock and bundle cases.

## Production breaks

| Break | Class | Reproduction and result | Published fix |
| --- | --- | --- | --- |
| A calendar-only 3% line became 1% at the reset-day boundary. | Design and implementation | `dec1-dated-line` and account plan red test. Preserve the calendar-only line. The reset-bounded plan still matches its older replay. | `dbfc8deb877` |
| A follower accepted an open notice more than five minutes ahead of its clock. | Implementation | `future-notice` and real follower gate red test. Reject the future notice with COULD NOT LOOK. A one-minute clock step still works. | `dbfc8deb877` |
| A Claude account with weekly room and a measured exhausted 5-hour window still admitted new work. | Implementation | `claude-short-window` and the production local/follower gate test. Hold new starts through the measured reset. Already-running work receives no stop. | `dbfc8deb877` |
| A newly published frame kept an older Codex sample usable after the meter's own expiry. | Implementation | `fresh-frame-stale-meter`. Recompute sample age against the meter's freshness window independently of frame age. A fresh reading reopens the route. | `ea103457e9b` |
| The shadow offer filter dropped tickets ordered to Codex or Gemini through a Claude-only park. | Implementation | `explicit-shadow-orders` and the production offer-to-plan test. Preserve an eligible ordered ticket through projection and bind the destination to the order. | `ea103457e9b` |
| A scope stop retried with the same key skipped the remote host. A stop initiated on SteveDesktop also skipped Archmagi. | Implementation | Real control command with two host identities and fake SSH. Retry the original scope while it still applies, send the key, and stop forwarding after lift. SteveDesktop uses the Archmagi WSL door. A silent success is unknown. | `6dbdef3d85a` |

The older wrong-provider starter and first cross-host scope stop fixes were already
on main at `0513dd6254`. This work exercises those gates and covers additional call
paths. The replay exercises the shipped steps for account-aware landers (`c09365c55fc`),
placement (`52e2119de90`), attempt receipts (`4f89f113567`), Gemini (`befcf6dc2eb`)
and the peer's Dec 1 replay (`ebd61630ee6`).

## Blind review and evaluation

A fresh Codex run received frozen code, tests, boundary and catalogue. It received
no verdict. Gemini received the same frozen inputs through a separate invocation.

| Reader finding | Simulator change and check | Production fault exposed |
| --- | --- | --- |
| Codex 1. A scope stop did not fence later starts and a lost reply released the run. | `control-stop-fence` and `control-stop-lost-reply`. Keep the fence and an ambiguous attempt until the relevant evidence arrives. | The real stop command's same-key retry and reverse-direction holes. |
| Codex 2. The simulator decided dependency parks before calling the guard. | Pickup now calls the real starter guard with host-visible ledger facts. Removing that guard makes the historical dependency case fail. | No new production fault proved by this case. |
| Codex 3. Structured provider orders yielded usable-looking wrong routes or disappeared. | Run the real offer builder from a published ready status and feed the result through placement and pickup. | The offer filter dropped ordered work. Step 6 also made structured orders part of placement. |
| Codex 4. Old terminal receipts addressed a ticket and ended its replacement run. | `old-receipt`, with distinct attempt IDs and a repeat pickup. Record older results without changing the current run. | Production cross-host recovery still needs separate proof. |
| Codex 5. A fresh quota sample could substitute for an expired account notice. | `follower-notice` and `future-notice`. Model separate notice arrival, age and clock. | The real follower gate accepted future notices. |
| Codex 6. Starts did not allocate outstanding clones. | `clone-reservations`. The second start waits while the first uses the last clone. | No new production fault proved by this case. |
| Gemini 1. Pickup read authority that the host had never received. | Distinguish provider and control delivery from authoritative state. Assert both the no-sync counterexample and the guarded pickup. | Live shared cross-host claim and owner-control delivery remain unproved. |
| Gemini 2. A private simulator guard hid a measured 5-hour window failure in the Router and account gate. | Remove the private guard. Route and admit through the production gates with an exhausted current window, then a reset. | Both real gate paths and shadow placement needed the short-window check. |
| Gemini 3. The lost stop reply released a claim. | Retain the attempt and record per-host receipt evidence. Prove the release with an explicit reconciliation event. | The same stop command faults as Codex finding 1. |
| Gemini 4. Codex frame time and meter measurement time were collapsed. | Drive both clocks independently and exercise expiry inside a fresh frame. | Confirms the Codex cached-frame fault above. |
| Gemini 5. Fake machine rows added capabilities and passed stale notices. | Pass fake source rows through `machines_of`. Only the measured Archmagi sign-in enters real shadow planning. A named test pilot can exercise a second sign-in on the same pool. | No additional production fault proved. |
| Gemini 6. The search asserted repeatability and provider order but missed other hazards. | An independent start-count oracle applies hold, pause, stop, line, login and reachability constraints to each event ordering. The wrong-meter case checks actual overspend. | No additional production fault proved. |

## Mutation

| Plant | Check that went red |
| --- | --- |
| Remove the starter's provider-order input. | `provider-pickup` starts in the wrong provider after a new order. |
| Drop the Codex leave-line check. | `codex-line` suggests a start at its protected reserve. |
| Restore a stale sample as usable room. | `codex-stale` suggests a start without a usable sample. |
| Return success without calling the other host. | `stop-remote` loses both the remote run outcome and the explicit unavailable result. |

All four plants were caught. The unmodified controls pass. Additional targeted
red runs reproduced the production breaks above. Each check compiles a single changed production function in memory, then restores the unmodified function.

## Verification and publication

The final checkout passed the account plan, account sweep, account actuator drain,
account stop notice, account end, slot allocator, Router, simulator, Codex lane,
Workshop dispatch, remote host, starter and control selftests. The boundary
validator and COULD NOT LOOK lint passed. A read-only live page after the dated-line
fix showed 3% through 23:59 and 1% above the line on the latest 4% reading.

The original catalogue attempt waited 1,829 seconds for a tree-check slot and
passed 32 whole-tree checks. The boundary form was repaired and verified directly.
Each code publication carries the repository's explicit skip trailers. The
targeted validation above ran directly on the current checkout. The publication
door for the report then identified two form issues. The frozen policy data are
test inputs, and a bundle-membership check counts members rather than failures.
The repair keeps the replay in the gate when those inputs change. All 32 whole-tree
checks then passed on the report and simulator repair. The downstream pipeline
lint also required the terminal-only stop diagnostic cut to be marked explicitly.
The corrected cut lint and simulator tests passed directly.

## Remaining uncertainty

- A trace can miss evidence from an unreachable machine. The simulator's in-memory
  claim, clone and game reservations provide the expected semantics. They do not
  prove atomic cross-host reservations, process death, ledger replication or the
  production receipt store under a restart.
- The wrong-meter trace starts on a wrong-but-fresh observation and measures
  one percentage point spent into the reserve. The observing gate has no second
  independent meter for that case. The report does not credit it as a router pass.
- Dec 1 records lack enough synchronized dispatch, process, machine and owner
  events for a continuous all-lane replay. The account replay uses recorded times.
  Scenario times outside the recorded anchors are compressed. Jobs' synthetic costs cannot predict points erased or
  prove a bound on starvation. The measured pre-reset points and the unobserved
  reset result stay separate.
- Gemini's actual shared quota, denial behavior and two-host identity were not
  measured by the simulator. The approved pilot fixture tests a conservative
  shared reservation. It grants no new production route.
- A shadow plan is one independent recommendation per offer. It does not reserve
  capacity across suggestions. A live fake-runner switch and stop drill, then
  shadow-versus-actual receipt matching, remain the shortest end-to-end proof
  for launch, stop delivery and final receipt ownership.

Accepted settings and scope are independent inputs. The account plan owns leave
lines, current tickets own provider orders, and control owns holds. Host slot and
clone limits still read Workshop and machine settings. The fleet needs a
cross-host reconciliation drill before treating a projected absence or stop as
final. Antigravity's Work Desktop login and quota are unavailable in this trace.
