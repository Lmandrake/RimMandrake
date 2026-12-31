#!/usr/bin/env python3
"""sign_words.py: the words of each yellow sign that `./acct limits` gives the Ops screen, and the check of a sign.

The user, 2026-12-31: "\\"RES FOR AUDIO\\" should just be \\"AUDIO ONLY\\" Fix the form of these errors, not specific instances."
A sign says in at most three whole plain words what an account or a machine is for, or what it does now. It holds no cut word,
no abbreviation and no word of the gate (RES, LINE, PIN, LANE): WORDS is the whole list of its words, and fault() refuses any other.
A new word goes into WORDS only when the user would say it himself. Callers: account_limits.py, rimflow/machine_limits.py.
Page: design/specs/2026-12-30-machine-limits/boundary.md, `a_sign_is_whole_plain_words`.
"""
CLOSED, STOPPED, USED_UP, NO_NEW_WORK = "CLOSED", "STOPPED", "USED UP", "NO NEW WORK"
FIVE_HOURS, NO_ACCOUNT_SWITCH, KEPT_IN_USE = "5-HOUR LIMIT", "NO ACCOUNT SWITCH", "KEPT IN USE"
FULL, PIPELINE_ONLY, NO_IDLE_PLAY, ONE_IDLE_PLAY = "FULL", "PIPELINE ONLY", "NO IDLE PLAY", "ONE IDLE PLAY"
KINDS = {"art": "ART", "audio": "AUDIO", "design": "DESIGN", "pipeline": "PIPELINE", "other": "GENERAL WORK"}      # each of control.JOB_KINDS
MOST = 3
WORDS = frozenset("""CLOSED STOPPED USED UP NO NEW WORK 5-HOUR LIMIT ACCOUNT SWITCH KEPT IN USE FULL ONLY ONE IDLE PLAY
ART AUDIO DESIGN PIPELINE GENERAL SOME""".split())


def _kinds(kinds):
    """The kinds of work in plain words; None when a sign has no room for them, or a kind has no plain word yet."""
    if not 1 <= len(kinds) <= 2 or any(k not in KINDS for k in kinds):
        return None
    return KINDS[kinds[0]] if len(kinds) == 1 else " + ".join(KINDS[k].replace(" WORK", "") for k in kinds)


def only(kinds):
    """ART ONLY: what an account or a share is for."""
    return "%s ONLY" % (_kinds(kinds) or "SOME WORK")


def none_of(kinds):
    """NO DESIGN: the one or two kinds that do not go."""
    return "NO %s" % _kinds(kinds) if _kinds(kinds) else only(())


def model_used_up(model):
    """FABLE USED UP: the week of one model. The first word of its name is the model."""
    return "%s %s" % ((model.split() or ["MODEL"])[0].upper(), USED_UP)


def fault(sign):
    """-> why these words may not stand on a sign; None when they may."""
    if not isinstance(sign, str) or not sign.strip():
        return "a sign has no words"
    words = [w for w in sign.split() if w != "+"]
    if len(words) > MOST:
        return "%r has %d words; a sign has %d at most" % (sign, len(words), MOST)
    if len(words) == 3 and words[1:] == USED_UP.split() and words[0].isalpha():
        words = words[1:]       # the name of a model
    odd = [w for w in words if w not in WORDS]
    if odd:
        return "%r: %s is no whole plain word of WORDS (src/RimMandrake/Utils/sign_words.py): a cut word, an abbreviation or a word of the gate" % (
            sign, ", ".join(odd))
    return None
