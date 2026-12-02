# Offline Account-Plan Double-Switch Simulator — Pre-Fix vs Post-Fix Report

**Date:** 2026-12-02 (Pacific)  
**Pre-fix baseline:** `origin/main` (`6e5066f640`)  
**Post-fix branch:** `outside-review/acct-request-refire` (fixes `RIMMANDRAKE_CLOSE_SWITCH_REQUEST_ONCE_MET_OLD_ONE_REFIRED`)  
**Code under test:** `src/RimMandrake/Utils/account_plan.py` (`decide`, `open_requests`, `change_of`, `legacy_view`, `_close_met_requests`) + `src/RimMandrake/Utils/account_actuator.py` (`pull_waits`, `manual_switch`)  
**Simulator harness:** `/Users/mandrake/.gemini/antigravity-cli/brain/ca9605d1-4487-4f95-ba9b-22abf10fd2fc/scratch/double_switch_sim.py` (offline, fake clock, deterministic 300 s timed passes around a `Wed Dec 02 12:00 PM PST` reset window, zero live reads or writes).

---

## 1. Executive Summary `[measured]`

| Suite | Total Scenarios | Pre-Fix (`origin/main`) Double-Switch (`<= 3600 s`) | Post-Fix (`outside-review/acct-request-refire`) Double-Switch (`<= 3600 s`) | Eliminated by Fix | Notes |
|---|---:|---:|---:|---:|---|
| Targeted Scenarios (`T01`–`T25` + `M1`–`M3`) | 28 | 19 | 10 | 10 | 10/10 met-request & multi-request refire bugs eliminated (incl. `T08` unlogged move) |
| Cartesian Grid Sweep (`BASE`/`OPEN` × 3 live × 4 reset configs × 5 request patterns × 2 holds × 3 pins × 2 burns) | 1,440 | 599 | 219 | **395** | 15 grid scenarios moved 1→2 switches because fixing dead old requests **unstarved** newer operator requests (not regressions; see §3) |

### Key Conclusions `[measured]`
1. **Our surgical fix eliminates 100% of met-request and superseded-request refires** (395 grid scenarios + 10 targeted scenarios, including the exact `2026-12-02 12:11:08 PM PST` production fault, 1h `--now` expiry inside an older 24h request, single met requests followed by account-end / reset / hand-switch / rescue / unlogged credential move, and multi-request hold-release bounces).
2. **Bonus bug fixed:** On `origin/main`, an unclosed old request targeting an unavailable account sat at index 0 of `open_requests()` and caused `decide()` (`for q in open_requests(plan, f): if not ok: return normal`) to **starve** any newer operator request behind it (15 grid scenarios). Superseding older requests fixes that starvation.
3. **Five distinct non-operator-double-command mechanisms STILL can switch twice within one hour (`<= 3600 s`) on post-fix code** (all `[measured]` below with exact timestamps, inputs, code lines, and smallest fixes):
   - **F1 (Bug — 5 min reversal):** `commanded()` drops rescue protection if a slow arm causes a commanded switch to land `>= req.ends` (`dt = 300 s`).
   - **F2 (Window-close bounce — 20–55 min):** `BASE` plan switches INTO `steven` right before `hours_since_reset <= 48` expires, then immediately switches OUT at `rl is None` (`dt = 1200–3300 s`, 56 grid hits across `account_end`, `rescue`, and `request`).
   - **F3 (No post-switch rescue cooldown — 15–40 min):** `account_end` or `rescue` lands on `system` minutes before `steven`'s noon reset opens its 48 h window (or `pin` expires), then `rescue` immediately switches `system -> steven` even though `steven` still has ~48 h left (`dt = 900–2400 s`).
   - **F4 (Thin target burn-out — 35–40 min):** Fixed `entry_line` (`warn + entry_margin_pct = 5%`) ignores `burn_h`; at `8%/h`, a target at `5.5–6.0%` enters and burns to `1%` inside 40 minutes (`dt = 2100–2400 s`).
   - **F5 (Expiring temporary line — 30 min):** `take(a)` evaluates `line_of_step` only at `now`, switching into an account whose temporary `--until 12:00` line expires 30 min later and snaps above its current level (`dt = 1800 s`).

---

## 2. Double-Switches Eliminated by `outside-review/acct-request-refire` `[measured]`

Every request-refire sequence reproduced on `origin/main` is eliminated (`post = 0` double-switches, `post = 0` refires):

| ID | Scenario | Pre-Fix (`origin/main`) Measured Sequence | `dt` | Post-Fix |
|---|---|---|---:|---|
| `T01` | **Production fault (`2026-12-02 12:11 PM`):** raw plan with `req(steven)` at `Dec 01 1:55 PM` (already live, no switch logged) + newer `req(system)` at `Dec 02 11:50 AM` | `11:00 AM steven->system` (rescue) -> `11:05 AM system->steven` (old `Dec 01 1:55 PM` req refired!) -> `11:50 AM steven->system` (`req(system)`) | `300 s`, `2700 s` | **0** (1 switch total) |
| `T02` | Same via CLI `./acct switch steven` (`11:00`) then `./acct switch system` (`11:50`) | `11:00 AM steven->system` -> `11:05 AM system->steven` (old req) -> `11:50 AM steven->system` | `300 s`, `2700 s` | **0** (older req `ends` clamped to `11:50`) |
| `T03` | Two pending raw requests from third account (`lukas` live, runs busy until noon): `req(steven, 11:30)` + `req(system, 11:45)` | `12:00 PM lukas->steven` (`r1`) -> `12:05 PM steven->system` (`r2`) | `300 s` | **0** (direct `12:00 PM lukas->system`) |
| `T04` | Old 24 h `req(steven, 11:00)` + newer 1 h `--now` `req(system, 11:30, ends=12:30)` | `11:30 AM steven->system` -> `11:35 AM system->steven` (and even after `12:30` expiry, `steven` stayed armed) | `300 s` | **0** (even after `12:30` expiry) |
| `T05` | Single met `req(steven, 11:00)` -> `steven` hits 52% line -> `steven` resets at noon | `11:25 AM steven->lukas` (52% line) -> `12:00 PM lukas->steven` (old req refired on refill!) | `2100 s` | **0** (`from: steven` + `closed_requests`) |
| `T06` | Single met `req(steven, 11:00)` -> operator hand-switches `steven->system` at `11:50 AM` | `11:50 AM steven->system` (hand) -> `11:50 AM system->steven` (old req immediately undid hand switch!) | `0 s` | **0** |
| `T07` | Single met `req(lukas, 11:00)` -> rescue switches `lukas->steven` at `11:00 AM` | `11:00 AM lukas->steven` (rescue) -> `11:05 AM steven->lukas` (old req fought rescue!) | `300 s` | **0** |
| `T08` | Single met `req(steven, 11:00)` -> unlogged live move to `system` at `11:50 AM` (`switches=[]`) | `11:50 AM system->steven` (refired because no switch in log) | n/a (1 unwanted switch) | **0** (`closed_requests` in `state.json`) |
| `T09` | Hold `11:00–12:00` lifted with two queued raw requests `req(steven, 11:20)` + `req(system, 11:40)` | `12:00 PM lukas->steven` -> `12:05 PM steven->system` | `300 s` | **0** (direct `12:00 PM lukas->system`) |
| `T22` | Combined hold (`11:00–11:30`) + pin (`system`) + noon reset + two standing requests (`steven` already live + `system`) | `11:30 AM steven->system` -> `11:35 AM system->steven` | `300 s` | **0** |
| `T23` | Two raw requests stamped in the same second (`11:30:00`) | `11:30 AM steven->system` -> `11:35 AM system->steven` | `300 s` | **0** (list-order tiebreak picks newer index) |

---

## 3. Cartesian Grid Breakdown (1,440 Scenarios) `[measured]`

| Cause Pair (`sw1 -> sw2` within `<= 3600 s`) | Pre-Fix Count | Post-Fix Count | Delta | Classification |
|---|---:|---:|---:|---|
| `request -> request` | 417 | 89 | **-328** | Eliminated all refires/two-queued bounces; remaining 89 are staggered distinct requests (`r0` at `11:20`, `r1` at `11:40`) |
| `rescue -> request` | 140 | 40 | **-100** | Eliminated old met-request fighting rescue; remaining 40 are new requests arriving after an earlier rescue |
| `request -> window_closed(rl=None)` | 41 | 26 | **-15** | Remaining 26 = **Finding F2** (switching into `steven` right before its 48 h window closes) |
| `account_end(line) -> request` | 38 | 23 | **-15** | Remaining 23 = account finishes, then a waiting request becomes eligible at noon reset (e.g. `G0553`) |
| `window_closed(rl=None) -> request` | 30 | 21 | **-9** | Remaining 21 = `steven` window closes at `11:00`, then newer request arrives at `11:30` |
| `account_end(line) -> window_closed(rl=None)` | 22 | 22 | 0 | **Finding F2** |
| `rescue -> window_closed(rl=None)` | 7 | 8 | +1 | **Finding F2** (1 scenario unstarved by removing dead req) |
| `account_end(line) -> rescue` | 3 | 6 | +3 | **Finding F3** (3 scenarios unstarved by removing dead req) |

**Why 15 scenarios appeared only in post-fix (`G0193`, `G0554`, `G1334`, etc.):**  
In `G0193` (`BASE`, `steven` live, `r0(steven, 10:00)`, `r1(system, 11:30)`), `steven` exited at `11:00 AM` (`steven -> lukas`). At `11:30 AM`, `r1(system)` started. On `origin/main`, `open_requests()` returned `[r0(steven), r1(system)]`, and `decide()` checked only `r0(steven)` (`steven` unavailable -> returned `normal`), **starving `r1(system)` forever**. Post-fix ends `r0` when `r1` starts, so `r1(system)` executes at `11:30 AM` as commanded.

---

## 4. Remaining Sequences That STILL Switch Twice Within 1 Hour (Post-Fix) `[measured]`

### F1. `commanded()` Drops Protection When Slow Arm Lands Past `req.ends` (`dt = 300 s` — 5 min reversal)
- **Measured scenario:** `T17_commanded_switch_lands_past_req_ends_rescue_reverses`
- **Inputs:** `OPEN` plan, `steven` live (`90%`, reset `+15 h`), `system` (`3%`, `+100 h`), `lukas` (`60%`, `+150 h`), `burn_h = 4.0`, `req(lukas, at=11:00:00, ends=12:00:00, now=True)`, `arm_delay_s = 20 s`.
- **Measured sequence:**
  1. `Wed Dec 02 11:59:50 AM PST` (decided) -> `12:00:10 PM PST` (landed): `steven -> lukas` (`requested at Wed Dec 02 11:00 AM PST: switch to lukas`).
  2. `Wed Dec 02 12:05:00 PM PST` (**`dt = 300 s`**): `lukas -> steven` (`rescue: leaving lukas for steven now betters the week ahead by 117 points`).
- **Root cause (`account_plan.py` line 1396):** `commanded()` checks `stamp(q["at"]) <= stamp_or(log[-1].get("ts"), 0) < stamp(q["ends"])`. Because `arm` took 20 s, `log[-1]["ts"]` (`12:00:10`) was `>= q["ends"]` (`12:00:00`), so `commanded()` returned `False` and rescue immediately undid the operator's switch on the very next pass.
- **Smallest fix:** In `commanded()`, check the switch against `stamp(q["ends"]) + ACT.STALE_PENDING_S` (or compare the matching `markers` entry's `at` timestamp against `q["ends"]`) so a switch begun inside `[at, ends)` retains `commanded()` protection if arm/use finishes slightly after `ends`.

### F2. Switching INTO `steven` Shortly Before Its `hours_since_reset <= 48` Window Closes (`dt = 1200–3300 s`)
- **Measured scenarios:** `T10` (`dt = 2100 s`), `T13` (`dt = 2100 s`), `T18` (`dt = 1800 s`), plus 56 grid scenarios (`G0604`, `G0364`, `G0373`).
- **Inputs (`T10` / `BASE`):** `lukas` live (`3%`, reset `+150 h`), `steven` (`80%`, reset `NOON + 120 h` so `hours_since_reset = 47.5 h` at `11:30 AM` and `48.08 h` at `12:05 PM`), `system` (`80%`, reset `+140 h`), `burn_h = 4.0`.
- **Measured sequences:**
  - `T10` (`account_end -> window_closed`, **`dt = 2100 s`**): `11:30 AM lukas -> steven` (`lukas at 1%`) ==> `12:05 PM steven -> system` (`no step uses steven now`).
  - `T13` (`pin expires -> rescue -> window_closed`, **`dt = 2100 s`**, `burn_h = 20.0`): `11:30 AM lukas -> steven` (`rescue: +34 pts`) ==> `12:05 PM steven -> system` (`no step uses steven now`).
  - `T18` (`hold lifted -> drain -> account_end -> window_closed`, **`dt = 1800 s`**): `11:35 AM lukas -> steven` ==> `12:05 PM steven -> system`.
  - `G0364` (`pin expires -> rescue -> window_closed`, **`dt = 1200 s`**, `burn_h = 12.0`): `11:45 AM system -> steven` (`rescue: +6 pts`) ==> `12:05 PM steven -> system`.
- **Root cause (`account_plan.py` lines 1427–1445 `take()`):** `take(a)` only checks whether `rule_of(plan, a, env)` is non-None at `now`. It does not check whether `when` (such as `hours_since_reset <= 48`) closes within the next hour. (Even a `pin` on `steven` does not prevent exit when `rl is None`, `T24`.)
- **Smallest fix:** In `take(a)` (or when choosing among multiple `can` accounts when `burn_h` is known/unknown), require non-last-resort targets with a `when` guard to remain alive at `now + 3600` (or penalize entering a step whose `when` expires inside 1 h unless no other account can take over).

### F3. No Post-Switch Cooldown on Non-Urgent Rescues (`dt = 900–2400 s`)
- **Measured scenarios:** `T12` (`dt = 1200 s`), `G0541` (`dt = 900 s`), `M_account_end_to_pinned_system_then_pin_expires` (`dt = 1800 s`), and `M_double_rescue_moderate_burn` (`rescue -> rescue`, `dt = 2400 s`).
- **Inputs (`T12` / `BASE`):** `lukas` live (`2%`, reset `+160 h`), `system` (`95%`, reset `+150 h`), `steven` (`98%`, resets at `12:00 PM` so outside 48 h window until noon), `burn_h = 1.5`.
- **Measured sequences:**
  - `T12` (`account_end -> rescue`, **`dt = 1200 s`**): `11:40 AM lukas -> system` (`lukas at 1%`) ==> `12:00 PM system -> steven` (`rescue: +90 pts`, right when `steven` resets and enters a brand-new 48 h window!).
  - `M_double_rescue_moderate_burn` (`rescue -> rescue`, **`dt = 2400 s`**, `burn_h = 2.0`, `lukas` pinned until `11:20 AM`, `system` resets `16:00`, `steven` resets `12:00`): `11:20 AM lukas -> system` (`rescue: +15.7 pts`) ==> `12:00 PM system -> steven` (`rescue: +74 pts`).
  - `M_account_end_to_pinned_system_then_pin_expires` (`account_end -> pin expires -> rescue`, **`dt = 1800 s`**): `11:40 AM lukas -> system` (pinned until `12:10`) ==> `12:10 PM system -> steven` (`rescue: +90 pts`).
- **Root cause (`account_plan.py` lines 1660–1675):** `decide()` blocks rescue after a `hand` or `commanded` switch, or during a `pin`, but imposes **zero cooldown after an automatic switch** — even when the rescue target (`steven`) still has **48 hours** of window left!
- **Smallest fix:** Suppress a rescue switch (`under=False`) when the last switch in `f["switches"]` occurred `< 3600 s` ago AND the rescue target's reset / window-end is still `> 2 h` away (so urgent resets still rescue, while freshly-opened 48 h windows wait 1 h to avoid back-to-back fleet cache wipes).

### F4. Thin Target Just Above `entry_line` Burns Out Inside 1 Hour (`dt = 2100–2400 s`)
- **Measured scenarios:** `T15` (`dt = 2400 s`), `T21` (`dt = 2100 s`).
- **Inputs (`T15` / `BASE`):** `lukas` live (`5%`, resets at `12:00 PM`), `system` (`6.0%`, `leave = 1%`, `warn = 3%`, `entry_line = 5%`, reset `+120 h`), `steven` (`50%`, outside window), `burn_h = 8.0`.
- **Measured sequences:**
  - `T15` (`account_end -> account_end`, **`dt = 2400 s`**): `11:30 AM lukas -> system` (`6% > 5% entry_line`) ==> `12:10 PM system -> lukas` (`system` hit `0.7%`; `lukas` refilled to `100%` at noon).
  - `T21` (`request -> account_end`, **`dt = 2100 s`**): `11:30 AM lukas -> system` (requested at `5.5%`) ==> `12:05 PM system -> lukas` (`system` hit `0.8%`).
- **Root cause (`account_plan.py` line 1131 `entry_line()`):** `entry_line` adds a fixed `entry_margin_pct` (`2%`) above `warning_line` regardless of `burn_h`. At `8%/h`, `5.5%` is only ~34 min of runway before hitting `1%`.
- **Smallest fix:** Keep `entry_line` for last-resort fallback, or add a burn-scaled floor (`max(N["entry_margin_pct"], 0.5 * rate)` when `rate` is measured and another healthier target exists), plus a CLI warning on `./acct switch` when target runway `< 1 h`.

### F5. Expiring Temporary Line (`--until 12:00`) Snaps Above Current Level (`dt = 1800 s`)
- **Measured scenario:** `M_temp_line_expiry_at_noon`
- **Inputs (`TEMP_LINE`):** `system` has temporary step `leave = 5%` with `ends = 12:00 PM` over standing step `leave = 50%`, `system` at `40%`; `lukas` live (`3%`); `steven` resets at `12:00 PM` (outside window until noon); `burn_h = 4.0`.
- **Measured sequence:**
  1. `Wed Dec 02 11:30 AM PST`: `lukas -> system` (`lukas at 1%`; `system` at `40% > 5%`).
  2. `Wed Dec 02 12:00 PM PST` (**`dt = 1800 s`**): `system -> steven` (`system at 38% is at its 50% line` after temporary step expired).
- **Root cause (`account_plan.py` line 1435 `take()`):** `take(a)` evaluates `rule_of(plan, a, env)` only at `now`, without checking whether the winning step expires inside 1 h and falls back to a higher standing line already above `left`.
- **Smallest fix:** When evaluating `can` (if another non-expiring target exists), check `rule_of` at `now + 3600` (or prefer targets whose line does not jump above their current level within 1 h). Note: when `system` is the *only* eligible target at `11:30 AM`, switching to `system` for 30 min beats stopping the fleet; this is only avoidable when another healthy account is available or the operator sets `--until` to align with a reset.

### Expected / Operator-Triggered Double-Switches (Not Bugs)
- **Staggered distinct operator requests (`T20`, Grid `request -> request` [89], `rescue -> request` [40], `window_closed -> request` [21], `account_end -> request` [23]):**
  - Example `T20`: operator runs `./acct switch steven --now` at `11:30 AM` (`lukas -> steven`), then `./acct switch system --now` at `11:50 AM` (`steven -> system`, `dt = 1200 s`).
  - Example `G0553` (`account_end -> request`, `dt = 900 s`): operator queues `switch steven` at `11:30 AM` while `steven` is outside its window waiting for its noon reset; at `11:45 AM`, `lukas` finishes and moves to `system`; at `12:00 PM`, `steven` resets and the waiting request moves `system -> steven`. Both switches honor explicit operator intent.
