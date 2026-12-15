#!/usr/bin/env python3
"""selftest_maturation_restricted.py: the promises of design/specs/2026-11-29-restricted-now-section/boundary.md.

    python3 src/RimMandrake/Utils/selftest_maturation_restricted.py

Temporary stores only (a control store made by control.py, JSON files, a fake systemctl listing, a fake game query and a
fixed clock); no live store, no network, no game. On a tree before the section (no maturation_restricted.py) every test
is RED for the reported reason: the page names no restriction.
"""
import copy
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
RIMFLOW = os.path.abspath(os.path.join(HERE, "..", "rimflow"))
for _p in (HERE, RIMFLOW):
    if _p not in sys.path:
        sys.path.insert(0, _p)
os.environ["RM_UNDER_SELFTEST"] = "1"
# the planted games are letters a and b of Archmagi (ArchBig, ArchSmall); game_names reads the letter by this host, so on
# SteveDesktop they read Steve1 and Steve2 and three checks went red there only (2026-11-29, a SteveDesktop ./publish)
os.environ["RM_HOST"] = "archmagi"
try:
    import maturation_restricted as R  # noqa: E402
except ImportError:
    R = None

NOW = time.mktime((2026, 11, 29, 15, 40, 0, 0, 0, -1))
H = 3600.0
FAILS = []
HIS = "Pause until the reset, my words."


def chk(ok, what):
    try:
        good = bool(ok())
    except Exception as e:  # noqa: BLE001
        good, what = False, "%s (raised %s: %s)" % (what, type(e).__name__, e)
    print("  %s  %s" % ("ok  " if good else "FAIL", what))
    if not good:
        FAILS.append(what)


def need():
    assert R is not None, "no maturation_restricted.py: the page has no Restricted now section"


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(t))


def write(p, obj):
    with open(p, "w", encoding="utf-8") as f:
        f.write(obj if isinstance(obj, str) else json.dumps(obj, indent=1))
    return p


def lane_text(d, cr_on=False, game_on=False, enabled=True, codex=True, narrowed=None, cr_said=None):
    """A list_dispatch.json with its pauses as one-line keys."""
    cr = {"on": cr_on, "reason": "fix reviews are held until the reset. So that the account lasts.",
          "id_patterns": ["^X$"], "since": iso(NOW - 9 * H), "until": "until the system account resets"}
    if cr_said:
        cr["said"] = cr_said
    gw = {"on": game_on, "reason": "one advancing mod first", "advancing_mods": ["FlowWorks"], "since": iso(NOW - 50 * H)}
    rest = {"enabled": enabled, "codex_lane": {"enabled": codex}, "narrowed": narrowed or [], "load_line": 28,
            "machine_load_per_core": 2, "hosts": {"SteveDesktop": {"max_live": 2}}}
    body = ",\n".join(['  "code_review_pause": %s' % json.dumps(cr), '  "game_work_pause": %s' % json.dumps(gw)] +
                      ['  %s: %s' % (json.dumps(k), json.dumps(v)) for k, v in rest.items()])
    return write(os.path.join(d, "list_dispatch.json"), "{\n%s\n}\n" % body)


class World:
    """One temporary set of stores. quiet=True: every source reads and holds no restriction."""

    def __init__(self, quiet=False):
        import control as C
        self.C = C
        self.d = tempfile.mkdtemp(prefix="rm_restricted_")
        self.db = os.path.join(self.d, "control.db")
        os.environ["RM_CONTROL_DB"] = self.db
        os.environ["RM_CONTROL_MODS"] = "Alpha"
        os.environ["RM_DISPATCHER_STATE"] = os.path.join(self.d, "dispatcher")
        os.environ["RM_OPS_WATCH_DIR"] = os.path.join(self.d, "ops")
        os.makedirs(os.environ["RM_DISPATCHER_STATE"])
        os.makedirs(os.environ["RM_OPS_WATCH_DIR"])
        C.init(self.db)
        self.hold = write(os.path.join(self.d, "hold.json"), {"holds": []})
        os.environ["RM_OWNER_HOLD_FILE"] = self.hold
        self.host = write(os.path.join(self.d, "host.json"), {"switches": []})
        self.raid = write(os.path.join(self.d, "raid.json"), {"paused": False, "why": "", "allow": [], "chains": {}})
        self.roles_off = os.path.join(self.d, "CONDUCTOR_OFF")
        self.schedule = write(os.path.join(self.d, "schedule.json"), {"roles": [
            {"name": "Conductor", "enabled": True, "off_file": self.roles_off}]})
        self.mat = write(os.path.join(self.d, "maturation_dispatch.json"), {"enabled": True, "blind_enabled": True,
                                                                            "ingame_enabled": True, "steward_enabled": True})
        self.red = write(os.path.join(self.d, "red_dispatch.json"), {"enabled": True})
        self.lane = lane_text(self.d)
        self.concepts = os.path.join(self.d, "concepts")
        os.makedirs(os.path.join(self.concepts, "Alpha", "version", "in_game"))
        self.readiness("**READY** every component is clean\n")
        self.listing = ""
        self.game = {"game": "a", "state": "FREE"}
        self.load = (1.0, 1.0, 14)
        self.notice = {"state": "none", "at": iso(NOW - 60), "since": iso(NOW - 5 * H), "account": "system",
                       "why": "system live at 73%: it stays. Next: steven", "message": ""}
        self.plan = {"holds": []}
        self.items = {}

    def readiness(self, text):
        write(os.path.join(self.concepts, "Alpha", "version", "in_game", "readiness_1_x.md"), text)

    def ctx(self):
        return {"now": NOW, "items": self.items, "control_db": self.db, "hold_file": self.hold,
                "games": lambda: [dict(self.game)], "lane_json": self.lane, "load": lambda: self.load,
                "host": "Archmagi", "host_switch_file": self.host, "notice": self.notice, "plan": self.plan,
                "raid_json": self.raid, "timer_listing": lambda: self.listing, "schedule_json": self.schedule,
                "wsl_path": lambda p: p, "maturation_json": self.mat, "red_json": self.red, "concepts_root": self.concepts}

    def switch(self, scope, why, ago_h=1.0, **kw):
        return self.C.switch(scope, True, why, p=self.db, now=NOW - ago_h * H, **kw)

    def plant_one_of_each(self):
        """Exactly one restriction in each source."""
        self.switch("all", "pipeline repair first", ago_h=9)
        write(self.hold, {"holds": [{"mod": "Beta", "date": "2026-11-19", "said": "Stop the Beta work."}]})
        self.game = {"game": "a", "state": "HIS_HOLD", "owner_hold": True, "seat": "OWNER", "since": iso(NOW - 2 * H),
                     "purpose": "he walks Pyrelands"}
        self.lane = lane_text(self.d, cr_on=True, enabled=False)
        self.load = (60.0, 40.0, 14)
        write(self.host, {"switches": [{"host": "SteveDesktop", "mode": "pipeline", "date": "2026-11-24",
                                        "said": "Use SteveDesktop for pipeline tickets."}]})
        self.notice = dict(self.notice, state="stop", message="hard stop: the fleet is stopped until a reset",
                           reset_at=iso(NOW + 40 * H))
        write(self.raid, {"paused": True, "since": "2026-11-23", "why": "no raid tests until we have better tools.",
                          "lift": "raid_pause.py lift --why ...", "allow": [], "chains": {}})
        write(os.path.join(os.environ["RM_OPS_WATCH_DIR"], "timers_pauses.json"),
              {"timer-resume-20261129-120000.timer": ["rm-ops-watch.timer"]})
        self.listing = ("Sun 2026-11-29 18:00:00 PST 2h 20min - - timer-resume-20261129-120000.timer "
                        "timer-resume-20261129-120000.service\n")
        write(self.roles_off, "the owner stopped the quick checks\n")
        write(os.path.join(os.environ["RM_DISPATCHER_STATE"], "PAUSE"), "stop everything for the move\n")
        write(self.mat, {"enabled": True, "blind_enabled": False, "ingame_enabled": True, "steward_enabled": True})
        self.readiness("NOT READY\n- RIMMANDRAKE_FIX_THE_BROKEN_GATE_NOW BLOCKS\n- RIMMANDRAKE_FIX_SECOND_GATE_NOW BLOCKS\n")
        return self

    def close(self):
        shutil.rmtree(self.d, ignore_errors=True)


def build(w, sources=None):
    rd = R.read_all(w.ctx(), sources or R.SOURCES)
    return rd, R.section(rd, NOW)


FIVE = re.compile(r"^(?!(RIMMANDRAKE_|RIMMASTER_|ct_\d))\S.* · (since \S.*|since: not recorded|since: read now) · "
                  r"until.* · why: \S.* · lift: `[^`]+`$")


def t_a_planted_restriction_of_each_source_is_one_line():
    need()
    w = World().plant_one_of_each()
    try:
        rd, sec = build(w)
        for r in rd:
            chk(lambda r=r: r["state"] == "read" and len(r["rows"]) == 1,
                "%s: one planted restriction reads as one row (%s, %d rows%s)" % (
                    r["source"], r["state"], len(r["rows"]), ", " + str(r["cause"]) if r["cause"] else ""))
        chk(lambda: len(sec["lines"]) == len(R.SOURCES), "the section holds one line per source (%d lines for %d sources)"
            % (len(sec["lines"]), len(R.SOURCES)))
        for needle in ("Every pipeline run is switched off", "Mod Beta is held by the owner", "Game ArchBig is under his OWNER hold",
                       "Code review tickets do not start", "The ticket lane (the Workshop Pipeline) is switched off",
                       "Archmagi starts no lane run", "SteveDesktop takes pipeline work only", "The whole fleet is stopped",
                       "Raid tests do not start", "1 timer stopped: rm-ops-watch.timer",
                       "The Dispatcher starts no scheduled Conductor run", "The Dispatcher stops everything",
                       "Stages 4 and 5 (the blind challenge) launch nothing", "(2 BLOCKS tickets)"):
            chk(lambda n=needle: sum(n in x for x in sec["lines"]) == 1, "one line says: %s" % needle)
    finally:
        w.close()


def other_kinds():
    """A second world: the kinds that the first leaves out (game pause, narrowed, Codex lane, account hold and the last
    account, a timer hold, his hold and a pipe off on one mod, a ticket switch with an end condition, the machine line)."""
    w = World()
    w.switch("mod:Alpha", "Stop the Alpha work.", ago_h=30, layer="owner", said="Stop the Alpha work.")
    w.switch("mod:Alpha", "repairs first", ago_h=20)
    w.switch("item:RIMMANDRAKE_BUILD_THE_THING_NOW", "waits", ago_h=3, extra={"end": {"kind": "closed",
                                                                                   "item": "RIMMANDRAKE_OTHER_ONE_NOW"}})
    w.switch("game:b", "he looks at ArchSmall", ago_h=1)
    w.items = {"RIMMANDRAKE_BUILD_THE_THING_NOW": {"title": "Build the thing"}}
    w.lane = lane_text(w.d, game_on=True, codex=False, narrowed=[
        {"setting": "hosts.SteveDesktop.max_live", "now": 2, "usual": 6, "reach": "machine",
         "what": "SteveDesktop takes at most 2 lane runs at once (usually 6)", "since": iso(NOW - 9 * H),
         "until": "until the reset", "said": "I need to make the tokens last until Wednesday."},
        {"setting": "hosts.SteveDesktop.max_live", "now": 3, "usual": 6, "what": "a row whose setting moved on"}])
    w.load = (40.0, 30.0, 32)       # over the lane's line (28), under the machine line (2 per core: 64)
    w.notice = dict(w.notice, why="system live at 73%. Next: none (no account can take over: it waits for a reset)")
    w.plan = {"holds": [{"id": "h1", "at": iso(NOW - H), "ends": iso(NOW + H), "why": "a manual switch is due"}]}
    write(os.path.join(os.environ["RM_OPS_WATCH_DIR"], "timers_held.json"),
          {"rm-selftests-nightly.timer": {"until": "finished-mod", "per_ruling": "X", "why": "no finished mod",
                                          "at": iso(NOW - 48 * H)}})
    return w


def t_each_line_holds_five_parts_in_order():
    need()
    for w in (World().plant_one_of_each(), other_kinds()):
        try:
            _, sec = build(w)
            for x in sec["full"]:
                chk(lambda x=x: FIVE.match(x), "five parts in order: %s" % x[:150])
        finally:
            w.close()
    w = other_kinds()
    try:
        _, sec = build(w)
        txt = "\n".join(sec["lines"])
        chk(lambda: "Mod Alpha is held by the owner and switched off" in txt and txt.count("Mod Alpha") == 1,
            "his hold and a pipe off on one mod are one line")
        chk(lambda: "mod_owner_hold.py lift Alpha" in txt and './pipe on mod:Alpha' in txt, "that line names both lifts")
        alpha = next(x for x in sec["lines"] if x.startswith("Mod Alpha "))
        chk(lambda: "until someone lifts it" in alpha and "ages out " + R.clock(NOW + 4 * H, NOW) in alpha,
            "the owner hold outlasts the temporary switch: " + alpha)
        ticket = next(x for x in sec["lines"] if "Build the thing" in x)
        chk(lambda: "ages out " + R.clock(NOW + 21 * H, NOW) in ticket,
            "the ticket condition also shows the unconditional age-out: " + ticket)
        chk(lambda: 'Ticket “Build the thing” (RIMMANDRAKE_BUILD_THE_THING_NOW) is switched off' in txt
            and "until ticket RIMMANDRAKE_OTHER_ONE_NOW closes" in txt, "a ticket line names its title and its end condition")
        chk(lambda: "Game ArchSmall is switched off" in txt and "./pipe on game:ArchSmall" in txt, "a game switch names the game")
        chk(lambda: "Game work does not start in the ticket lane, except for FlowWorks" in txt, "the game work pause")
        chk(lambda: "since Nov 27" in txt, "a pause of another day names the day")
        chk(lambda: "SteveDesktop takes at most 2 lane runs" in txt and "a row whose setting moved on" not in txt,
            "a narrowed setting shows while it reads its lowered value, and not after")
        chk(lambda: "The Codex lane is switched off" in txt, "the Codex lane switch")
        chk(lambda: "Only one Claude account has room (system)" in txt, "the last account")
        chk(lambda: "Account switching is held" in txt and "./acct release" in txt, "a hold of the account plan")
        chk(lambda: "Timer rm-selftests-nightly.timer is stopped (a hold)" in txt, "a timer hold")
        chk(lambda: "Archmagi starts no lane run past the lane's own slots" in txt, "the lane's load line")
        chk(lambda: "Mod Alpha is switched on but" not in txt, "a mod that is held or off gets no readiness line")
    finally:
        w.close()
    w = World().plant_one_of_each()
    try:
        write(os.path.join(w.concepts, "Alpha", "version", "stage_record.json"), {"stage": "passed"})
        _, sec = build(w)
        chk(lambda: not any("Mod Alpha is switched on but" in x for x in sec["lines"]),
            "a mod whose version passed (it rests) gets no readiness line")
    finally:
        w.close()


def t_expected_event_and_age_out():
    import temporary_stop as TS
    w = World()
    try:
        rec, _ = TS.record(["mod:Alpha"], why="repair", expected_end="after the sitting", now=NOW - H)
        w.switch("mod:Alpha", "repair", extra={"temporary_stop": rec})
        text = R.line(R.read_control(w.ctx())[0], NOW)
        chk(lambda: "after the sitting" in text and "ages out " + R.clock(NOW + 23 * H, NOW) in text,
            "the expected event and unconditional age-out both show: " + text)
    finally:
        w.close()


def t_his_words_are_quoted():
    need()
    w = other_kinds()
    try:
        w.lane = lane_text(w.d, cr_on=True, cr_said=HIS, narrowed=[
            {"setting": "hosts.SteveDesktop.max_live", "now": 2, "usual": 6, "what": "SteveDesktop takes at most 2",
             "said": "I need to make the tokens last until Wednesday."}])
        _, sec = build(w)
        txt = "\n".join(sec["lines"])
        chk(lambda: 'why: "Stop the Alpha work."' in txt, "his hold shows his words in quotes")
        chk(lambda: 'why: "%s"' % HIS in txt, "a lane pause with his words shows them in quotes")
        chk(lambda: 'why: "I need to make the tokens last until Wednesday."' in txt, "a narrowed setting with his words")
        chk(lambda: "why: fix reviews are held until the reset." not in txt, "his words, not the reason, when he has words")
    finally:
        w.close()
    w = World().plant_one_of_each()
    try:
        _, sec = build(w)
        chk(lambda: any("why: fix reviews are held until the reset." in x and "So that" not in x for x in sec["lines"]),
            "with no words of his, the reason cut to one sentence")
    finally:
        w.close()


def t_an_unreadable_source_reads_could_not_look():
    need()
    w = World()
    try:
        os.remove(w.raid)
        write(w.db, "this is not a sqlite file at all " * 40)
        w.notice = None
        _, sec = build(w)
        cnl = [x for x in sec["lines"] if x.startswith("could not look: ")]
        for src in ("the raid test pause", "the control store", "the account plan"):
            chk(lambda s=src: any(x.startswith("could not look: " + s) for x in cnl), "an unreadable %s reads could not look" % src)
        chk(lambda: not any(x.startswith("Nothing is restricted") for x in sec["lines"]),
            "a source that could not be read never gives the nothing line")
    finally:
        w.close()


def t_a_failed_reader_reads_failed():
    need()
    w = World()
    try:
        def broken(ctx):
            return 1 / 0
        _, sec = build(w, sources=[("a broken reader", broken)] + list(R.SOURCES))
        chk(lambda: any(x.startswith("could not look: a broken reader: failed: ZeroDivisionError") for x in sec["lines"]),
            "a reader that raises reads failed with its error")
        chk(lambda: not any(x.startswith("Nothing is restricted") for x in sec["lines"]), "and no nothing line")
    finally:
        w.close()


def t_nothing_restricted_says_so():
    need()
    w = World()
    try:
        rd, sec = build(w)
        chk(lambda: all(r["state"] == "read" for r in rd), "every source of the quiet world reads (%s)" % [
            (r["source"], r["cause"]) for r in rd if r["state"] != "read"])
        chk(lambda: sec["lines"] == ["Nothing is restricted (%d sources read at 3:40 PM PST)" % len(R.SOURCES)],
            "the section is the one nothing line: %s" % sec["lines"])
        md = R.md_lines(sec)
        chk(lambda: md[0] == "## Restricted now" and md[2].startswith("- Nothing is restricted"), "never an empty list")
    finally:
        w.close()


def t_more_than_five_items_of_one_kind_are_one_count_line():
    need()
    for n, grouped in ((6, True), (5, False)):
        w = World()
        try:
            for i in range(n):
                w.switch("item:RIMMANDRAKE_WORK_ITEM_NUMBER_%s" % "ABCDEF"[i], "held %d" % i, ago_h=i + 1)
            _, sec = build(w)
            single = [x for x in sec["lines"] if x.startswith("One ticket is switched off")]
            if grouped:
                chk(lambda: any(x.startswith("6 tickets switched off ·") for x in sec["lines"]) and not single,
                    "six ticket switches are one count line that names the kind")
                chk(lambda: len(sec["fold"]) == 6, "the six are under the fold")
                chk(lambda: "<details>" in R.html_block(sec) and "6 single items" in R.html_block(sec),
                    "the html page folds them below the section")
                chk(lambda: sum(x.startswith("One ticket") for x in sec["full"]) == 6, "MATURATION_DETAIL lists all six")
            else:
                chk(lambda: len(single) == 5 and not sec["fold"], "five ticket switches stay one line each")
        finally:
            w.close()


def t_ordered_by_reach():
    need()
    w = World().plant_one_of_each()
    try:
        w.switch("item:RIMMANDRAKE_ONE_TICKET_HELD_NOW", "held")
        w.switch("stage:in_game", "no in-game runs")
        _, sec = build(w)
        L = sec["lines"]

        def at(s):
            return next(i for i, x in enumerate(L) if s in x)
        order = [at("Every pipeline run"), at("Game ArchBig"), at("Stage in_game"), at("Mod Beta"), at("One ticket")]
        chk(lambda: order == sorted(order), "pipeline, then a game, then a stage, then a mod, then an item (%s)" % order)
    finally:
        w.close()


def t_first_section_on_both_pages():
    need()
    import maturation_now as M
    d = M.gather(M.REPO, live=False)
    w = World().plant_one_of_each()
    try:
        _, d["restricted"] = build(w)
    finally:
        w.close()
    now = __import__("datetime").datetime.fromtimestamp(NOW, __import__("datetime").timezone.utc)
    md, page = M.build(d, now)
    heads = [x for x in md.splitlines() if x.startswith("## ")]
    chk(lambda: heads and heads[0] == "## Restricted now", "the first section of the .md is Restricted now (%s)" % heads[:2])
    chk(lambda: md.index("## Restricted now") < min(md.index("**Machines:"), md.index(M.needs_panel(d))),
        "in the .md nothing but the title, the measured line and the page links comes before it")
    h2 = re.findall(r"<h2>(.*?)</h2>", page)
    chk(lambda: h2 and h2[0] == "Restricted now", "the first <h2> of the .html is Restricted now (%s)" % h2[:2])
    chk(lambda: page.index("<h2>Restricted now</h2>") < page.index("Machines:"), "in the .html it comes before the rest")
    chk(lambda: all(x in md for x in d["restricted"]["lines"]), "the .md holds every line")
    chk(lambda: all(re.sub(r"`([^`]+)`", r"<code>\1</code>", __import__("html").escape(x, quote=False)) in page
                    for x in d["restricted"]["lines"]), "the .html holds every line")
    try:
        P = M.phone_overview(d, now)
        texts = [op[3] for op in P.ops if op[0] == "t"]
        chk(lambda: texts.index("Restricted now") == 2 and texts.index("Restricted now") < texts.index(
            next(t for t in texts if t.startswith("Needs Mandrake"))), "the phone overview shows it first, under the title")
    except OSError as e:        # no fonts on this machine: the phone is not drawn here (could not look, not a pass)
        print("  could not look at the phone overview: %s" % e)
    dmd, dpage = M.build_detail(d, now)
    chk(lambda: "## Restricted now" in dmd and all(x in dmd for x in d["restricted"]["full"]),
        "MATURATION_DETAIL holds the section in full")


def t_token_blind():
    need()
    for w in (World().plant_one_of_each(), other_kinds()):
        try:
            _, sec = build(w)
            txt = "\n".join(sec["full"] + sec["fold"])
            chk(lambda: "%" not in txt and "$" not in txt and not re.search(r"\btokens?\b(?! last)", txt),
                "no account percent and no spend figure")
        finally:
            w.close()


def _digest(d):
    out = {}
    for root, _dirs, files in os.walk(d):
        for f in files:
            if f.endswith(("-wal", "-shm")):
                continue
            with open(os.path.join(root, f), "rb") as fh:
                out[os.path.relpath(os.path.join(root, f), d)] = hashlib.sha256(fh.read()).hexdigest()
    return out


def t_reads_only():
    need()
    w = World().plant_one_of_each()
    try:
        before = _digest(w.d)
        acts = w.C._q("SELECT COUNT(*) AS n FROM acts", p=w.db, one=True)["n"]
        build(w)
        chk(lambda: _digest(w.d) == before, "no planted store changed")
        chk(lambda: w.C._q("SELECT COUNT(*) AS n FROM acts", p=w.db, one=True)["n"] == acts, "the control store holds no new act")
    finally:
        w.close()


def t_a_pause_switched_on_stamps_since():
    d = tempfile.mkdtemp(prefix="rm_restricted_pause_")
    try:
        import raid_pause as RP
        rp = write(os.path.join(d, "raid.json"), {"paused": False, "why": "", "allow": [], "chains": {}})

        class Ran:
            stdout, stderr, returncode = "PUBLISHED abc", "", 0
        cmd = lambda c: RP.main([c, "--why", "w"], root=d, runner=lambda *a, **k: Ran(), env={}, path=rp)  # noqa: E731
        cmd("pause")
        first = json.load(open(rp)).get("since")
        chk(lambda: first and R is not None and abs(R.stamp(first)[0] - time.time()) < 120, "raid_pause pause stamps since (%s)" % first)
        time.sleep(1.1)     # the stamp is to the second: a later pause would write a new one
        cmd("pause")
        chk(lambda: json.load(open(rp)).get("since") == first, "a raid pause already on keeps its since")
        cmd("lift")
        chk(lambda: "since" not in json.load(open(rp)), "raid_pause lift drops since")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t_every_readiness_list_form_is_read():
    """Item RIMMANDRAKE_FIX_READINESS_READER_MISSES_IGNITION_LIST_PAGE_SAYS_NONE: the page said Ignition had no readiness
    list; its READY list is version/readiness.md, and the reader globbed only version/in_game/readiness_*.md."""
    need()
    w = World()
    try:
        os.remove(os.path.join(w.concepts, "Alpha", "version", "in_game", "readiness_1_x.md"))
        p = write(os.path.join(w.concepts, "Alpha", "version", "readiness.md"), "## Verdict\n\n**READY** (2026-12-02).\n")
        lines = R.read_readiness(w.ctx())
        chk(lambda: lines == [], "a READY version/readiness.md alone: no readiness line (got %r)" % lines)
        write(p, "## Verdict\n\nNOT READY\n- RIMMANDRAKE_FIX_THE_BROKEN_GATE_NOW BLOCKS\n")
        lines = R.read_readiness(w.ctx())
        chk(lambda: len(lines) == 1 and "does not read READY (1 BLOCKS ticket)" in lines[0]["what"],
            "a version/readiness.md that is not READY prints its BLOCKS line (got %r)" % lines)
        old = write(os.path.join(w.concepts, "Alpha", "version", "in_game", "readiness_visit_9_20261124.md"),
                    "**READY** an older list\n")
        os.utime(old, (NOW - 86400, NOW - 86400))
        os.utime(p, (NOW, NOW))
        lines = R.read_readiness(w.ctx())
        chk(lambda: len(lines) == 1 and "BLOCKS" in lines[0]["what"], "the newer version/readiness.md decides over an "
            "older in_game list (got %r)" % lines)
        os.utime(old, (NOW + 60, NOW + 60))
        lines = R.read_readiness(w.ctx())
        chk(lambda: lines == [], "a newer READY in_game list decides over an older version/readiness.md (got %r)" % lines)
        os.remove(old)
        os.remove(p)
        lines = R.read_readiness(w.ctx())
        chk(lambda: len(lines) == 1 and "has no readiness list" in lines[0]["what"], "no list in any form: the no-list "
            "line stays (got %r)" % lines)
    finally:
        w.close()


def main():
    tests = [t_a_planted_restriction_of_each_source_is_one_line, t_each_line_holds_five_parts_in_order,
             t_expected_event_and_age_out, t_his_words_are_quoted, t_an_unreadable_source_reads_could_not_look,
             t_a_failed_reader_reads_failed,
             t_nothing_restricted_says_so, t_more_than_five_items_of_one_kind_are_one_count_line, t_ordered_by_reach,
             t_first_section_on_both_pages, t_token_blind, t_reads_only, t_a_pause_switched_on_stamps_since,
             t_every_readiness_list_form_is_read]
    saved = copy.deepcopy(dict(os.environ))
    for t in tests:
        print(t.__name__)
        try:
            t()
        except Exception as e:  # noqa: BLE001
            FAILS.append("%s: %s: %s" % (t.__name__, type(e).__name__, e))
            print("  FAIL  %s: %s" % (type(e).__name__, e))
        os.environ.clear()
        os.environ.update(saved)
    print("\n%d FAIL" % len(FAILS) if FAILS else "\nALL PASS (%d tests)" % len(tests))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
