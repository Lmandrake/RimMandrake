#!/usr/bin/env python3
"""host_work_switch.py - the one switch that says a machine's Claude work is pipeline improvements only.

The owner, 2026-11-24: SteveDesktop works pipeline improvements only, with its own tickets first. Until 2026-11-25 that
order lived in one stop file (Archmagi's testq/fill.stop) and in the Conductor's memory. The steward aged the file into
a fault after 60 min, an Operations run wrote an expiry into it, a Conductor role run scheduled its removal, and at 12:00 PM
PST 2026-11-25 the idle filler started a DivingInteraction guard job on SteveDesktop (item
RIMMANDRAKE_VET_WORK_BOUND_FOR_STEVEDESKTOP_HE_SAW_FIREHAWK_AGAIN).

The owner's card of 2026-11-25 11:02 PM PST ("Tests of live mods", his words: "(1) as well as pipeline updates/upgrades.")
set the line between the two kinds of work. The switch binds Claude work: a Claude run that builds or fixes a mod is not
sent to the machine. A scripted in-game test job (no model call) of a LIVE mod runs on the machine's games all the same.
A live mod is in the Maturation Pipeline's advancing list, is not on the owner's hold and is not switched off (`pipe show`
reads it ON). A test job of any other mod stays refused (testq/pipeline_admit.live_mod is the one reader).

The switch lives in the control store (`host_work_switch.switches`, item
RIMMANDRAKE_MOVE_HOLDS_AND_PAUSES_INTO_STORE_ONE_HOME): a set or a lift is a store act with its authority and binds at
once; SteveDesktop reads Archmagi's pushed store snapshot. host_work_switch.json keeps only the lifted history from
before the move. It has no expiry: it stays until he or the Conductor lifts it. RM_HOST_SWITCH_FILE (or an explicit path)
names a switch file instead of the store, for tests; only then does --publish land that file.

  python3 src/RimMandrake/rimflow/host_work_switch.py show
  python3 src/RimMandrake/rimflow/host_work_switch.py set SteveDesktop --said "<his words>"
  python3 src/RimMandrake/rimflow/host_work_switch.py lift SteveDesktop --said "<his words>"
  python3 src/RimMandrake/rimflow/host_work_switch.py lift SteveDesktop --per-ruling \
      RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "<act and reason>"   (Conductor window only)

Readers (each refuses mod work for a switched host, and names the lift):
  testq pipeline_admit.switch_refusal(job)   submit, the fault-window rerun: a test job (chains, rows, --full, a
                                              stage-6 checks job) of a mod that is not live, for the SteveDesktop lane; a
                                              job of a live mod and a --proofs job pass
  testq fill_plan                             verdict "switched": the idle filler queues nothing for a mod that is not live
  testq steward                               SWITCHED is intentional and settled, never a fault
  work_bundle                                 a mod bundle is not sent to, or launched on, a switched host
  list_dispatch.switch_refuses                a ticket of a mod gets no room on a switched host (whole_jobs, codex_host,
                                              stage_host and work_router reach it)
  maturation_now                              the status page shows the switch

An unreadable switch (store or file) reads as SWITCHED for every host (could not look): nothing is admitted that cannot be shown
allowed.
"""
import argparse
import datetime
import json
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:    # before any sibling import: testq's pipeline_admit loads this file by path (JZIADU)
    sys.path.insert(0, HERE)
if __package__:
    from .settings_source import settings_path
else:
    from settings_source import settings_path
PATH = os.path.join(HERE, "host_work_switch.json")
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CONDUCTOR_ACT = "RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS"
import game_names as GN
HOSTS = {k: names[1] for k, names in GN.MACHINE_NAMES.items()}      # key -> the stored name
SHOW = {k: names[0] for k, names in GN.MACHINE_NAMES.items()}       # key -> the name a person reads
LIFT = 'python3 src/RimMandrake/rimflow/host_work_switch.py lift %s --said "<his words>"'
MODE = "pipeline"      # the one mode: Claude work is pipeline improvements only; test jobs of live mods still run
UNREADABLE = "could not look: the host work switch cannot be read"     # the text of an unreadable file, matched by readers


class Unreadable(Exception):
    pass


def host_key(name):
    k = GN.machine_key(name) or str(name or "").strip().lower()
    for prefix in ("stevedesktop", "archmagi"):
        if k.startswith(prefix):     # stevedesktop.b, Steve2's lock key, is the same machine
            return prefix
    if k in ("steve1", "steve2", "steve3", "steve"):
        return "stevedesktop"
    if k in ("archbig", "archsmall"):
        return "archmagi"
    raise ValueError("unknown machine %r (known: %s)" % (name, ", ".join(sorted(SHOW.values()))))


def known(name):
    """-> True when NAME is a machine (or one of its games) that this file can switch."""
    k = GN.machine_key(name) or str(name or "").strip().lower()
    return k.startswith(("stevedesktop", "archmagi")) or k in ("steve1", "steve2", "steve3", "steve", "archbig", "archsmall")


def _explicit_path(path=None):
    return path or os.environ.get("RM_HOST_SWITCH_FILE")


def _under_selftest():
    return bool(os.environ.get("RM_UNDER_SELFTEST")) or os.path.basename(sys.argv[0] or "").startswith("selftest")


def load(path=None):
    """-> {host key: row}. Reads `host_work_switch.switches` from the control store (or an explicit file/RM_HOST_SWITCH_FILE
    when given). Raises Unreadable when the store or file cannot be read. A test process that names no file reads the test
    store (empty in fixture -> {})."""
    exp = _explicit_path(path)
    if exp:
        p = settings_path(exp)
        try:
            with open(p, encoding="utf-8") as f:
                doc = json.load(f)
            rows = doc["switches"]
            if not isinstance(rows, list):
                raise TypeError("switches must be a list")
            return {host_key(r["host"]): r for r in rows}
        except (OSError, ValueError, KeyError, TypeError) as e:
            raise Unreadable("%s: %s" % (p, e))
    import control as C
    import control_settings as S
    try:
        rows = S.setting("host_work_switch.switches")
        if not isinstance(rows, list):
            raise TypeError("switches must be a list")
        return {host_key(r["host"]): r for r in rows}
    except (C.Unreadable, C.Refused, OSError, ValueError, KeyError, TypeError) as e:
        raise Unreadable("control store: %s" % e)


def switched(host, path=None):
    """-> the text of the switch on HOST (pipeline work only), or None. An unreadable file -> a text (could not look)."""
    if not known(host):
        return None     # a machine this file does not know cannot be switched (an answer, not a blind read)
    k = host_key(host)
    try:
        row = load(path).get(k)
    except Unreadable as e:
        return "%s (%s): no mod work is admitted until it reads" % (UNREADABLE, e)
    if not row:
        return None
    by = ("his words, %s: \"%s\"" % (row.get("date"), row.get("said")) if row.get("said") else
          "the Conductor's act, %s: %s" % (row.get("date"), row.get("why")))
    return ("%s: Claude work is pipeline improvements only, and its games run test jobs of live mods (%s); lift: %s"
            % (SHOW[k], by, LIFT % SHOW[k]))


def _authority(said, per_ruling, why, env=None):
    his = isinstance(said, str) and bool(said.strip())
    if his == bool(per_ruling):
        raise ValueError("give his words (--said) or the Conductor's act (--per-ruling %s --why \"...\"), one of them"
                         % CONDUCTOR_ACT)
    if not his:
        if (per_ruling or "").strip() != CONDUCTOR_ACT or not (isinstance(why, str) and why.strip()):
            raise ValueError("the Conductor's act cites --per-ruling %s and carries --why" % CONDUCTOR_ACT)
        import principal
        ok, who = principal.conductor_window(env)
        if not ok:
            raise ValueError("only the Conductor window acts by %s: %s" % (CONDUCTOR_ACT, who))
    return his


def _write(doc, path):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1, ensure_ascii=False)
        f.write("\n")
    os.replace(path + ".tmp", path)


def _doc(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except OSError:
        return {"switches": [], "lifted": []}


def set_switch(host, said=None, per_ruling=None, why=None, path=None, env=None, today=None):
    """Switch HOST to pipeline work only. -> the row. Raises ValueError on a missing or wrong authority."""
    his = _authority(said, per_ruling, why, env)
    k = host_key(host)
    row = {"host": HOSTS[k], "mode": MODE, "date": today or datetime.date.today().isoformat()}
    row.update({"said": said.strip()} if his else {"per_ruling": CONDUCTOR_ACT, "why": why.strip()})
    exp = _explicit_path(path)
    if exp:
        doc = _doc(exp)
        doc.setdefault("switches", [])
        doc["switches"] = [r for r in doc["switches"] if host_key(r["host"]) != k]
        doc["switches"].append(row)
        _write(doc, exp)
        return row
    import control_settings as S
    cur = list(S.setting("host_work_switch.switches"))
    nxt = [r for r in cur if host_key(r["host"]) != k] + [row]
    S.set_values(
        {"host_work_switch.switches": nxt},
        why.strip() if not his else f"host_work_switch set {HOSTS[k]}: {said.strip()}",
        owner_said=said.strip() if his else None,
        per_ruling=None if his else CONDUCTOR_ACT,
    )
    return row


def lift(host, said=None, per_ruling=None, why=None, path=None, env=None, today=None):
    """Lift the switch on HOST. -> the lifted row. Raises KeyError when HOST is not switched, ValueError on authority."""
    his = _authority(said, per_ruling, why, env)
    k = host_key(host)
    exp = _explicit_path(path)
    if exp:
        doc = _doc(exp)
        gone = [r for r in doc.get("switches", []) if host_key(r["host"]) == k]
        if not gone:
            raise KeyError("%s is not switched" % SHOW[k])
        doc["switches"] = [r for r in doc["switches"] if host_key(r["host"]) != k]
        done = dict(gone[0], lifted=today or datetime.date.today().isoformat())
        done.update({"lifted_said": said.strip()} if his else {"lifted_by": "CONDUCTOR", "lifted_why": why.strip()})
        doc.setdefault("lifted", []).append(done)
        _write(doc, exp)
        return done
    import control_settings as S
    cur = list(S.setting("host_work_switch.switches"))
    gone = [r for r in cur if host_key(r["host"]) == k]
    if not gone:
        raise KeyError("%s is not switched" % SHOW[k])
    nxt = [r for r in cur if host_key(r["host"]) != k]
    done = dict(gone[0], lifted=today or datetime.date.today().isoformat())
    done.update({"lifted_said": said.strip()} if his else {"lifted_by": "CONDUCTOR", "lifted_why": why.strip()})
    S.set_values(
        {"host_work_switch.switches": nxt},
        why.strip() if not his else f"host_work_switch lift {HOSTS[k]}: {said.strip()}",
        owner_said=said.strip() if his else None,
        per_ruling=None if his else CONDUCTOR_ACT,
    )
    return done


def _publish(msg):
    """Hand this process to ./publish (it has its own guards and prints PUBLISHED <sha>); never returns."""
    sys.stdout.flush()
    os.chdir(REPO)
    os.execv(os.path.join(REPO, "publish"), ["./publish", "-m", msg, os.path.relpath(PATH, REPO)])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="verb", required=True)
    sub.add_parser("show")
    for verb in ("set", "lift"):
        p = sub.add_parser(verb)
        p.add_argument("host")
        p.add_argument("--said", default=None, help="his words")
        p.add_argument("--per-ruling", default=None, help="the Conductor's act: %s" % CONDUCTOR_ACT)
        p.add_argument("--why", default=None, help="the Conductor's reason (with --per-ruling)")
        p.add_argument("--date", default=None, help="the day of his words or the act (default today)")
        p.add_argument("--publish", action="store_true", help="land the switch file with ./publish")
    o = ap.parse_args(argv)
    if o.verb == "show":
        try:
            rows = load()
        except Unreadable as e:
            print("COULD NOT LOOK: %s" % e)
            return 3
        if not rows:
            print("no machine is switched: every machine takes mod work")
        for k in sorted(rows):
            print(switched(k))
        return 0
    act = set_switch if o.verb == "set" else lift
    import control as C
    try:
        row = act(o.host, said=o.said, per_ruling=o.per_ruling, why=o.why, today=o.date)
    except C.Unreadable as e:
        print("COULD NOT LOOK: %s" % e)
        return 3
    except (ValueError, KeyError, C.Refused) as e:
        print("REFUSED: %s" % (e.args[0] if e.args else e))
        return 1
    print("%s %s: %s" % ("SWITCHED" if o.verb == "set" else "LIFTED", GN.show_machine(row["host"]), json.dumps(row, ensure_ascii=False)))
    if not _explicit_path():
        print("written to control store (binds at once)")
        return 0
    if o.publish:
        return _publish("host_work_switch: %s %s (%s)" % (o.verb, row["host"], (o.said or o.why or "").strip()[:120]))  # cut-ok: a git commit subject; the whole text is in the stored row (danger: a subject of several hundred characters buries the log view)
    print("not landed: run it again with --publish, or ./publish %s" % os.path.relpath(PATH, REPO))
    return 0


if __name__ == "__main__":
    sys.exit(main())
