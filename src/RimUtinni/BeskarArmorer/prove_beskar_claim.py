#!/usr/bin/env python3
"""prove_beskar_claim.py - the live proof of the Mandalorian answer to stolen beskar. No AI.

    python3 src/RimMandrake/rimflow/game_lock.py run Steve2 --for "beskar claim proof (about 20 min)" -- \\
        python3 src/RimUtinni/BeskarArmorer/prove_beskar_claim.py [scenario ...]

It wants a game that runs with the tier beskar_word (modset_builder.py), held by the caller. The scenario no_property is the only one that
wants the tier beskar_armorer, which is the same list without the Property mod. It starts a debug colony when none is up.
The hands are Source/ClaimProbe.cs and Source/ClaimWordProbe.cs, called by name through jawa/static_call. Each scenario begins clean, so one can run alone, and two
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
    return {k: s[k] for k in ("phase", "group", "standing", "held", "laid", "ready", "blackstar", "claimants", "clanStanding", "words", "heard", "asksWho", "astray", "jobs", "clanJobs", "letters") if k in s}


def words(h, more=None, looks=20):
    """The words on their way, read until there are `more` of them: a trade is looked at by the frame, a town every 250 ticks."""
    w = h.do("Words")
    for _ in range(looks):
        if more is None or int(w["onTheWay"]) >= more:
            break
        time.sleep(0.2)
        w = h.do("Words")
    return w


def tell(h, name):
    """The quick way to a word that has arrived: one who wears the helmet deals with a merchant, and the day of the talk is over."""
    h.do("MerchantComes")
    h.do("Deal")
    w = words(h, 1)
    h.do("EndDeal", "cancel")
    h.do("MerchantGoes")
    if int(w["onTheWay"]) != 1:
        row(name + ".told", False, w)
    h.do("Hurry", "1")


def secret(h, name, ticks=600):
    """Nobody noticed, nobody comes, and days later still nobody."""
    s, ok = quiet_for(h, ticks)
    row(name + ".no_word_starts", ok and int(s["words"]) == 0, brief(s))
    h.do("Hurry", "3")
    h.do("DaysPass", "3")
    s, ok = quiet_for(h, 600)
    row(name + ".nobody_comes", ok, brief(s))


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
    secret(h, "untouched")


def sc_loot_and_keep(h):
    """Strip the dead man and put the helmet on: nobody hears of it. Then the wearer deals with a merchant; let the time run out."""
    h.do("Fallen")
    company = h.status()["blackstar"]
    h.do("Strip")
    s, ok = h.until(lambda s: "helmet" in h.do("WearHelmet"), 20, 120)
    row("loot.stripped", ok, brief(s))
    h.until(lambda s: int(s["clanHolds"]) > 0, 20, 120)
    secret(h, "loot")
    tell(h, "loot")
    s, ok = come(h, "loot.they_come_on_the_word", 40)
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
    tell(h, "hand")
    s, ok = come(h, "hand.they_come")
    if ok:
        s, _ = h.until(lambda s: int(s["atSpot"]) >= int(s["group"]) * 0.8, 40, 250)
        hand_over(h, "hand", s)


def sc_stray(h):
    """One who was down and stands again has lost his group: he still waits with the others, and goes home with them."""
    h.do("Give", "worn")
    tell(h, "stray")
    s, ok = come(h, "stray.they_come")
    if ok:
        h.do("Stray")
        n = s["group"]
        s, ok = h.until(lambda s: s["astray"] == "", 6, 60)
        h.until(lambda s: int(s["group"]) < int(n), 10, 120)      # on his own he walks off the map
        s = h.status()
        row("stray.he_is_with_them_again", ok and s["group"] == n, brief(s))
        hand_over(h, "stray", s)


def sc_store(h):
    """Metal in the store is a secret. Put up for sale, it is none, also when the clan takes the offer back."""
    h.do("Give", "75")
    secret(h, "store")
    h.do("MerchantComes")
    h.do("Deal")
    time.sleep(1)
    w = words(h)
    row("offer.a_trade_without_it_starts_no_word", int(w["onTheWay"]) == 0, w)
    o = h.do("Offer", "75")
    w = words(h, 1)
    e = h.do("EndDeal", "cancel")
    row("offer.taken_back_and_still_noticed", o.get("act") == "PlayerSells" and int(w["onTheWay"]) == 1 and e["traded"] == "False" and e["metalAtHome"] == "75", [o, w, e])
    row("offer.the_player_feels_it", "a long time at the" in w["told"], w["told"])
    h.do("MerchantGoes")
    h.do("Hurry", "1")
    s, ok = come(h, "offer.they_come")
    if ok:
        row("offer.the_letter_says_how_they_heard", "You offered it for sale to" in h.do("LetterText")["text"], h.do("LetterText"))
        row("store.what_was_offered_is_named", "eskar x75" in s["held"], [s["held"], o])
        hand_over(h, "store", s)


def sc_reload(h):
    """A save made while they wait is loaded: the same group waits on the same clock, and the hand-over still works."""
    h.do("Give", "worn")
    tell(h, "reload")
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
    tell(h, "refuse")
    s, ok = come(h, "refuse.they_come")
    if ok:
        h.do("Refuse")
        s, ok = h.until(lambda s: s["phase"] == "Attacking", 6, 60)
        row("refuse.they_attack", ok and s["claimants"] == "Hostile", brief(s))


def sc_shoot_first(h):
    h.do("Give", "worn")
    tell(h, "shoot")
    s, ok = come(h, "shoot.they_come")
    if ok:
        h.do("ShootFirst")
        s, ok = h.until(lambda s: s["phase"] == "Attacking", 6, 60)
        row("shoot.they_attack", ok and s["claimants"] == "Hostile", brief(s))


def sc_they_come_again(h):
    h.do("Give", "worn")
    tell(h, "again")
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
    h.do("MerchantComes")
    h.do("Deal")
    time.sleep(1)
    row("forged.shown_to_a_trader_and_no_word", int(words(h)["onTheWay"]) == 0, words(h))
    h.do("EndDeal", "cancel")
    h.do("MerchantGoes")
    secret(h, "forged")
    row("forged.the_clan_keeps_it", int(h.status()["clanHolds"]) == 1, brief(h.status()))


def sc_cost(h):
    c = h.do("Cost")
    row("cost.quiet_look", float(c["medianMicroseconds"]) < 1000, c)
    h.do("Give", "worn")
    tell(h, "cost")
    come(h, "cost.they_come")
    c = h.do("Cost")
    row("cost.asking_look", float(c["medianMicroseconds"]) < 2000, c)


def sc_caravan(h):
    """A town looks at the wearer. They find the caravan when it has left the town."""
    c = h.do("CaravanInTown", "worn")
    s, ok = h.until(lambda s: int(s["words"]) > 0, 20, 60)
    w = words(h)
    row("town.a_town_notices_the_wearer", ok and c["visits"] == c["town"], dict(c, **w))
    row("town.the_player_feels_it", "People in " + c["town"] + " look a long time at the" in w["told"], w["told"])
    h.do("CaravanGoesOn")
    s, ok = quiet_for(h, 600)
    row("town.not_before_the_word_arrives", ok and int(s["words"]) == 1, brief(s))
    h.do("Hurry", "1")
    s, ok = come(h, "town.they_find_the_caravan", 30)
    if not ok:
        return
    row("town.the_letter_says_how_they_heard", "You were seen wearing it in " + c["town"] in h.do("LetterText")["text"], h.do("LetterText"))
    row("caravan.on_a_map_of_its_own", s["home"] == "False" and s["group"] == s["full"], dict(brief(s), caravan=c))
    h.shot("caravan_asking", s)
    hand_over(h, "caravan", s)


def sc_town_pack(h):
    c = h.do("CaravanInTown", "pack")
    row("pack.the_caravan_is_in_town", c["visits"] == c["town"], c)
    secret(h, "pack")


def sc_town_map(h):
    """The same on the map of a town, at peace; and in a fight there, which is a fight far away."""
    f = h.do("OnTownMap", "war")
    s, ok = quiet_for(h, 600)
    row("far_fight.no_word_starts", ok and f["hostile"] == "True" and int(s["words"]) == 0, [f, brief(s)])
    h.do("Clean")
    f = h.do("OnTownMap", "peace")
    s, ok = h.until(lambda s: int(s["words"]) > 0, 20, 60)
    row("town_map.somebody_notices", ok and f["hostile"] == "False", [h.do("TownSight"), f, words(h)])


def sc_trader(h):
    """A merchant at home sees the wearer. A voice on the comms does not."""
    h.do("Give", "worn")
    h.do("DealOverComms")
    time.sleep(1)
    w = words(h)
    row("comms.a_voice_sees_nothing", int(w["onTheWay"]) == 0, w)
    h.do("EndDeal", "cancel")
    h.do("MerchantComes")
    secret(h, "trader_near_but_no_dealing")
    h.do("Deal")
    w = words(h, 1)
    row("trader.he_notices", int(w["onTheWay"]) == 1, w)
    row("trader.the_player_feels_it", "The trader looks a long time at the" in w["told"], w["told"])
    h.do("EndDeal", "cancel")
    h.do("MerchantGoes")
    w = h.do("HelmetGoes", "store")      # hidden at home before they come: the word has named it
    s, ok = quiet_for(h, 600)
    row("trader.not_before_the_word_arrives", ok and int(s["words"]) == 1, brief(s))
    h.do("Hurry", "1")
    s, ok = come(h, "trader.they_come")
    if ok:
        row("trader.the_letter_says_how_they_heard", "You wore it when you dealt with" in h.do("LetterText")["text"] and "elmet" in s["held"], [h.do("LetterText"), s["held"]])


def sc_real_day(h):
    """The one scenario that plays the day of the talk."""
    h.do("Give", "worn")
    h.do("MerchantComes")
    h.do("Deal")
    w = words(h, 1)
    h.do("EndDeal", "cancel")
    h.do("MerchantGoes")
    t0 = int(w["tick"])
    s, _ = h.until(lambda s: int(s["tick"]) - t0 >= 57000 or s["phase"] != "Quiet", 200, 1500)
    row("day.nobody_before_the_day_is_over", s["phase"] == "Quiet" and int(s["tick"]) - t0 >= 57000, dict(brief(s), ticks=int(s["tick"]) - t0))
    s, ok = h.until(lambda s: s["phase"] == "Asking", 60, 120)
    row("day.they_come_after_about_a_day", ok and 60000 <= int(s["tick"]) - t0 <= 64000, dict(brief(s), ticks=int(s["tick"]) - t0))


def sc_only_what_they_know(h):
    """They ask for what the word named and for what they see: metal in the store stays a secret, a helmet before their eyes does not."""
    h.do("Give", "worn")
    h.do("Give", "50")
    tell(h, "know")
    s, ok = come(h, "know.they_come")
    if not ok:
        return
    row("know.the_metal_stays_a_secret", "elmet" in s["held"] and "eskar x" not in s["held"], s["held"])
    h.do("StandBeforeThem", "pack")
    s, _ = h.until(lambda s: False, 3, 60)
    row("know.a_pack_is_shut", "x2" not in s["held"], s["held"])
    h.do("StandBeforeThem", "worn")
    s, ok = h.until(lambda s: "x2" in s["held"], 10, 60)
    row("know.what_they_see_they_ask_for", ok and "eskar x" not in s["held"], s["held"])


def sc_who_has_it(h):
    """Sold before they come: they still come, and ask who has it. Told, they go; not told, they attack."""
    for name, act in (("who", "Answer"), ("who_refused", "Refuse")):
        h.do("Clean")
        h.do("Give", "75")
        h.do("MerchantComes")
        h.do("Deal")
        h.do("Offer", "75")
        w = words(h, 1)
        e = h.do("EndDeal", "accept")
        h.do("MerchantGoes")
        row(name + ".sold", e["traded"] == "True" and e["metalAtHome"] == "0" and int(w["onTheWay"]) == 1, [e, w])
        h.do("Hurry", "1")
        s, ok = come(h, name + ".they_still_come")
        if not ok:
            continue
        text = h.do("LetterText")["text"]
        row(name + ".they_ask_who_has_it", s["asksWho"] == "True" and "Who has the beskar?" in s["letters"] and "Who has it now?" in text and "has it" in s["whoHas"], [s["whoHas"], text])
        h.do(act)
        if act == "Answer":
            s, ok = h.until(lambda s: s["phase"] != "Asking", 10, 60)
            row("who.told_they_go", ok and s["phase"] == "Leaving" and s["claimants"] == "Neutral", brief(s))
            s, ok = h.until(lambda s: s["phase"] == "Quiet", 60, 500)
            row("who.all_gone_and_nobody_comes_again", ok and quiet_for(h, 600)[1], brief(s))
        else:
            s, ok = h.until(lambda s: s["phase"] == "Attacking", 10, 60)
            s, _ = h.until(lambda s: s["phase"] != "Attacking", 4, 60)
            row("who_refused.they_attack_and_stay", ok and s["phase"] == "Attacking" and s["claimants"] == "Hostile", brief(s))


def sc_no_property(h):
    """On the list without the Property mod: nobody carries a word."""
    h.do("Give", "worn")
    h.do("MerchantComes")
    h.do("Deal")
    h.do("Offer", "1")
    time.sleep(1)
    h.do("EndDeal", "cancel")
    s, ok = quiet_for(h, 1200)
    row("no_property.nobody_comes", ok and s["words"] == "-1", brief(s))


SCENARIOS = [sc_untouched, sc_loot_and_keep, sc_hand_over, sc_stray, sc_store, sc_reload, sc_refuse, sc_shoot_first, sc_they_come_again, sc_forged, sc_cost, sc_trader, sc_only_what_they_know, sc_who_has_it,
             sc_town_pack, sc_caravan, sc_town_map, sc_real_day]
ON_ITS_OWN_LIST = [sc_no_property]


def drive(names):
    known = [f.__name__[3:] for f in SCENARIOS + ON_ITS_OWN_LIST]
    unknown = [n for n in names if n not in known]
    if unknown:
        sys.exit("no scenario %s; there are: %s" % (", ".join(unknown), " ".join(known)))
    os.makedirs(OUT_WIN, exist_ok=True)
    h = Hands()
    if h.g.call("rimworld/get_game_info").get("status") != "game_loaded":
        h.g.call("rimworld/start_debug_game_ready", readiness="playable", timeoutMs=250000, pauseIfNeeded=True)
    for f in SCENARIOS + ON_ITS_OWN_LIST:
        name = f.__name__[3:]
        if name not in names and (names or f in ON_ITS_OWN_LIST):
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
    ap.add_argument("scenario", nargs="*", help="none: all of them. One or more of: " + " ".join(f.__name__[3:] for f in SCENARIOS + ON_ITS_OWN_LIST))
    names = ap.parse_args().scenario
    if sys.platform == "win32":      # the bridge listens on the Windows loopback, which WSL cannot reach
        return drive(names)
    os.makedirs(OUT, exist_ok=True)
    me = subprocess.run(["wslpath", "-w", os.path.abspath(__file__)], capture_output=True, text=True).stdout.strip()
    return subprocess.run(["python.exe", me] + names).returncode


if __name__ == "__main__":
    sys.exit(main())
