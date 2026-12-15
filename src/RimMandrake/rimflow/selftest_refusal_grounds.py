#!/usr/bin/env python3
"""selftest_refusal_grounds.py - a judge's NO stands only on the bar's words or a fault a player would mind.

Rule: design/RimMandrake/standing_rulings.md §A judge says NO only for the bar's words or a fault a player minds.
Code: refusal_grounds.py (the reader), judge_beside.normalize_and_classify_verdict (JSON judges), walk_look.read_answer
(the close-zoom walk look), a visit's rows.py through refusal_grounds.read_text (free-text picture judges).
Planted cases, no model and no game:
  - a NO that cites nothing of the bar reads NOTE and decides nothing (the Pyrelands regrow NO of 2026-12-14 verbatim)
  - a NO that quotes the bar stays NO; a NO whose "quote" is not in the bar reads NOTE
  - a NO naming what a player sees stays NO
  - the close-zoom walk-look standard (a real visual fault a player sees) stays a FAULT
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import refusal_grounds as RG  # noqa: E402
import judge_beside as JB  # noqa: E402
import walk_look as WL  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, (": " + detail) if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


# The bar of the Pyrelands regrow check (tree.json grass_carpets_and_regreens, "experience"), cut to its regrow part.
BAR = ("a burned patch of it visibly re-greens within a few days and is largely green again within about a week at "
       "the biome's own heat. It must not read as a scar that stays black for a season.")
# The judge's answer of 2026-12-14 (visit_6/evidence/judges/regrow_v6.txt), word for word.
REGROW_NO = ("VERDICT: NO / CONFIDENCE: high\nWHY: Most of the patch remains grey and bare, especially across the "
             "broad center. Green vegetation is concentrated around the edges, with only scattered patches inside.")
WANT = r"VERDICT:\s*YES"


def _ref(clause="grass_carpets_and_regreens", **kw):
    r = {"clause": clause, "criterion_hash": "h", "evidence": ["evidence/day7.png"],
         "observed": "the regrown grass is drawn ash-grey", "would_pass": "grass drawn green over the patch",
         "criterion_verdict": "sound", "criterion_why": "x",
         "smallest_fix": {"what": "draw it green", "attainable": "yes", "cost": "edit"},
         "key": {"line_item": clause, "target_id": "t", "fault_class": "wrong value"}}
    r.update(kw)
    return r


def _free_text_no_citing_nothing_reads_note():
    got = RG.read_text(REGROW_NO, WANT, BAR)
    check("the regrow NO of 2026-12-14 (no grounds) reads NOTE", got["verdict"] == "NOTE", repr(got))


def _free_text_no_quoting_the_bar_stays_no():
    got = RG.read_text(REGROW_NO + '\nGROUNDS: BAR "largely green again within about a week"', WANT, BAR)
    check("a NO quoting the bar's words stays FAIL", got["verdict"] == "FAIL" and got["grounds"] == "bar", repr(got))
    got = RG.read_text(REGROW_NO + '\nGROUNDS: BAR "Visibly, RE-GREENS within a few days!"', WANT, BAR)
    check("a NO quote matches with case and punctuation normalized",
          got["verdict"] == "FAIL" and got["grounds"] == "bar", repr(got))
    got = RG.read_text(REGROW_NO + '\nGROUNDS: BAR "drawn bright green, never ash-dusted"', WANT, BAR)
    check("a NO whose quote is not in the bar reads NOTE", got["verdict"] == "NOTE", repr(got))
    got = RG.read_text(REGROW_NO + '\nGROUNDS: BAR "green"', WANT, BAR)
    check("a one-word quote reads NOTE", got["verdict"] == "NOTE", repr(got))
    got = RG.read_text(REGROW_NO + '\nGROUNDS: BAR "is largely"', WANT, BAR)
    check("a quote with fewer than two content words reads NOTE", got["verdict"] == "NOTE", repr(got))


def _free_text_player_ground_stays_no():
    got = RG.read_text("VERDICT: NO\nGROUNDS: PLAYER the grass sprites are missing textures, pink squares over the "
                       "whole patch", WANT, BAR)
    check("a NO naming what a player sees stays FAIL", got["verdict"] == "FAIL" and got["grounds"] == "player", repr(got))
    got = RG.read_text("VERDICT: NO\nGROUNDS: PLAYER grey", WANT, BAR)
    check("a one-word player ground reads NOTE", got["verdict"] == "NOTE", repr(got))
    got = RG.read_text("VERDICT: NO\nGROUNDS: PLAYER\nWHY: Most of the patch remains grey and bare, especially "
                       "across the broad center.", WANT, BAR)
    check("a bare GROUNDS: PLAYER line never takes the next line as its sentence", got["verdict"] == "NOTE", repr(got))
    got = RG.read_text("VERDICT: NO\nGROUNDS: BAR\nlargely green again within about a week", WANT, BAR)
    check("a bare GROUNDS: BAR line never takes the next line as its quote", got["verdict"] == "NOTE", repr(got))


def _free_text_other_answers():
    check("a YES reads PASS", RG.read_text("VERDICT: YES / CONFIDENCE: high", WANT, BAR)["verdict"] == "PASS")
    check("no answer reads UNMEASURED, never FAIL",
          RG.read_text("(no answer) Traceback: rc 1", WANT, BAR)["verdict"] == "UNMEASURED")
    check("a choice answer that misses the key stays FAIL",
          RG.read_text("GRASS: A / CONFIDENCE: high\nWHY: x", r"GRASS:\s*B", BAR)["verdict"] == "FAIL")
    got = RG.read_text("DISTINCT: NO / CONFIDENCE: high\nWHY: two look similar", r"DISTINCT:\s*YES", BAR)
    check("a DISTINCT: NO with no grounds reads NOTE", got["verdict"] == "NOTE", repr(got))
    got = RG.read_text("DISTINCT: NO / CONFIDENCE: high\nGROUNDS: PLAYER both weather captures show blank white frames",
                       r"DISTINCT:\s*YES", BAR)
    check("a DISTINCT: NO with valid player grounds stays FAIL",
          got["verdict"] == "FAIL" and got["grounds"] == "player", repr(got))


def _json_refusal_citing_nothing_reads_note_and_passes():
    v = {"verdict": "REFUSE", "refusals": [_ref()], "passed": []}
    out, moved = JB.normalize_and_classify_verdict(v, scope=["grass_carpets_and_regreens"],
                                                  bars={"grass_carpets_and_regreens": BAR}, kind="live_game")
    check("a JSON refusal with no grounds leaves refusals", out.get("refusals") == [], repr(out.get("refusals")))
    check("... and is kept as a note", len(out.get("notes") or []) == 1 and out["notes"][0]["what"], repr(out.get("notes")))
    check("... and decides nothing: verdict PASS, the bar in passed",
          out["verdict"] == "PASS" and any(p.get("clause") == "grass_carpets_and_regreens" for p in out["passed"]),
          repr(out))
    check("... and the move is listed", any(m.get("to") == "note" for m in moved), repr(moved))
    same_bar = {"verdict": "REFUSE", "refusals": [
        _ref(),
        _ref(grounds="player", player_sees="the burned patch renders as a solid magenta square"),
    ], "passed": []}
    out, _ = JB.normalize_and_classify_verdict(same_bar, scope=["grass_carpets_and_regreens"],
                                               bars={"grass_carpets_and_regreens": BAR}, kind="live_game")
    check("a grounded refusal on the same bar keeps the bar out of passed",
          out["verdict"] == "REFUSE" and len(out.get("refusals") or []) == 1
          and len(out.get("notes") or []) == 1
          and not any(p.get("clause") == "grass_carpets_and_regreens" for p in out.get("passed") or ()),
          repr(out))
    with_bucket = {"verdict": "REFUSE", "refusals": [_ref()], "passed": [],
                   "later_stage": [{"clause": "b2", "stage": "in_game", "why": "live only"}]}
    out, _ = JB.normalize_and_classify_verdict(with_bucket, scope=["grass_carpets_and_regreens", "b2"],
                                               bars={"grass_carpets_and_regreens": BAR, "b2": "b2"}, kind="blind_round")
    check("a REFUSE with no refusal left becomes the bucket verdict",
          out["verdict"] == "LATER STAGE" and not out.get("refusals"), repr(out))


def t_a_form_fault_is_asked_again():
    v = {"verdict": "PASS", "refusals": [{}], "passed": []}
    out, _ = JB.normalize_and_classify_verdict(v, scope=["grass_carpets_and_regreens"],
                                              bars={"grass_carpets_and_regreens": BAR}, kind="live_game")
    check("an empty refusal record stays for validate_verdict (a form fault, never a note)",
          out.get("refusals") == [{}] and not out.get("notes") and JB.validate_verdict(out, {"criteria": {}}),
          repr(out))
    for label, bad_ref in (
        ("clause without observation", {"clause": "grass_carpets_and_regreens", "observed": ""}),
        ("observation without clause", {"clause": "", "observed": "the patch stayed bare"}),
    ):
        v = {"verdict": "REFUSE", "refusals": [bad_ref], "passed": []}
        out, _ = JB.normalize_and_classify_verdict(v, scope=["grass_carpets_and_regreens"],
                                                   bars={"grass_carpets_and_regreens": BAR}, kind="live_game")
        check("a refusal with %s stays for validate_verdict (never a note)" % label,
              out.get("refusals") == [bad_ref] and not out.get("notes")
              and bool(JB.validate_verdict(out, {"criteria": {"grass_carpets_and_regreens": "h"}})),
              repr(out))


def _json_refusal_quoting_the_bar_stays_refuse():
    v = {"verdict": "REFUSE", "refusals": [_ref(grounds="bar", bar_quote="largely green again within about a week")]}
    out, _ = JB.normalize_and_classify_verdict(v, scope=["grass_carpets_and_regreens"],
                                              bars={"grass_carpets_and_regreens": BAR}, kind="live_game")
    check("a JSON refusal quoting the bar stays REFUSE", out["verdict"] == "REFUSE" and len(out["refusals"]) == 1, repr(out))
    v = {"verdict": "REFUSE", "refusals": [_ref(grounds="bar", bar_quote="drawn green with no ash")]}
    out, _ = JB.normalize_and_classify_verdict(v, scope=["grass_carpets_and_regreens"],
                                              bars={"grass_carpets_and_regreens": BAR}, kind="live_game")
    check("a JSON refusal whose quote is not in the bar is a note", out["verdict"] == "PASS" and not out["refusals"],
          repr(out))
    v = {"verdict": "REFUSE", "refusals": [_ref(grounds="bar", bar_quote="burn line stalls early")]}
    out, _ = JB.normalize_and_classify_verdict(
        v, scope=["grass_carpets_and_regreens"],
        bars={"grass_carpets_and_regreens": "grass_carpets_and_regreens"}, kind="live_game")
    check("when the packet holds only the bar id, a bar quote is unchecked and the refusal stands",
          out["verdict"] == "REFUSE" and len(out["refusals"]) == 1, repr(out))


def _json_player_refusal_stays_and_mixed_keeps_the_real_one():
    real = _ref(clause="b2", grounds="player", player_sees="the pump draws as a magenta missing-texture square")
    v = {"verdict": "REFUSE", "refusals": [_ref(), real]}
    out, _ = JB.normalize_and_classify_verdict(v, scope=["grass_carpets_and_regreens", "b2"],
                                              bars={"grass_carpets_and_regreens": BAR, "b2": "the pump works"},
                                              kind="live_game")
    check("a player-grounded refusal stays REFUSE beside a note", out["verdict"] == "REFUSE"
          and [r["clause"] for r in out["refusals"]] == ["b2"], repr(out))
    check("... the note's clause passes", any(p.get("clause") == "grass_carpets_and_regreens" for p in out["passed"]))
    short_player = {"verdict": "REFUSE", "refusals": [_ref(grounds="player", player_sees="it looks very grey")]}
    out, _ = JB.normalize_and_classify_verdict(short_player, scope=["grass_carpets_and_regreens"],
                                               bars={"grass_carpets_and_regreens": BAR}, kind="live_game")
    check("a JSON player refusal with fewer than four content words reads as a note",
          out["verdict"] == "PASS" and not out.get("refusals") and len(out.get("notes") or []) == 1, repr(out))


def t_the_walk_look_standard_stands():
    part = {"key": "s1", "crops": [{"room": "c1.png", "name": "c1", "rect": [0, 0, 4, 3]}], "files": {"c1.png": "/x/c1.png"}}
    ans = {"stations": [{"station": "s1", "verdict": "FAULT", "seen": "a lamp and its cord",
                         "checked": ["cord end: thicker than the cord -> wrong"],
                         "faults": [{"tile": "c1.png", "what": "the cord end is twice the cord's width and pasted on"}]}]}
    v, bad = WL.read_answer(ans, part)
    check("a close-zoom walk-look fault stays FAULT on the player ground",
          not bad and v["verdict"] == "FAULT" and v["faults"][0]["grounds"] == "player", repr((v, bad)))


def t_the_rule_is_in_the_judges_prompt():
    check("judge_beside's instructions carry the rule", RG.RULE_TEXT in JB.JUDGE_INSTRUCTIONS)
    check("the instructions ask for grounds on each refusal", "bar_quote" in JB.JUDGE_INSTRUCTIONS
          and "player_sees" in JB.JUDGE_INSTRUCTIONS)


def t_a_groundless_no_is_a_note():
    _json_refusal_citing_nothing_reads_note_and_passes()
    _free_text_no_citing_nothing_reads_note()


def t_a_bar_no_quotes_the_bar():
    _json_refusal_quoting_the_bar_stays_refuse()
    _free_text_no_quoting_the_bar_stays_no()


def t_a_player_no_says_what_the_player_sees():
    _json_player_refusal_stays_and_mixed_keeps_the_real_one()
    _free_text_player_ground_stays_no()


def t_a_free_text_no_needs_a_grounds_line():
    _free_text_other_answers()
    _free_text_no_citing_nothing_reads_note()


def t_a_visits_rows_check_a_bar_quote_against_the_bar():
    """rows.py's wiring: it must hand read_text the bar's own words, not a test description (the sealed finding)."""
    import importlib.util
    import tempfile
    root = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
    path = os.path.join(root, "design/concepts/Pyrelands/version/in_game/visit_6/scripts/rows.py")
    spec = importlib.util.spec_from_file_location("pyre_v6_rows", path)
    rows = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rows)

    def read(tid, text):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write(text)
        try:
            return rows.read_judge(tid, {"file": f.name, "want": WANT})["verdict"]
        finally:
            os.unlink(f.name)

    no = "VERDICT: NO / CONFIDENCE: high\nWHY: x\n"
    check("rows.py: a BAR quote the bar does not hold reads NOTE (tree.json bar)",
          read("sc_grass_regrows", no + 'GROUNDS: BAR "drawn bright green, never ash-dusted"') == "NOTE")
    check("rows.py: a BAR quote the bar holds stays FAIL",
          read("sc_grass_regrows", no + 'GROUNDS: BAR "has largely grown back within about a week"') == "FAIL")
    check("rows.py: a BAR quote the bar does not hold reads NOTE (record.json bar)",
          read("sc_smoke_weather_chokes", no + 'GROUNDS: BAR "drawn bright green, never ash-dusted"') == "NOTE")
    check("rows.py: with no bar text found a BAR NO reads NOTE, never FAIL",
          read("P_mapgen_log", no + 'GROUNDS: BAR "drawn bright green, never ash-dusted"') == "NOTE")
    check("rows.py: a PLAYER NO still stands with no bar text",
          read("P_mapgen_log", no + "GROUNDS: PLAYER pink squares cover the whole patch of grass") == "FAIL")


def main():
    t_a_groundless_no_is_a_note()
    t_a_bar_no_quotes_the_bar()
    t_a_player_no_says_what_the_player_sees()
    t_a_form_fault_is_asked_again()
    t_a_free_text_no_needs_a_grounds_line()
    t_the_walk_look_standard_stands()
    t_the_rule_is_in_the_judges_prompt()
    t_a_visits_rows_check_a_bar_quote_against_the_bar()
    print("selftest_refusal_grounds: %s" % ("FAIL %d: %s" % (len(FAILS), ", ".join(FAILS)) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
