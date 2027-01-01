#!/usr/bin/env python3
"""prove_beskar_claim.py - the live proof of the Mandalorian answer to stolen beskar. No AI.

    python3 src/RimMandrake/rimflow/game_lock.py run Steve2 --for "beskar claim proof (about 20 min)" -- \\
        python3 src/RimUtinni/BeskarArmorer/prove_beskar_claim.py [scenario ...]

It wants a game that runs with the tier beskar_armorer (modset_builder.py), held by the caller. It starts a debug colony when none is up.
The hands are Source/ClaimProbe.cs, called by name through jawa/static_call. Each scenario begins clean, so one can run alone, and two
games can share the list. A row is PASS, FAIL or UNMEASURED (the game could not be read); exit 1 on a FAIL, 2 on UNMEASURED only.
Pictures and rows go to <agent storage>/scratch/beskar_claim/, the rows under the names of the scenarios that ran.
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_WIN = "D:\\ClaudeWork\\rimmandrake\\scratch\\beskar_claim"
OUT = "/mnt/d/ClaudeWork/rimmandrake/scratch/beskar_claim"
TYPE = "RimMandrake.Utinni.BeskarArmorer.ClaimProbe"
ROWS = []


def row(name, ok, detail):
    ROWS.append({"row": name, "result": {True: "PASS", False: "FAIL", None: "UNMEASURED"}[ok], "detail": str(detail)[:900]})
    print("  %-10s %-44s %s" % (ROWS[-1]["result"], name, str(detail)[:330]), flush=True)


class NoReading(Exception):
    pass


class Hands:
    def __init__(self):
        sys.path.insert(0, HERE)
        from prove_beskar_armorer import Game
        self.g = Game()

    def do(self, method, arg=None):
        p = {"type": TYPE, "method": method}
        if arg is not None:
            p["args"] = arg
        r = self.g.call("jawa/static_call", **p)
        text = r.get("result") if isinstance(r, dict) else None
        if not isinstance(text, str) or not text.startswith("{"):
            raise NoReading("%s: %s" % (method, str(r)[:500]))
        return json.loads(text)

    def status(self):
        return self.do("Status")

    def until(self, test, looks=60, step=250):
        """Play until test(status) holds. The step tool gives back what the frame allowed: read the tick, never count on a total."""
        s = self.status()
        for _ in range(looks):
            if test(s):
                return s, True
            self.g.ticks(step)
            s = self.status()
        return s, bool(test(s))

    def shot(self, name, s, half=14):
        self.do("LookAtThem")
        x, z = max(0, int(s["spotX"]) - half), max(0, int(s["spotZ"]) - half)
        r = self.g.call("jawa/artboard_capture", x=x, z=z, w=2 * half, h=2 * half, ppc=32, frames=6, path=OUT_WIN + "\\" + name + ".png")
        print("     picture", name, str(r)[:200], flush=True)


def brief(s):
    return {k: s[k] for k in ("phase", "group", "standing", "held", "laid", "ready", "blackstar", "claimants", "clanStanding", "jobs", "clanJobs") if k in s}


def come(h, name, looks=12):
    s, ok = h.until(lambda s: s["phase"] == "Asking", looks, 60)
    row(name, ok, brief(s))
    return s, ok


def quiet_for(h, ticks):
    t0 = int(h.status()["tick"])
    s, ok = h.until(lambda s: int(s["tick"]) - t0 >= ticks or s["phase"] != "Quiet", 40, 120)
    return s, ok and s["phase"] == "Quiet"


def sc_untouched(h):
    f = h.do("Fallen")
    row("untouched.he_wears_beskar", int(f["beskarOnHim"]) > 0, f)
    s, ok = quiet_for(h, 600)
    row("untouched.nobody_comes", ok, brief(s))


def sc_loot_and_keep(h):
    """Strip the dead man, put the helmet on, let the time run out."""
    h.do("Fallen")
    company = h.status()["blackstar"]
    h.do("Strip")
    s, ok = h.until(lambda s: "helmet" in h.do("WearHelmet"), 20, 120)
    row("loot.stripped", ok, brief(s))
    s, ok = come(h, "loot.they_come_when_it_is_worn", 40)
    if not ok:
        return
    row("loot.all_of_them", s["group"] == s["full"] and float(s["ready"]) < 1.5 and int(s["group"]) >= 4, {k: s[k] for k in ("group", "full", "towns", "ready")})
    row("loot.only_mandalorians", s["kinds"] == "RUT_Jawa_Blackstar_Heavy", s["kinds"])
    row("loot.the_piece_is_named", "elmet" in s["held"] and "Give back the beskar" in s["letters"], s["held"] + " / " + s["letters"])
    row("loot.they_ask_as_no_enemy", s["claimants"] == "Neutral" and s["blackstar"] == company, brief(s))
    s, ok = h.until(lambda s: int(s["atSpot"]) >= int(s["group"]) * 0.8, 40, 250)
    row("loot.they_stand_off", ok and int(s["nearestClan"]) >= 8, {k: s[k] for k in ("atSpot", "group", "nearestClan", "jobs")})
    h.shot("asking", s)
    h.do("RunOut")
    s, ok = h.until(lambda s: s["phase"] == "Attacking", 12, 60)
    row("loot.time_over_all_attack", ok and s["claimants"] == "Hostile" and s["standing"] == s["group"], brief(s))
    row("loot.company_stays_as_it_was", s["blackstar"] == company, s["blackstar"] + " before " + company)
    s, ok = h.until(lambda s: s["phase"] in ("Leaving", "Quiet"), 80, 500)
    row("loot.they_take_it_and_go", ok and int(s["clanHolds"]) == 0, brief(s))
    s, ok = h.until(lambda s: s["phase"] == "Quiet", 60, 500)
    row("loot.all_gone_and_even", ok and int(s["group"]) == 0 and s["claimants"] == "Neutral", brief(s))


def hand_over(h, name, s):
    n, clan = s["group"], s["clanStanding"]
    h.do("Agree")
    s, ok = h.until(lambda s: s["laid"] != "" or s["phase"] != "Asking", 400, 20)      # a piece lies for a moment only: short steps
    row(name + ".a_jawa_sets_it_down", ok and s["phase"] == "Asking" and s["laid"] != "", brief(s))
    h.shot(name + "_set_down", s)
    s, ok = h.until(lambda s: s["phase"] in ("Leaving", "Quiet", "Attacking"), 60, 120)
    row(name + ".they_take_it_and_it_is_even", ok and s["phase"] != "Attacking" and s["claimants"] == "Neutral" and s["clanStanding"] == clan, brief(s))
    s, ok = h.until(lambda s: s["phase"] == "Quiet", 60, 500)
    row(name + ".they_leave", ok and s["held"] == "" and float(s["ready"]) + len([f for f in s["fallen"].split("; ") if f]) >= int(n), dict(brief(s), fallen=s["fallen"]))      # one who dies on the way out is no longer theirs to send


def sc_hand_over(h):
    h.do("Give", "worn")
    s, ok = come(h, "hand.they_come")
    if ok:
        s, _ = h.until(lambda s: int(s["atSpot"]) >= int(s["group"]) * 0.8, 40, 250)
        hand_over(h, "hand", s)


def sc_store(h):
    h.do("Give", "100")
    s, ok = come(h, "store.metal_in_the_store_brings_them")
    if ok:
        row("store.metal_is_named", "eskar x100" in s["held"], s["held"])
        hand_over(h, "store", s)


def sc_reload(h):
    """A save made while they wait is loaded: the same group waits on the same clock, and the hand-over still works."""
    h.do("Give", "worn")
    s, ok = come(h, "reload.they_come")
    if not ok:
        return
    was = h.do("Clock")
    h.g.call("rimworld/save_game", saveName="beskar_claim_reload")
    h.do("RunOut")      # the running game's deadline now differs from the saved one: only a load brings the saved one back
    h.g.call("rimworld/load_game", saveName="beskar_claim_reload")
    for wait in range(60):      # the old game still answers before the load begins, and none answers while the save is read
        try:
            s, now = h.status(), h.do("Clock")
            if now["deadline"] == was["deadline"] or wait == 59:
                break
        except NoReading:
            if wait == 59:
                raise
        time.sleep(1)
    row("reload.they_still_wait", s["phase"] == "Asking" and s["standing"] == was["standing"] and s["held"] != "", brief(s))
    row("reload.the_same_clock_and_letter", now["deadline"] == was["deadline"] and now["letter"] == was["letter"] == "True", dict(was=was, now=now))
    hand_over(h, "reload", s)


def sc_refuse(h):
    h.do("Give", "worn")
    s, ok = come(h, "refuse.they_come")
    if ok:
        h.do("Refuse")
        s, ok = h.until(lambda s: s["phase"] == "Attacking", 6, 60)
        row("refuse.they_attack", ok and s["claimants"] == "Hostile", brief(s))


def sc_shoot_first(h):
    h.do("Give", "worn")
    s, ok = come(h, "shoot.they_come")
    if ok:
        h.do("ShootFirst")
        s, ok = h.until(lambda s: s["phase"] == "Attacking", 6, 60)
        row("shoot.they_attack", ok and s["claimants"] == "Hostile", brief(s))


def sc_they_come_again(h):
    h.do("Give", "worn")
    s, ok = come(h, "again.they_come")
    if not ok:
        return
    full = int(s["full"])
    h.do("Refuse")
    h.until(lambda s: s["phase"] == "Attacking", 6, 60)
    h.do("KillGroup")
    s, ok = h.until(lambda s: s["phase"] == "Quiet", 8, 60)
    row("again.beaten", ok and "are beaten" in s["letters"] and 9.5 < float(s["daysToReturn"]) <= 10, {k: s[k] for k in ("phase", "daysToReturn", "letters")})
    h.do("DaysPass", "9")
    s, ok = quiet_for(h, 300)
    row("again.not_before_their_day", ok, brief(s))
    h.do("DaysPass", "1")
    s, ok = come(h, "again.on_their_day")
    row("again.all_that_they_have_by_then", ok and full * 0.6 <= int(s["group"]) <= full * 0.72 and s["claimants"] == "Neutral", {k: s[k] for k in ("group", "full", "claimants")})


def sc_forged(h):
    f = h.do("WearForged")
    row("forged.marked", f["forged"] == "True", f)
    s, ok = quiet_for(h, 600)
    row("forged.nobody_comes", ok and int(s["clanHolds"]) == 1, brief(s))


def sc_cost(h):
    c = h.do("Cost")
    row("cost.quiet_look", float(c["medianMicroseconds"]) < 1000, c)
    h.do("Give", "worn")
    come(h, "cost.they_come")
    c = h.do("Cost")
    row("cost.asking_look", float(c["medianMicroseconds"]) < 2000, c)


def sc_caravan(h):
    """Last: two colonists leave the home map."""
    c = h.do("Caravan")
    s, ok = come(h, "caravan.they_find_it", 30)
    if not ok:
        return
    row("caravan.on_a_map_of_its_own", s["home"] == "False" and s["group"] == s["full"], dict(brief(s), caravan=c))
    h.shot("caravan_asking", s)
    hand_over(h, "caravan", s)


SCENARIOS = [sc_untouched, sc_loot_and_keep, sc_hand_over, sc_store, sc_reload, sc_refuse, sc_shoot_first, sc_they_come_again, sc_forged, sc_cost, sc_caravan]


def drive(names):
    known = [f.__name__[3:] for f in SCENARIOS]
    unknown = [n for n in names if n not in known]
    if unknown:
        sys.exit("no scenario %s; there are: %s" % (", ".join(unknown), " ".join(known)))
    os.makedirs(OUT_WIN, exist_ok=True)
    h = Hands()
    if h.g.call("rimworld/get_game_info").get("status") != "game_loaded":
        h.g.call("rimworld/start_debug_game_ready", readiness="playable", timeoutMs=250000, pauseIfNeeded=True)
    for f in SCENARIOS:
        name = f.__name__[3:]
        if names and name not in names:
            continue
        print(name, flush=True)
        t = time.time()
        try:
            h.do("Clean")
            f(h)
        except Exception as e:      # one scenario that breaks leaves the others their turn
            row(name + ".broke", None, "%s: %s" % (type(e).__name__, e))
        print("  %.0f s" % (time.time() - t), flush=True)
    with open(os.path.join(OUT_WIN, "rows_%s.json" % ("_".join(names) or "all")), "w") as f:
        json.dump({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "rows": ROWS}, f, indent=1)
    bad = {k: [r["row"] for r in ROWS if r["result"] == k] for k in ("FAIL", "UNMEASURED")}
    print("%d rows, FAIL: %s, UNMEASURED: %s" % (len(ROWS), bad["FAIL"] or "none", bad["UNMEASURED"] or "none"))
    return 1 if bad["FAIL"] else 2 if bad["UNMEASURED"] else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scenario", nargs="*", help="none: all of them. One or more of: " + " ".join(f.__name__[3:] for f in SCENARIOS))
    names = ap.parse_args().scenario
    if sys.platform == "win32":      # the bridge listens on the Windows loopback, which WSL cannot reach
        return drive(names)
    os.makedirs(OUT, exist_ok=True)
    me = subprocess.run(["wslpath", "-w", os.path.abspath(__file__)], capture_output=True, text=True).stdout.strip()
    return subprocess.run(["python.exe", me] + names).returncode


if __name__ == "__main__":
    sys.exit(main())
