#!/usr/bin/env python3
"""Selftest: the Test Pilot rule (testpilot_route.py). The ledger events are replayed by the real model, so the rule is
tested against the Run and Item it meets in production. The threshold is checked on both sides (2 stays, 3 routes),
and the Dispatcher half is checked from a `next --peek` text to the words FOUNDRY receives.

    python3 src/RimMandrake/rimflow/selftest_testpilot_route.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from rimflow import control, dispatcher, model, testpilot_route as R    # noqa: E402
import selftest_built as sb                                             # noqa: E402

PASS, FAIL = [], []
IT = "CAUSEWAY_FIX_THE_LIP"
DIAG = "CAUSEWAY_DIAGNOSE_THE_LIP"


class Log(object):
    """A ledger under construction: each method appends one real event."""

    def __init__(self, iid=IT):
        self.iid = iid
        self.evs = sb.filed("FOUNDRY", iid, 0)

    def add(self, verb, **kw):
        self.evs.append(sb.ev(len(self.evs) + 2, kw.pop("seat", "FOUNDRY"), verb, self.iid, **kw))
        return self

    def runs(self, *results, config="c1"):
        for r in results:
            self.add("verify", config=config, result=r, evidence="e.txt", sha="a" * 12)
        return self

    def note(self, text):
        return self.add("note", text=text)

    def verdict(self):
        return R.judge(model.replay(self.evs).items[self.iid], self.evs)


def kind(v):
    return v and v["kind"]


def t_threshold_two_stays_three_routes():
    assert Log().runs("fail", "partial").verdict() is None, "two misses are still worth a retest"
    v = Log().runs("fail", "partial", "fail").verdict()
    assert kind(v) == "streak" and "3 non-pass" in v["why"] and "UNMEASURED" not in v["why"], (
        "three misses route, fail and partial alike: %r" % v)


def t_an_unmeasured_run_is_in_no_pilot_streak():
    """an-unmeasured-run-is-in-no-pilot-streak (failure_class): a run whose outcome is not the work's own neither counts
    nor ends a streak; a run with no outcome counts as before."""
    def look(log, outcome, result="partial"):
        return log.add("verify", config="c1", result=result, evidence="e.txt", sha="a" * 12, outcome=outcome)
    log = Log()
    for w in ("COULD NOT LOOK", "ENVIRONMENT FAULT", "KILLED", "a word nobody knows"):
        look(log, w)
    assert log.verdict() is None, "four runs nobody could measure are no streak: %r" % log.verdict()
    log = Log().runs("fail", "fail")
    look(log, "COULD NOT LOOK")
    assert log.verdict() is None, "two fails and one unmeasured run are two: %r" % log.verdict()
    v = log.runs("fail").verdict()
    assert kind(v) == "streak" and "3 non-pass" in v["why"] and "1 COULD NOT LOOK" in v["why"], (
        "the third fail routes, and the run left out is named: %r" % v)
    log = Log().runs("fail", "fail")
    look(log, "COULD NOT LOOK", "pass")
    v = log.runs("fail").verdict()
    assert kind(v) == "streak" and "3 non-pass" in v["why"] and "1 COULD NOT LOOK" in v["why"], (
        "an unmeasured pass cannot reset two measured failures: %r" % v)
    log = Log().runs("fail", "fail")
    assert kind(look(log, "MOD FAILURE", "fail").verdict()) == "streak", "an outcome that is the work's own counts"


def t_the_number_is_the_measured_one():
    assert R.STREAK == 3, "changing the threshold means re-measuring it from the ledger; see the module docstring"


def t_a_pass_resets_the_count():
    assert Log().runs("fail", "fail", "fail", "pass").verdict() is None, "a green run ends the streak"
    assert kind(Log().runs("fail", "fail", "pass", "fail", "fail", "fail").verdict()) == "streak", "a new streak counts"


def t_one_config_failing_behind_another_passing_still_routes():
    log = Log().runs("fail", config="a").runs("pass", config="b").runs("fail", config="a").runs("pass", config="b")
    v = log.runs("fail", config="a").verdict()
    assert kind(v) == "streak" and "on a" in v["why"], "the item never streaks, config a does: %r" % v


class Run(object):
    def __init__(self, criterion, config, result):
        self.criterion, self.config, self.result = criterion, config, result


def worst(*rows):
    return R.streaks([Run(*row) for row in rows])[1]


def t_a_config_streak_survives_its_runs_having_criteria():
    n = worst(("a", "c1", "fail"), ("x", "c2", "pass"), ("b", "c1", "fail"), ("y", "c2", "pass"), ("c", "c1", "fail"))
    assert n == 3, "three misses in config c1 under three different criteria: %r" % n


def t_a_criterion_and_a_config_of_one_name_count_apart():
    n = worst(("c1", "c2", "fail"), ("x", "c3", "pass"), (None, "c1", "fail"), ("x", "c3", "pass"), ("c1", "c2", "fail"))
    assert n == 2, "criterion c1 and config c2 have two misses each, config c1 one: %r" % n


def t_a_sitting_restarts_the_count_and_fresh_misses_send_it_back():
    log = Log().runs("fail", "fail", "fail").note(R.SAT + ": cause found, abc123")
    assert log.verdict() is None, "the pilot's finding gets its fix and retest"
    assert log.runs("fail", "fail").verdict() is None, "two misses after a sitting are still only two"
    assert kind(log.runs("fail").verdict()) == "streak", "three fresh misses go back to a pilot"


def t_blocked_owner_and_closed_never_route():
    blocked = Log().runs("fail", "fail", "fail").add("block", reason="x", seat="OWNER")
    assert model.replay(blocked.evs).items[IT].blocked, "the block event did not land, so this case proves nothing"
    assert blocked.verdict() is None, "blocked"
    assert Log().runs("fail", "fail", "fail").add("needs", to="owner", seat="BENCH").verdict() is None, "needs owner is his look"
    closed = Log().runs("fail", "fail", "fail").add("drop", reason="x", why="x", seat="OWNER")
    assert model.replay(closed.evs).items[IT].state not in model.OPEN_STATES, "the drop did not land: proves nothing"
    assert closed.verdict() is None, "closed"


def t_an_art_verdict_never_routes():
    assert Log("RIVER_WEIR_ART_JUDGE_SQUINTS").runs("fail", "fail", "fail").verdict() is None, "JUDGE is not a debug"


def t_a_lane_pause_is_not_a_test():
    assert Log().runs("fail", "fail", "fail", config="steve-lane").verdict() is None, "steve-lane records pauses"


def t_a_seat_can_ask_for_live_observation():
    log = Log().note(R.WANTED + ": only shows live")
    assert kind(log.verdict()) == "wanted", "a wanted note routes with no runs at all"
    assert log.note(R.SAT + ": seen").verdict() is None, "a sitting answers it"
    assert Log().note("a note that mentions " + R.WANTED).verdict() is None, "the marker must start the note"


def t_a_live_diagnose_routes_once():
    log = Log(DIAG).add("needs", to="bridge", seat="BENCH")
    assert kind(log.verdict()) == "diagnose", "a DIAGNOSE on the live game goes to a pilot first"
    assert log.note(R.SAT + ": done").verdict() is None, "and is cleared by the sitting"
    assert Log(DIAG).verdict() is None, "an offline DIAGNOSE stays with its seat"


def t_host_prefers_steve_then_archmagi_then_nothing():
    assert R.pick_host({"stevedesktop": "FREE", "archmagi": "FREE"}) == "stevedesktop", "Steve's game is ours"
    assert R.pick_host({"stevedesktop": "HELD", "archmagi": "FREE"}) == "archmagi", "a busy lane falls to Archmagi"
    assert R.pick_host({"stevedesktop": None, "archmagi": "STALE"}) == "archmagi", "an unreachable host is not picked"
    assert R.pick_host({"stevedesktop": "HELD", "archmagi": "HELD"}) is None, "both held means wait, never force"


def t_read_statuses_survives_an_unreachable_steve():
    class Guard(object):
        @staticmethod
        def status():
            return {"state": "HELD"}

        @staticmethod
        def remote(host, args, timeout=0):
            return 255, "ssh: no route"
    assert R.read_statuses(Guard) == {"archmagi": "HELD", "stevedesktop": None}, "ssh failure reads as unknown"


def t_each_host_brief_carries_its_own_take():
    v = {"id": IT, "kind": "streak", "why": "3 non-pass runs in a row"}
    steve, arch = R.brief(v, "stevedesktop"), R.brief(v, "archmagi")
    assert "--host stevedesktop" in steve and "from a run's own clone there" in steve and "rm-testpilot" in steve, steve
    assert "--host archmagi" in arch and "--idle-ok" in arch and R.SAT in arch, arch


def t_brief_never_asks_to_restore_modsconfig():
    # CLAUDE.md §Facts you cannot guess / standing_rulings.md (owner 2026-10-24): never restore the owner's mod list.
    v = {"id": IT, "kind": "streak", "why": "3 non-pass runs in a row"}
    for host in ("archmagi", "stevedesktop", None):
        b = R.brief(v, host)
        low = b.lower()
        assert "back up modsconfig" not in low and "modsconfig backup and restore" not in low and "restore it with the game down" not in low, (
            "host=%r brief still asks to restore ModsConfig.xml: %s" % (host, b))
    assert "never restore" in R.brief(v, "archmagi").lower(), "archmagi note must state never restore"


def t_brief_carries_the_exploration_pass():
    # TEST_PILOT_WIDEN_PAST_THE_CHECKLIST (owner 2026-11-04): explore after the item, file surprises as checkable events
    v = {"id": IT, "kind": "streak", "why": "3 non-pass runs in a row"}
    for host in R.HOSTS:
        b = R.brief(v, host)
        assert b.index("Read first") < b.index(R.EXPLORE) < b.index("End:"), "the item first, then explore, then end"
        for want in ("never a reload", "HARNESS / SITE is a full result", "Neighbour expectations", "swim",
                     "EXPECTATION", "search src/", "~%d new items" % R.EXPLORE_MAX_FILED, "no fullscreen or focus",
                     "explored: <what> | surprises: <n scored, ids filed> | book: explained <n>, retired <keys>",
                     "| filed: <ids>"):
            assert want in b, "%s brief lacks %r" % (host, want)


def t_brief_makes_measuring_surprise_the_core_job():
    # TEST_PILOT_WIDEN_PAST_THE_CHECKLIST (owner 2026-11-04): "regularly "look at" the screen ... Measuring surprise."
    v = {"id": IT, "kind": "streak", "why": "3 non-pass runs in a row"}
    assert R.SCORES == ("EXPECTED", "ODD", "ALARMING") and R.LOOK_EVERY_MIN == 10, (R.SCORES, R.LOOK_EVERY_MIN)
    for host in R.HOSTS:
        b = R.brief(v, host)
        assert b.index("Read first") < b.index(R.SURPRISE) < b.index("EXPLAIN the failure") < b.index(R.EXPLORE), \
            "%s: surprise is the core job, framed before the failure and the exploration pass" % host
        assert b.index("action=arm") < b.index("jawa/vitals action=status") < b.index("action=list") \
            < b.index("then capture BEFORE any `jawa/clear_ui`"), "%s: arm, status, modal list, capture, then clear" % host
        for want in ("after every experiment, and at least every ~10 minutes", "jawa/vitals action=status",
                     "jawa/take_screenshot", "system_screenshot.py", "Never take focus or fullscreen", "<=1500 px",
                     "belong in this biome", "no cause", "merchants", "fire outside a fire test", "modal",
                     "weather and temperature", "red error counter", "EXPECTED / ODD / ALARMING",
                     "bridge state read that explains or confirms it (one at least", "biome, the test's purpose and the map's history",
                     "may be tested live", "hard to capture",
                     "surprises: <n scored, ids filed>"):
            assert want in b, "%s brief lacks %r" % (host, want)


def t_agent_file_carries_measuring_surprise():
    root = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
    with open(os.path.join(root, "src", "RimMandrake", "rimflow", "roles", "builder.md")) as f:
        a = " ".join(f.read().split())     # the one builder role (RIMMANDRAKE_MERGE_BUILDER_ROLES_INTO_ONE_THREE_FILES_DIFFER_BY_SETTINGS)
    assert a.index(R.SURPRISE) < a.index("## When you are stuck"), "the framing is in the builder's live pass"
    # Crystallize 2026-12-08: the user's quotes are provenance, cut by the order "Do not keep any provenance in guiding documents of any kind. That is for git."; pin the rule, not the quote.
    for want in ("MEASURING SURPRISE", "jawa/vitals", "jawa/take_screenshot",
                 "system_screenshot.py", "EXPECTED, ODD or ALARMING", "bridge state read that explains or confirms it",
                 "after every experiment;", "at least every ~10 minutes.", "`jawa/vitals action=arm`",
                 "capture, BEFORE any `jawa/clear_ui`", "1500 px or less", "Never take focus or fullscreen",
                 "rule 4 of \"Beyond the checklist\"", "A live flight test of a flyer is allowed",
                 "hard to capture", "surprises: <n scored, ids filed>"):
        assert want in a, "roles/builder.md lacks %r" % want



def t_brief_reads_explains_and_writes_the_surprise_book():
    # SURPRISE_BOOK_BUILD_RETIRE_THE_BORING (owner 2026-11-04): explain-away before filing; retire boring surprise.
    v = {"id": IT, "kind": "streak", "why": "3 non-pass runs in a row"}
    for host in R.HOSTS:
        b = R.brief(v, host)
        assert b.index(R.SURPRISE) < b.index(R.BOOK) < b.index(R.EXPLAIN) < b.index(R.EXPLORE) < b.index("End:"), \
            "%s: the book is read, then explain-away, before exploring and the end" % host
        assert b.index("surprise_book.py settle") < b.index("surprise_book.py start"), "%s: settle, then start" % host
        for want in ("--sitting %s@<YYYY-MM-DDTHHMM>" % IT, "in that context only", "SAMPLE", "--sample --outcome sample_ok|real_bug", "co_occurred and the key stays retired", "gone_after_fix",
                     "ONE attempt to prove it unsurprising from context before it is filed", "surprise_book.py explain",
                     "patch-added cast", "test's purpose and recent letters (jawa/vitals)", "--outcome explained",
                     "--outcome filed --item", "Never retire by hand", "surprise_book.py summary --sitting %s@<YYYY-MM-DDTHHMM>" % IT,
                     "explained <n>, retired <keys>", "infrastructure/state/testpilot/surprise_book.jsonl"):
            assert want in b, "%s brief lacks %r" % (host, want)
        end = b[b.index("End:"):]
        assert "explained <n>, retired <keys>" in end, "the TESTPILOT_SAT note carries the book's summary"


def t_agent_file_carries_the_surprise_book():
    root = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
    with open(os.path.join(root, "src", "RimMandrake", "rimflow", "roles", "builder.md")) as f:
        a = " ".join(f.read().split())
    assert a.index(R.SURPRISE) < a.index(R.BOOK) < a.index("## When you are stuck"), "the book follows the framing"
    # Crystallize 2026-12-08: the user's quotes are provenance, cut by the order "Do not keep any provenance in guiding documents of any kind. That is for git."; pin the rule, not the quote.
    for want in ("SURPRISE BOOK", "surprise_book.py settle", "surprise_book.py start", "SAMPLE",
                 "EXPLAIN-AWAY", "surprise_book.py explain", "WildAnimals_<Biome>.xml", "Reading BiomeDefs alone sees half",
                 "--outcome explained", "--outcome filed --item", "Never retire a key by hand", "in one context",
                 "revives a key at once", "explained <n>, retired <keys>", "Commit `infrastructure/state/testpilot/surprise_book.jsonl` with your paths"):
        assert want in a, "roles/builder.md lacks %r" % want

def t_dispatcher_reads_the_route_and_tells_the_seat():
    out = "%s   ready  row 1  needs bridge  target x\ntitle\n\n%s\n" % (
        IT, R.route_line({"id": IT, "why": "3 non-pass runs in a row"}))
    ticket = dispatcher.parse_peek(out)
    assert ticket == {"id": IT, "needs": "bridge", "pilot": "3 non-pass runs in a row"}, repr(ticket)
    text = dispatcher.message("FOUNDRY", {}, ticket, "r1")
    assert "TEST PILOT" in text and "rimflow pilot %s" % IT in text and "rm-testpilot" in text, text


def t_no_route_keeps_the_old_ticket_and_message():
    ticket = dispatcher.parse_peek("%s   ready  row 1  needs -  target x\n" % IT)
    assert ticket == {"id": IT, "needs": None}, repr(ticket)
    assert "TEST PILOT" not in dispatcher.message("FOUNDRY", {}, ticket, "r1"), "an ordinary ring is unchanged"


def t_a_route_for_another_item_is_not_this_tickets():
    out = "%s   ready  row 1  needs -\nROUTE rm-testpilot OTHER_ITEM_X: 3 non-pass runs\n" % IT
    assert "pilot" not in dispatcher.parse_peek(out), "the route must name the peeked item"


def t_open_states_pinned_to_the_model():
    assert R.OPEN_STATES == model.OPEN_STATES, "testpilot_route.OPEN_STATES drifted from the model's"


CASES = [v for k, v in sorted(globals().items()) if k.startswith("t_") and callable(v)]

if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="selftest_testpilot_route_") as _tmp:
        _db = os.path.join(_tmp, "control.db")
        control.init(_db)
        _saved = {k: os.environ.get(k) for k in ("RM_CONTROL_DB", "RM_RUN_VOIDS_FILE")}
        os.environ["RM_CONTROL_DB"] = _db
        os.environ["RM_RUN_VOIDS_FILE"] = os.path.join(_tmp, "voids.jsonl")
        try:
            for fn in CASES:
                try:
                    fn(); PASS.append(fn.__name__); print("ok    " + fn.__name__)
                except (AssertionError, model.TransitionError) as e:
                    FAIL.append(fn.__name__); print("FAIL  %s\n        %s" % (fn.__name__, e))
        finally:
            for _k, _v in _saved.items():
                if _v is None:
                    os.environ.pop(_k, None)
                else:
                    os.environ[_k] = _v
    print("\n%d/%d passed" % (len(PASS), len(PASS) + len(FAIL)))
    sys.exit(1 if FAIL else 0)
