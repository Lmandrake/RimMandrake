# Re-measure of the claims that the pick rests on

Done on Sun 2026-11-29, 6:37 PM to 6:46 PM PST, after the two GPT passes. Each starred claim of `01-design.md` §8 was
measured again by another method, and each claim that the review disputed was checked. Nothing was changed.

| claim | pass 1 said | new value and method | moved |
|---|---|---|---|
| Every launch of both pipelines is admitted through the store, on Archmagi | 13 callers of `launch_unit`; 1,991 runs, all with host Archmagi | The store's own test holds this: `selftest_control.py` case `sites` ("every systemd-run call site goes through launch_unit, and a mutant launcher turns it red"). Its last green run at the door was 5:50 PM PST 2026-11-29 (door read record). A count of callers cannot prove that no launch goes around; the test can | no; the evidence is stronger |
| The store holds 1,988 runs / 1,991 runs | both figures | Two reads, 6:16 PM and 6:40 PM PST. Three runs were admitted between them | no; explained |
| A test process cannot read the live store | "measured" | Narrower: a test that calls `control.db_path()` gets its own store. A test that opens the live file by its path, or starts a child with another environment, is not stopped by anything | yes: the claim is now "the store's accessor isolates tests" |
| Steering acts through files are under 3 a day | 37 in 14 days | 37 / 14 = 2.64 a day; 31 / 11 = 2.82 a day in the store's own 11 days. These are file changes in the files of the two pipelines and their side lanes. 15 schedule changes and 39 Operations changes are new list rows and are not counted | no |
| The files of group 1 carry "all but 11" of the 37 | 26 | 24: `list_dispatch.json` 13, `maturation_dispatch.json` 7, `mod_owner_hold.json` 3, `host_work_switch.json` 1. With `red_dispatch.json` and `quiet_scan.json`: 26. The other 11: 9 on a file that was deleted on 2026-11-27, 2 on `testing_policy.json` | yes: 24, or 26 with two more files |
| A settings line selects 125 to 216 pipeline tests | one range | Two different things. One settings file alone: 113 to 127 tests, computed. A real commit of one settings line with `CLAUDE.md` and ledger lines: 216 and 173 tests, measured (4:21 PM and 4:50 PM PST 2026-11-29). The same mix computed at `6e220c9c91`: 172. Computed and measured agree | yes: stated apart |
| 31 tests read `list_dispatch.json` | "only 31 really read it" | 31 tests read it in their last green run. A branch that did not run is not in a read record, so 31 is a lower bound of the tests that can read it | yes: a lower bound |
| Settings files cause at most 2% of the refusals | "at most 2%" | 2 of the 337 refusals seen were about a settings file (0.6%): one conflict, one pinned value. The search is a floor, so the true share is UNMEASURED | yes: "2 of 337 seen", no upper bound |
| The SteveDesktop side reads holds, the advancing list and the work switch from its clone | measured | The code that runs there names those files (a literal search). When each read happens, and how old the clone is then, is UNMEASURED | yes: narrower |
| An SSH round trip between the machines is about 2 s | one way | Archmagi to SteveDesktop: 1.70 to 2.05 s (Windows name, 3 calls) and 0.43 to 0.47 s (WSL name, 2 calls). SteveDesktop to Archmagi's Windows host: refused, "Permission denied (publickey)". SteveDesktop to Archmagi's WSL host (`archmagi-wsl`, Tailscale SSH): answered on 2026-11-30 (`conflicts_remeasure.md` §5) | yes: Archmagi can push to SteveDesktop today, and SteveDesktop can reach Archmagi's WSL host |
| Splitting the shared lists removes most conflicts | assumed | Of the 101 conflict refusals: 54 name a generated file, a shared list or a shared append file (alone or with other paths); 25 name code only; 9 text only; 1 a settings file; 5 could not be read; 7 other mixes. So up to about half, not most | yes: "up to about half" |
| Option B costs 8 to 18 million; option C 50 to 100 million | estimates | From the stated basis: B, 3 to 5 build runs and 2 reads: 8.4 to 19.9 million. C, 18 to 30 build runs and 8 reads: 45.6 to 114.6 million | yes: restated from the basis |

## The review's findings, each with its status

| finding | status | what changed |
|---|---|---|
| 1. Option A needs rules across settings, writes that name the revision they expect, backup and restore, and old clones that read a newer store | accepted as judgment | added to option A as cost and risk |
| 2. Option B fails the no-publish need; a union merge does not order two acts on one setting | confirmed by logic | stated in option B |
| 3. Option C bundles three separate decisions | accepted as judgment | option C says so; the narrow part (one read path for the second machine) is in option A |
| 4. Cost arithmetic of B and C; group 1 covers 24, not 26 | confirmed, recomputed above | fixed |
| 5. The reviewer could not see its blind answer | confirmed (each consult is fresh) | compared by hand |
| 7. Reject the rule that a reader seeds a missing row | accepted; it also matches the brief's rule that no run falls back to a default | the rule is removed: a missing row is a stop that names the setting and the repair command; rows are written only by an explicit, recorded migration step |
| 8. One coherent snapshot with its revision, not one SSH call per setting | accepted | the second machine reads one snapshot with a revision and a time |
| 9. The git file of current values can miss a change between two exports | confirmed by logic | history in git is the act file, which holds every act; the values file is a view |
| 10. 1,988 against 1,991 | explained above | a note in `census.md` |
| 13, 14, 15 | confirmed above | fixed |
| 16. The flag for live reads helps only where code honours it | accepted | the remedy names the readers it covers and says the rest is unmeasured |
| 17. Read records miss branches that did not run; renewing them can lose the race | accepted as judgment | the remedy is stated as a trial with a measure |
| 18. Splitting lists is not shown to replace an integration lane | confirmed: about half of the conflicts | the lane decision stays open until the conflicts are measured again |
| 19. Repair only what is mechanical; keep the commit and report the rest | accepted | the fifth remedy is restated |
| 20. Pick: option A, groups 1 then 2, with the door work beside it. The change that matters most: no reader-triggered seeding | agrees with pass 1, with that change | taken |
