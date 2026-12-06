#!/usr/bin/env python3
"""selftest_work_starters_census.py: the census of the starters of work (rimflow/work_starters.py) is green on this tree,
and red on each planted fault. Offline, no model, no tokens; it reads the source, runs nothing that it reads.

Promise each-starter-of-work-reads-what-binds-it of design/specs/2026-11-29-one-control-store/boundary.md (its test of
that name in selftest_control_settings.py runs this file). Item RIMMANDRAKE_CENSUS_WORK_STARTERS_EACH_READS_WHAT_BINDS_IT.
The case: the test queue's idle filler never read the game work pause and queued one Scarlands test 37 times in two days
(RIMMANDRAKE_BIND_FILLER_TO_GAME_PAUSE_SCARLANDS_RAN_ANYWAY). On the commit before its repair (cfcc983735) this census
reads `testq_idle_filler: is blind to game_pause`; t_the_filler_bug_planted_again_is_red plants that fault again here.

    python3 src/RimMandrake/rimflow/selftest_work_starters_census.py      exit 0 all pass, 1 a fail
    python3 src/RimMandrake/rimflow/selftest_work_starters_census.py --root <tree>/src/RimMandrake
            the instance: the census of this list over another tree (an export of an older commit); exit 1 with each
            fault, 0 none, 2 could not look
"""
import copy
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import work_starters as W  # noqa: E402

FAILS = []
G = W.Graph(W.SRC)          # one graph of this tree; each plant shares its parsed modules
STARTS = {}
REAL_START_CALLS = W.start_calls


def start_calls(g, rel):
    """W.start_calls, once per file text for all censuses of this run: a file that the plant overlays, or whose text
    names an overlaid module, is read again (the rule of Graph(share=)). Each census found the start calls of every
    file again: 46 s of a 64 s run (item RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED)."""
    text = g.text(rel)
    names = {os.path.basename(r)[:-3] for r in g.overlay}
    if rel in g.overlay or text is None or any(n in text for n in names):
        return REAL_START_CALLS(g, rel)
    if (rel, text) not in STARTS:
        STARTS[(rel, text)] = REAL_START_CALLS(g, rel)
    return list(STARTS[(rel, text)])


W.start_calls = start_calls


def census(starters=None, not_starters=None, overlay=None):
    g = W.Graph(W.SRC, overlay=overlay, share=G) if overlay else G
    return W.census(W.SRC, starters=starters, not_starters=not_starters, graph=g)


def has(bad, *words):
    return any(all(w in b for w in words) for b in bad)


def t_the_census_is_green_on_this_tree():
    bad = census()
    assert not bad, "%d faults:\n    %s" % (len(bad), "\n    ".join(bad))
    for name, spec in W.STARTERS.items():
        assert set(spec.get("reads") or {}) | set(spec.get("na") or {}) == set(W.KINDS), name


def t_a_program_that_starts_work_and_is_not_on_the_list_is_red():
    """Each form of a start, in a new file that no starter reaches: a detached launch, a systemd unit start, a test
    queue job, a game launch, and a call of a launch door."""
    plants = {
        "rimflow/new_lane.py": "import sys\n\ndef tick():\n    argv = [sys.executable, 'detached_helper.py', 'launch', "
                               "'--by-program', 'new_lane']\n    return argv\n",
        "rimflow/new_unit.py": "def tick():\n    return ['systemd-run', '--user', '--unit', 'rm-x', 'true']\n",
        "Utils/testq/new_filler.py": "import schema as S\n\ndef fill():\n    return S.make_job('M', {}, 'guard', 'x', 'y')\n",
        "Utils/new_visit.py": "import game_instance\n\ndef visit():\n    return game_instance.launch('ArchSmall')\n",
        "rimflow/new_door.py": "import detached_helper as DH\n\ndef tick():\n    return DH.launch('BENCH', 'X', 'b', 'opus', "
                               "1, 1)\n",
    }
    bad = census(overlay=plants)
    for rel in plants:
        assert has(bad, rel, "no starter on the list reaches it"), "%s was not seen: %r" % (rel, bad)
    # the same files, named as not starters with a reason, are no fault; a stale entry is
    ns = dict(W.NOT_STARTERS, **{rel: "a planted probe" for rel in plants})
    assert not census(not_starters=ns, overlay=plants), "a file named as not a starter is still red"
    bad = census(not_starters=dict(W.NOT_STARTERS, **{"rimflow/cli.py": "planted"}))
    assert has(bad, "NOT_STARTERS names rimflow/cli.py", "no start call"), "a stale entry was not seen: %r" % bad


def t_a_list_entry_that_names_a_reader_the_starter_does_not_call_is_red():
    st = copy.deepcopy(W.STARTERS)
    st["testq_idle_filler"]["na"].pop("account_line")
    st["testq_idle_filler"]["reads"]["account_line"] = "account_plan.launch_gate"     # the filler makes no model call
    bad = census(starters=st)
    assert has(bad, "testq_idle_filler", "blind to account_line", "account_plan.launch_gate"), bad


def t_the_filler_bug_planted_again_is_red():
    """The filler's reading of the game work pause removed (its one path: pipeline_admit.game_pause_text_for), as it was
    before b11afa4be1: the census reads the filler and the fault-window rerun blind to the game work pause."""
    rel = "Utils/testq/pipeline_admit.py"
    text = G.text(rel)
    assert "_game_pause_setting(" in text, "the plant's anchor is gone from %s" % rel
    bad = census(overlay={rel: text.replace("_game_pause_setting(", "_game_pause_setting_gone(")})
    assert has(bad, "testq_idle_filler: is blind to game_pause"), bad
    assert has(bad, "testq_fault_rerun: is blind to game_pause"), bad


def t_a_discarded_raid_reader_reference_is_red():
    rel = "Utils/testq/pipeline_admit.py"
    source = G.text(rel)
    call = "    what = [RP.chain_paused(mod, c) for c in names]"
    assert source.count(call) == 1, rel
    planted = source.replace(call, "    RP.chain_paused\n    what = [None for c in names]")
    bad = census(overlay={rel: planted})
    assert has(bad, "testq_idle_filler: is blind to raid_pause", "raid_pause.chain_paused"), bad


def t_each_entry_says_one_thing_of_each_kind():
    st = copy.deepcopy(W.STARTERS)
    st["red_dispatch"]["na"].pop("host_switch")                                  # neither
    st["quiet_scan"]["na"]["owner_hold"] = "planted"                              # both
    st["ticket_lane"]["reads"]["load_line"] = "list_dispatch.load_now"            # not a reader of the kind
    st["role_schedule"]["na"]["game_pause"] = " "                                 # no reason
    st["follow_through"]["path"] = ["main", "no_such_function"]                   # a path function gone
    bad = census(starters=st)
    assert has(bad, "red_dispatch: says nothing of host_switch"), bad
    assert has(bad, "quiet_scan: owner_hold is both read and does-not-apply"), bad
    assert has(bad, "ticket_lane: list_dispatch.load_now is not a reader of load_line"), bad
    assert has(bad, "role_schedule: game_pause does not apply, with no reason"), bad
    assert has(bad, "follow_through", "no function no_such_function"), bad


def t_a_tree_that_cannot_be_read_is_could_not_look():
    try:
        W.census(os.path.join(W.SRC, "no_such_dir"))
    except W.Unreadable:
        return
    raise AssertionError("a missing tree read as a census")


def instance(root):
    """The census of this list over the tree `root` (`--root`): the replay of an instance, for `rimflow guard`."""
    try:
        bad = W.census(root)
    except W.Unreadable as e:
        print("COULD NOT LOOK %s" % e)
        return 2
    for b in bad:
        print("FAIL " + b)
    print("census of %s: %d faults" % (root, len(bad)))
    return 1 if bad else 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--root"] and len(argv) == 2:
        return instance(argv[1])
    tests = [t_the_census_is_green_on_this_tree,
             t_a_program_that_starts_work_and_is_not_on_the_list_is_red,
             t_a_list_entry_that_names_a_reader_the_starter_does_not_call_is_red,
             t_the_filler_bug_planted_again_is_red,
             t_a_discarded_raid_reader_reference_is_red,
             t_each_entry_says_one_thing_of_each_kind,
             t_a_tree_that_cannot_be_read_is_could_not_look]
    for fn in tests:
        name = fn.__name__[2:]
        try:
            fn()
            print("PASS " + name)
        except Exception as e:  # noqa: BLE001
            FAILS.append(name)
            print("FAIL %s: %s" % (name, e))
            if not isinstance(e, AssertionError):
                traceback.print_exc()
    print("%d/%d" % (len(tests) - len(FAILS), len(tests)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
