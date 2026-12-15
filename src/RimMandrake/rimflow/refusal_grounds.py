#!/usr/bin/env python3
"""refusal_grounds.py - a judge says NO only for what the bar states or for a fault a player would mind.

The rule: design/RimMandrake/standing_rulings.md §A judge says NO only for the bar's words or a fault a player minds.
Page: design/specs/2026-12-14-a-judge-no-needs-grounds/boundary.md.
Tests: selftest_refusal_grounds.py. Line: RIMMANDRAKE_MAKE_JUDGES_FAIL_A_CHECK_ONLY_FOR_WHAT_ITS.

A NO stands only on one of two grounds:
  bar     the bar's own stated experience is not there; the NO quotes the bar's words, and the quote must be in the bar
  player  the evidence shows a fault a player would notice and mind in play; the NO says what the player sees
A NO with neither is a NOTE: it is recorded and decides nothing.

Two readers use it:
  ground(rec, bar_text)            one refusal record of a JSON judge (judge_beside.py) -> ("bar"|"player"|"note", why)
  read_text(text, want, bar_text)  one free-text answer of a blind picture judge (a visit's judge_blind.py, read by
                                   its rows.py) -> {"verdict": PASS|FAIL|NOTE|UNMEASURED, "grounds", "why"}
The program checks the form (a NO cites the bar's own words, or names what a player sees); whether a player would mind
is the judge's judgement, led by RULE_TEXT in its prompt.
"""
import re

GROUNDS = ("bar", "player")
# danger=a one-word quote ("grass", "green") is in almost every bar, so it would let any objection pass as the bar's
# own words; two content words name a stated part of the experience. Measured on the regrow bar of Pyrelands
# (grass_carpets_and_regreens): "largely green again" and "burned patch" are its shortest stated parts.
MIN_QUOTE_WORDS = 2
# danger=an empty or one-word `player_sees` ("ugly", "grey") names no fault a reader can find in the picture
MIN_PLAYER_WORDS = 4

RULE_TEXT = """When you say NO (a refusal, a FAIL, a fault), it must stand on one of two grounds, and you name which:
- bar: the bar's own stated experience is not there. Quote the bar's words that are not met, exactly as the bar
  writes them (bar_quote).
- player: the evidence shows a fault a player would notice and mind in play: something broken, missing, wrong or
  plainly ugly in a way that spoils the game (player_sees: one sentence, what the player sees and why it spoils play).
A refusal of a check (it cannot fail on broken work, or it reads the wrong thing) stands on the bar's words that the
check is there to prove: quote them.
Read the bar for the experience it names, as a player reads it: "green again" means the grass is back, so grass that
grew back dusted, tinted or a shade the bar does not name meets it. A colour, shade, style, degree or method that no
bar states and that a player would not mind is not a NO: put it in polish or leave it out. A NO on neither ground is
recorded as a note and decides nothing."""

TEXT_FORM = (' If your verdict is NO, add one line: GROUNDS: BAR "<the words of the bar that are not met, quoted>" or '
             "GROUNDS: PLAYER <what a player would notice and mind in play>. A colour, shade or style that no bar "
             "states and a player would not mind is not a NO. A NO without a GROUNDS line is recorded as a note and "
             "decides nothing.")

_WORD = re.compile(r"[a-z0-9]+")
_STOP = frozenset("a an the of to in on at and or is are be it its as by for with that this".split())


def _norm(s):
    return " ".join(_WORD.findall(str(s or "").lower()))


def _content(s):
    return [w for w in _WORD.findall(str(s or "").lower()) if w not in _STOP]


def _bar_known(bar_text, clause=None):
    """A bar text the program can check a quote against: present and more than the bar's own id."""
    t = _norm(bar_text)
    return bool(t) and t != _norm(clause) and len(t.split()) >= MIN_QUOTE_WORDS


def check_quote(quote, bar_text, clause=None):
    """-> (ok, why). The quote holds MIN_QUOTE_WORDS content words and, when the bar text is known, stands in it."""
    if len(_content(quote)) < MIN_QUOTE_WORDS:
        return False, "the NO quotes no words of the bar (%r)" % (quote,)
    if _bar_known(bar_text, clause) and _norm(quote) not in _norm(bar_text):
        return False, "the quote %r is not in the bar's words" % (quote,)
    return True, ("quotes the bar: %r" % (quote,)) if _bar_known(bar_text, clause) else (
        "quotes %r; the bar's text is not in the packet, so the quote is unchecked" % (quote,))


def ground(rec, bar_text=None):
    """One refusal record -> ("bar" | "player" | "note", why). Reads rec["grounds"], rec["bar_quote"],
    rec["player_sees"]. A record that names no grounds, or whose grounds fail their form, is a note."""
    if not isinstance(rec, dict):
        return "note", "the refusal is not a record"
    clause = rec.get("clause")
    g = str(rec.get("grounds") or "").strip().lower()
    if g == "bar":
        ok, why = check_quote(rec.get("bar_quote"), bar_text, clause)
        return ("bar", why) if ok else ("note", why)
    if g == "player":
        sees = " ".join(str(rec.get("player_sees") or "").split())
        if len(_content(sees)) < MIN_PLAYER_WORDS:
            return "note", "grounds player names no fault a player sees (%r)" % (sees,)
        return "player", "a player sees: %s" % sees
    return "note", "the NO names no grounds (bar or player)%s" % (": %r" % g if g else "")


def note_of(rec, why):
    """-> the note a groundless refusal becomes (kept in the record; decides nothing)."""
    rec = rec if isinstance(rec, dict) else {}
    return {"clause": str(rec.get("clause") or ""), "what": " ".join(str(rec.get("observed") or "").split()),
            "why": why, "evidence": list(rec.get("evidence") or ()) if isinstance(rec.get("evidence"), list) else []}


# ------------------------------------------------------------------ free-text picture judges
_NO_LINE = re.compile(r"^[ \t]*(?:VERDICT|DISTINCT)[ \t]*:[ \t]*NO\b", re.I | re.M)
_REPLY_LINE = re.compile(r"^\s*[A-Z][A-Z ]{1,30}\s*:\s*\S", re.M)
_GROUNDS = re.compile(r"^[ \t]*GROUNDS[ \t]*:[ \t]*(BAR|PLAYER)\b[ \t]*(.*)$", re.I | re.M)


def read_text(text, want, bar_text=None):
    """One free-text judge answer -> {"verdict", "grounds", "why"}.
    PASS: `want` (the passing reply, a regex) is in the answer.
    FAIL: a VERDICT/DISTINCT: NO with a GROUNDS line that holds (BAR quoting the bar's words, or PLAYER naming what a
          player sees); or a choice answer (DOMED: A, GRASS: B ...) that is not the wanted one.
    NOTE: a VERDICT/DISTINCT: NO with no GROUNDS line, or one whose form fails: recorded, decides nothing.
    UNMEASURED: no reply line at all (no answer, an error text): the judge could not look; never a FAIL."""
    text = str(text or "")
    if re.search(want, text):
        return {"verdict": "PASS", "grounds": None, "why": "the answer reads %s" % want}
    if _NO_LINE.search(text):
        m = _GROUNDS.search(text)
        if not m:
            return {"verdict": "NOTE", "grounds": None, "why": "the NO names no grounds (bar or player)"}
        kind, rest = m.group(1).lower(), m.group(2).strip()
        if kind == "bar":
            q = re.search(r'"([^"]+)"|“([^”]+)”', rest)
            quote = (q.group(1) or q.group(2)) if q else rest
            ok, why = check_quote(quote, bar_text)
        else:
            ok = len(_content(rest)) >= MIN_PLAYER_WORDS
            why = ("a player sees: %s" % rest) if ok else "grounds player names no fault a player sees (%r)" % rest
        return {"verdict": "FAIL" if ok else "NOTE", "grounds": kind if ok else None, "why": why}
    if _REPLY_LINE.search(text):
        return {"verdict": "FAIL", "grounds": "bar", "why": "the answer is not the wanted %s" % want}
    head = " ".join(text.split())[:120]  # cut-ok: the head of an error text for a row's detail; the answer file keeps it whole
    return {"verdict": "UNMEASURED", "grounds": None, "why": "no answer to read: %s" % head}
