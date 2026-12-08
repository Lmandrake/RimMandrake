RESULT: RIMMANDRAKE_ADAPT_ROUTER_SIMULATION_TO_NEW_SHAPES
STATUS: DONE
SUMMARY: The Work Router simulator now runs real bound lanes, shared lane holds, fact-based hand-off records, and the real effort-climb ladder, and offers a day command that compares two settings offline without touching live state.
LANDED: none
ACCEPTANCE: python3 src/RimMandrake/rimflow/selftest_accept_router_sim_shapes.py | RED at 3fb6ef2e21 (7 of 7 scenarios failed before code changes) | GREEN at 3fb6ef2e21 (working tree before outer worker publish; 7 of 7 scenarios passed)
UNIT: src/RimMandrake/rimflow/selftest_router_sim.py::t_sim_runs_the_real_plan_and_lane_code | Simulator executes real work_router.plan, list_dispatch.ready_bundles, list_dispatch.router_reading, list_dispatch.decide, and list_dispatch.lane_hold | RED FIRST: yes
UNIT: src/RimMandrake/rimflow/selftest_router_sim.py::t_sim_end_is_a_real_handoff_record | Simulation.finish builds real hand-off records via detached_helper.end_raw and routes every end outcome through handoff_record.route | RED FIRST: yes
UNIT: src/RimMandrake/rimflow/selftest_router_sim.py::t_sim_climb_is_the_real_ladder | A failed_check end triggers real codex_lane.climb_routed and left_open_continue.climb_for_end against effort.py and never climbs on killed_system | RED FIRST: yes
UNIT: src/RimMandrake/rimflow/selftest_router_sim.py::t_day_command_prints_idle_and_waiting | The router_sim.py day command prints started, landed, failed, waiting, idle machine and account hours, Conductor counts, duplicate starts, and copied logic | RED FIRST: yes
UNIT: src/RimMandrake/rimflow/selftest_router_sim.py::t_sim_never_touches_live_state | Simulation runs never read or write the live ledger, control store, hand-off journal, or Conductor log | RED FIRST: yes
UNIT: src/RimMandrake/rimflow/selftest_router_sim.py::t_each_copy_of_logic_is_named_and_checked | Every logic copy in router_sim.COPIED_LOGIC matches the real production code on a recorded case and catches a planted divergence | RED FIRST: yes
STAYS GREEN: src/RimMandrake/rimflow/selftest_router_sim.py::t_history_checkpoints_use_real_decisions | All 63 pre-existing cases plus 4 new cases in router_sim_cases.json pass with router.binds off
STAYS GREEN: src/RimMandrake/rimflow/selftest_accept_router_sim_shapes.py::copy_matches_live_reading | Real Simulation.capacity stays green after verifying a planted capacity fault turns the check red
PROMISE PAGE: design/specs/2026-12-01-router-simulator/boundary.md | 6
CHANGED: src/RimMandrake/rimflow/router_sim.py | Added bound lanes, lane holds, real hand-off records, real climb execution, the day command, live-store isolation, and logic-copy checks
CHANGED: src/RimMandrake/rimflow/router_sim_cases.json | Added 4 scenarios covering bound-day starts without duplicates, Gemini climb ladder, system-kill non-climb, and bound-versus-unbound day comparison
CHANGED: src/RimMandrake/rimflow/selftest_router_sim.py | Added 6 unit tests matching the 6 new promises in boundary.md
CHANGED: src/RimMandrake/rimflow/selftest_accept_router_sim_shapes.py | Created acceptance test covering all 7 scenarios of RIMMANDRAKE_ADAPT_ROUTER_SIMULATION_TO_NEW_SHAPES
CHANGED: design/specs/2026-12-01-router-simulator/boundary.md | Added the 6 new simulator promises to the PROMISES section
CHANGED: src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_accept_router_sim_shapes.py.json | Registered selftest_accept_router_sim_shapes.py with explicit input paths via shared_lists.py add-test
SWITCH: none
LIVE: none
NOT SEEN LIVE: Comparing two settings on a full recorded production day trace from Archmagi | READ IT WITH: python3 src/RimMandrake/rimflow/router_sim.py day sim-compare-bound-vs-unbound --set router.binds=true
UNTESTED: Running selftest_router_sim.py under Linux cgroup v2 and rm_preload.so syscall tracing on Archmagi (macOS has no cgroup v2 or Linux SYS_getcwd preload headers)
DIFFERENT FROM THE TICKET: The ticket named 56 present cases in router_sim_cases.json, whereas main already held 63 cases (plus 4 new cases added here, 67 total); all_present_cases_still_pass runs every case in router_sim_cases.json. The Work Desktop worker rules prohibit committing, pushing, or running ./publish inside this session, so LANDED reads none until the outer worker lands the working tree.
FRESH READ: NOT RUN: the outer Work Desktop worker runs the blind fresh read before publishing the working tree with PUBLISH_INLINE=1 ./publish
IF IT BREAKS: The router_sim.py day command fails to open control.db on a host without a live store or prints stale-meter waits unexpectedly | LOOK AT: src/RimMandrake/rimflow/router_sim.py (_sim_load_cfg, Simulation.tick, Simulation.snapshot) and revert the landing commit
IF IT BREAKS: A climbed job stops with climb_tried conflict or fails to advance to the next provider in simulation | LOOK AT: src/RimMandrake/rimflow/router_sim.py (Simulation._build_lane_inputs, Simulation._make_handoff_record, Simulation._run_climb) and src/RimMandrake/rimflow/list_dispatch.py (climb_state)
NEXT: The outer Work Desktop worker runs the hands_off.txt check, the blind fresh read, and PUBLISH_INLINE=1 ./publish to land these files on origin/main
