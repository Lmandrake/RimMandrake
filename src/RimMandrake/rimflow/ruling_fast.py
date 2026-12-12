#!/usr/bin/env python3
"""ruling_fast.py - land the fast part of an owner ruling in one call, with no model; file the slow part as one item.

Item RIMMANDRAKE_BUILD_RULING_FAST_PATH_SENTENCE_TOOK_NINETY_MINUTES; page design/specs/2026-11-26-ruling-fast-path/boundary.md;
selftest selftest_ruling_fast.py.

    python3 src/RimMandrake/rimflow/ruling_fast.py <ITEM> --said "<his words>" \\
        [--section "<heading>"] [--hold <Mod>]... [--park <ID>]... [--why "<the Conductor's order>"]
    python3 src/RimMandrake/rimflow/ruling_fast.py <ITEM> --per-ruling <item-id|event> --why "<the Conductor's order>" \\
        [--section "<heading>"] [--park <ID>]...    the Conductor's route: cites a standing ruling, not his words;
                                                    it holds no mod (a hold is his act alone)

The acts, in this order (each one an existing part; none is copied here):
  1. his words on ITEM:            rimflow note ITEM --owner-said "<words>"
  2. each named mod held:          mod_owner_hold.py hold <Mod> --said "<words>"   (the control store binds at once)
     each named ticket parked:     rimflow block <ID> --kind owner --owner-said "<words>"
     then acts 1 and 2 land:       ./publish --ledger OWNER.jsonl <seat shard>
  3. one follow-up item of kind owed (rimflow file), caused by ITEM, for the slow part: writing the rule text in its
     one guiding-document home with no provenance, adding the rule line and pointer in CLAUDE.md, fixing lines that say
     the opposite, parking unnamed tickets, and publishing the hold mirror when a mod was held; landed via
     ./publish --ledger.

This command writes nothing into design/RimMandrake/standing_rulings.md (provenance lives on the ledger and in commits).
It acts only on what the call names: no --hold and no --park means nothing is held or parked. A bad call (blank words,
an unknown item, ticket or mod) is refused before the first act. It prints at most 5 lines. Exit 0 done, 2 refused
(nothing done), 1 an act failed (the acts before it stay done; the undo line says how to take each back).
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import time_budget  # noqa: E402

EVENTS = os.path.join("infrastructure", "state", "ledger", "events")
CLI = os.path.join(HERE, "cli.py")
HOLD = os.path.join(HERE, "mod_owner_hold.py")
PACIFIC = "America/Los_Angeles"


class Refused(Exception):
    """A bad call: nothing was done. The text names what is wrong and its repair."""


def parse(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("item", help="the ledger item his words are on")
    ap.add_argument("--said", default="", help="his words, as he typed them")
    ap.add_argument("--per-ruling", default="", metavar="ID|EVENT",
                    help="the Conductor's route in place of his words: the standing ruling the act stands on, with --why")
    ap.add_argument("--section", default="",
                    help="optional target heading hint for the follow-up ticket (ruling_fast.py writes nothing to guiding docs)")
    ap.add_argument("--hold", action="append", default=[], metavar="MOD", help="a mod his words hold (repeat)")
    ap.add_argument("--park", action="append", default=[], metavar="ID", help="a ticket his words park (repeat)")
    ap.add_argument("--title", default="", help="unused compatibility flag (ruling_fast.py writes no bullet to standing_rulings.md)")
    ap.add_argument("--why", default="",
                    help="the caller's reason (a helper: the Conductor's order); required with --per-ruling")
    ap.add_argument("--follow-up", default="", help="the follow-up item's name (default: made from ITEM)")
    return ap.parse_args(argv)


# ------------------------------------------------------------------ pure helpers

def when_pacific(ts):
    """'2026-11-26T20:45:58Z' -> 'Thu 2026-11-26 12:45 PM PST'."""
    from zoneinfo import ZoneInfo
    t = datetime.datetime.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=datetime.timezone.utc)
    p = t.astimezone(ZoneInfo(PACIFIC))
    return p.strftime("%a %Y-%m-%d ") + p.strftime("%I:%M %p %Z").lstrip("0")


def follow_up_name(item, taken):
    """-> RIMMANDRAKE_SPREAD_SLOW_PART_OF_<the item's words after its project and verb>, at most 9 words and 64 chars; a
    name that `taken(name)` says exists gets AGAIN."""
    ws = [w for w in item.split("_") if w]
    tail = [w for w in (ws[2:] if len(ws) > 3 else ws) if not w.isdigit()]
    name = ["RIMMANDRAKE", "SPREAD", "SLOW", "PART", "OF"]
    for w in tail:
        if len(name) >= 9 or len("_".join(name + [w])) > 64:
            break
        name.append(w)
    n = "_".join(name)
    if taken(n):
        n = "_".join(name[:8] + ["AGAIN"])[:64].rstrip("_")
    return n


def follow_up_title(item, event, words, section, holds, parks):
    target = (" (§%s)" % section.strip()) if section and section.strip() else ""
    t = ("Carry the slow part of his ruling on %s (OWNER event %s, %s; his words: \"%s\"; its fast part landed by "
         "ruling_fast.py): write the ruling as present-tense rule text in its one guiding-document home%s with no "
         "provenance; write the one-line rule and pointer in CLAUDE.md; search the repo for lines that say the "
         "opposite and fix each; search the list for tickets that he did not name and that his words touch, and park "
         "or change each" % (
             item, event.get("tsn") or "?", when_pacific(event["ts"]), " ".join(words.split()), target))
    if holds:
        t += ("; publish the hold mirror src/RimMandrake/rimflow/mod_owner_hold.json (python3 "
              "src/RimMandrake/rimflow/mod_owner_hold.py mirror, then ./publish it): the hold of %s binds now in the "
              "control store" % ", ".join(holds))
    if parks:
        t += "; already parked: %s" % ", ".join(parks)
    return t + ". Acceptance test: none, a reading of the rules and the list against his words"


def undo_line(item, holds, parks, follow):
    parts = ["the ledger keeps his words on %s (a note can say they were withdrawn)" % item]
    parts += ["mod_owner_hold.py lift %s --said \"<his words>\"" % m for m in holds]
    parts += ["rimflow unblock %s" % t for t in parks]
    if follow:
        parts.append("rimflow drop %s --reason \"...\"" % follow)
    return "UNDO: " + "; ".join(parts)


# ------------------------------------------------------------------ the command

def check_call(o, doors):
    """Refuse a bad call before any act."""
    bad = []
    said, route = o.said.strip(), o.per_ruling.strip()
    if bool(said) == bool(route):
        bad.append("give his words (--said) or the Conductor's route (--per-ruling <item-id|event> with --why), one of "
                   "them; repair: pass exactly one")
    if route and not o.why.strip():
        bad.append("the Conductor's route carries its reason; repair: add --why with the Conductor's order")
    if route and o.hold:
        bad.append("a hold is his act alone (mod_owner_hold.py hold, OWNER ONLY): the Conductor's route holds no mod; "
                   "repair: drop --hold, or pass his words with --said")
    for iid in [o.item] + list(o.park):
        if not doors.item_exists(iid):
            bad.append("the ledger has no item %s; repair: name an item that `rimflow show` knows" % iid)
    for m in o.hold:
        if not doors.mod_exists(m):
            bad.append("no mod %s (design/concepts/%s is absent); repair: name a mod by its folder" % (m, m))
    if bad:
        raise Refused("; ".join(bad))


def run(o, doors, rules_path=None, out=None):
    """Execute the fast part (ledger note, holds/parks, follow-up ticket). Writes nothing to standing_rulings.md."""
    del rules_path  # retained in signature for caller compatibility; ruling_fast.py writes nothing to guiding docs
    out = out or sys.stdout
    say = lambda s: print(s, file=out, flush=True)      # noqa: E731
    holds, parks = list(dict.fromkeys(o.hold)), list(dict.fromkeys(o.park))
    try:
        check_call(o, doors)
    except Refused as e:
        say("REFUSED (nothing done): %s" % e)
        return 2
    step, done, follow = "record his words", [], ""
    follow_name = o.follow_up or follow_up_name(o.item, doors.item_exists)
    try:
        why = o.why.strip() or "ruling_fast.py: the fast part of his ruling, carried at once"
        route = o.per_ruling.strip()
        event = doors.note(o.item, o.said, "his ruling, carried by ruling_fast.py", why, per_ruling=route or None)
        done.append("his words on %s" % o.item)
        date = when_pacific(event["ts"]).split()[1]
        for m in holds:
            step = "hold %s" % m
            doors.hold(m, o.said, date)
            done.append("held %s" % m)
        reason = ("Parked by his word (owner, %s: \"%s\"). Lifts on his word." % (date, " ".join(o.said.split()))
                  if not route else "Parked by the Conductor per standing ruling %s (%s): %s"
                  % (route, date, " ".join(why.split())))
        for t in parks:
            step = "park %s" % t
            doors.park(t, o.said, reason, why, per_ruling=route or None)
            done.append("parked %s" % t)
        step = "land his words on the ledger"
        sha1, s1 = doors.publish_ledger("ledger: %s his words%s (ruling_fast.py)"
                                        % (o.item, "; holds and parks" if holds or parks else ""))
        when = when_pacific(event["ts"])
        say("LANDED %s on %s (OWNER event %s, %s)%s%s: PUBLISHED %s (ledger door, %.1f s)"
            % ("his words" if not route else "the act per %s" % route, o.item, event.get("tsn") or "?", when, "; held %s (binds now in the control store; its mirror "
               "mod_owner_hold.json is written here, unpublished)" % ", ".join(holds) if holds else "",
               "; parked %s" % ", ".join(parks) if parks else "", sha1[:12], s1))
        step = "file the follow-up"
        doors.file(follow_name, follow_up_title(o.item, event, o.said or "per standing ruling %s: %s" % (route, why),
                                           o.section, holds, parks), o.item, why)
        follow = follow_name
        done.append("filed %s" % follow)
        step = "publish the follow-up"
        sha3, _s3 = doors.publish_ledger("ledger: %s filed for the slow part of his ruling on %s" % (follow, o.item))
        say("FOLLOW-UP %s (owed, caused by %s): the CLAUDE.md rule line, lines that say the opposite, tickets he did not "
            "name%s: PUBLISHED %s" % (follow, o.item, ", the hold mirror" if holds else "", sha3[:12]))
    except Exception as e:      # noqa: BLE001  any failure of an act stops the rest and is named
        why = " ".join(str(e).split())[:400]     # cut-ok: one output line; the cause's head names it
        say("FAILED at %s: %s: %s. Done before it: %s" % (step, type(e).__name__, why, ", ".join(done) or "nothing"))
        say(undo_line(o.item, [d[5:] for d in done if d.startswith("held ")],
                      [d[7:] for d in done if d.startswith("parked ")], follow))
        return 1
    say(undo_line(o.item, holds, parks, follow))
    return 0


# ------------------------------------------------------------------ the real doors

def _seat():
    return (os.environ.get("AGENT_SEAT") or os.environ.get("RIMFLOW_SEAT") or "BENCH").upper()


class Doors:
    """The parts the command composes, each called as its own command line from the repo top."""

    def __init__(self, repo=REPO):
        self.repo, self.seat = repo, _seat()

    def _run(self, argv, timeout):
        r = subprocess.run(argv, cwd=self.repo, capture_output=True, text=True, timeout=timeout)
        if r.returncode:
            raise RuntimeError("%s exit %d: %s" % (os.path.basename(argv[1] if argv[0] == sys.executable else argv[0]),
                                                   r.returncode, (r.stderr or r.stdout).strip()[-400:]))  # cut-ok: message
        return r

    def item_exists(self, iid):
        r = subprocess.run([sys.executable, CLI, "show", iid], cwd=self.repo, capture_output=True, text=True,
                           timeout=time_budget.RIMFLOW_S)  # budget: class=rimflow
        return r.returncode == 0

    def mod_exists(self, mod):
        return os.path.isdir(os.path.join(self.repo, "design", "concepts", os.path.basename(mod.rstrip("/"))))

    def note(self, item, said, text, why, per_ruling=None):
        auth = ["--per-ruling", per_ruling] if per_ruling else ["--owner-said", said]
        self._run([sys.executable, CLI, "note", item, *auth, "--text", text, "--seat", self.seat, "--why", why],
                  time_budget.RIMFLOW_S)  # budget: class=rimflow
        ev = self._event(item, said, per_ruling)
        if ev is None:
            raise RuntimeError("rimflow note exited 0, but OWNER.jsonl holds no note on %s with %s" % (
                item, "the ruling %s" % per_ruling if per_ruling else "his words"))
        return ev

    def _event(self, item, said, per_ruling=None):
        p = os.path.join(self.repo, EVENTS, "OWNER.jsonl")
        want = " ".join(said.split())
        with open(p, encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        for ln in reversed(lines):
            try:
                e = json.loads(ln)
            except ValueError:
                continue
            if e.get("event") != "note" or e.get("id") != item:
                continue
            if (e.get("perRuling") == per_ruling) if per_ruling else (" ".join((e.get("ownerSaid") or "").split()) == want):
                return e
        return None

    def hold(self, mod, said, date):
        r = subprocess.run([sys.executable, HOLD, "hold", mod, "--said", said, "--date", date], cwd=self.repo,
                           capture_output=True, text=True, timeout=time_budget.RIMFLOW_S)  # budget: class=rimflow
        if r.returncode not in (0, 5):      # 5: the store holds it, its mirror alarm is raised (mod_owner_hold.py)
            raise RuntimeError("mod_owner_hold.py hold exit %d: %s" % (r.returncode, (r.stderr or r.stdout).strip()[-400:]))  # cut-ok: message

    def park(self, iid, said, reason, why, per_ruling=None):
        auth = ["--per-ruling", per_ruling] if per_ruling else ["--owner-said", said]
        self._run([sys.executable, CLI, "block", iid, "--kind", "owner", *auth, "--reason", reason, "--why", why],
                  time_budget.RIMFLOW_S)  # budget: class=rimflow

    def file(self, name, title, caused_by, why):
        self._run([sys.executable, CLI, "file", name, "--for", self.seat, "--kind", "owed", "--title", title,
                   "--caused-by", caused_by, "--seat", self.seat, "--why", why], time_budget.RIMFLOW_S)  # budget: class=rimflow

    def _publish(self, args):
        t0 = time.monotonic()
        r = subprocess.run([os.path.join(self.repo, "publish")] + args, cwd=self.repo, capture_output=True, text=True,
                           timeout=time_budget.PUBLISH_S)  # budget: class=publish
        m = re.search(r"^PUBLISHED ([0-9a-f]{40})", r.stdout, re.M)
        if r.returncode or not m:
            raise RuntimeError("./publish exit %d: %s" % (r.returncode, (r.stderr or r.stdout).strip()[-400:]))  # cut-ok: message
        return m.group(1), time.monotonic() - t0

    def publish_ledger(self, msg):
        import ledger_landing
        shards = sorted({os.path.join(EVENTS, "OWNER.jsonl"), os.path.join(EVENTS, "%s.jsonl" % self.seat)})
        return self._publish(ledger_landing.publish_argv(msg, shards, pub=[]))


def main(argv=None):
    return run(parse(argv), Doors())


if __name__ == "__main__":
    sys.exit(main())
