#!/usr/bin/env python3
"""codex_art_only.py: the one reader of "a provider is held for some kinds of job" for every program that starts work of Codex or Gemini.

Orders (his): S20261221T065703Z-a67b, 2026-12-20 10:57 PM PST: "Please reserve Codex for art generation for the time
being, no using it for secondary code reviews etc. We need its generating capacity for art this week."
S20261222T175228Z-733c, 2026-12-22 9:52 AM PST: "PleasE ONLY use Codex for art, ok? It's really low." The first stands as a
Temporary Stop in the control store: `pipe off all --provider codex --except-kind art ...`. A Codex job carries a KIND
(control.JOB_KINDS: art, design, pipeline, other); the stop holds every kind it does not name.

ART IS A JOB THAT MAKES OR CHANGES A PICTURE. The word its caller gives does not decide that; the DOOR of the job does:
  image  the picture door (door_image, codex_image.py): it returns a picture, so the job is art
  ask    the question door (gpt_consult.py, gpt_door.ask): it returns text, so the job is never art, whatever kind its caller
         names. Judging, grading, ranking or captioning a picture is a question: picture_judge.py asks Gemini, then Claude
  listen the sound door (HanSolo's cantina_listen.py and `agy exec -a`): it hands sound files to the model, so the job is audio
  agent  a Codex agent in a folder (agent_runner.py, the Codex lane): art when its kind is art and its title does not ask
         for a judgement (`judging`)
A caller that names no door is read as `ask`, so a new caller cannot pass by the word art, or the word audio, alone. (Before 2026-12-22 the kind
alone decided: 243 canon grades and 780 second looks went to Codex as `art` in 35 hours.)

Two readers of the one row, both here:
  refusal(kind, door=, provider=)  the Codex door's callers (codex_advice.advice/gate, agent_runner, the router's snapshot): -> None when
                  a job of `kind` through `door` may start, else the line that says why not.
  control.run_passes  a launch (control.admit / blocked): the same row, read as every provider stop is read; its item's
                  name is read by `judging`.

Danger guarded: a Codex job that makes no picture spends the generating capacity that he reserved for art. A store that
cannot be read refuses a non-art job (COULD NOT LOOK, named) and lets an art job through: "could not look" is no finding
that no stop stands, and the job that the order never meant to hold is not held by a broken reader.

    python3 src/RimMandrake/rimflow/codex_art_only.py [kind] [--door ask|image|listen|agent] [--provider codex|gemini]    the answer for one job (default:
                                                                                         other, ask, codex)
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

ENV_KIND = "RM_CODEX_KIND"
DOORS = ("ask", "image", "listen", "agent")
DOOR_KIND = {"image": "art", "listen": "audio"}         # what goes through these doors is of this kind, whatever its caller says
SHOWN = {"codex": "Codex", "gemini": "Gemini"}
JUDGE_ROUTE = "python3 src/RimMandrake/Utils/picture_judge.py (Gemini, then Claude)"

_JUDGE = r"(?:judge|grade|rank|rate|score|caption|describe|review|compare|audit|assess|evaluate|critique|classify|check)"
_DRAW = (r"(?:draw|redraw|paint|repaint|render|rerender|generate|regenerate|create|produce|make|reskin|recolou?r|edit|"
         r"retouch|animate|fix|repair)")
_JUDGING_RX = re.compile(r"^(?:(?:please|re|the|a|an)\s+)*(?:re-?)?%s\b" % _JUDGE, re.I)
_THEN_DRAW_RX = re.compile(r"(?:\b(?:and|then|or)\b|[,;:])\s+(?:then\s+)?%s\b" % _DRAW, re.I)


def judging(text):
    """-> True when the title or item id `text` asks for a judgement of something and for no picture: its first verb judges,
    grades, ranks, captions or the like, and no drawing verb follows (`judge and redraw` draws). Pure."""
    words = " ".join(str(text or "").replace("_", " ").split())
    words = re.sub(r"^(?:RIMMANDRAKE|RIMMASTER|RIMFLOW)\s+", "", words, flags=re.I)
    return bool(_JUDGING_RX.match(words)) and not _THEN_DRAW_RX.search(words)


def kind_of(kind=None, door="ask"):
    """-> the kind of a Codex or Gemini job: `kind`, else $RM_CODEX_KIND, else `other`; an unknown word is `other`. The picture
    door makes a picture: `art`. The sound door hands over sound files: `audio`. The question door does neither: a caller's
    `art` or `audio` there is `other`. Pure."""
    import control as C
    if door not in DOORS:
        raise ValueError("codex_art_only: door %r; it is one of %s" % (door, ", ".join(DOORS)))
    if door in DOOR_KIND:
        return DOOR_KIND[door]
    k = str(kind or os.environ.get(ENV_KIND) or "").strip().lower()
    if k not in C.JOB_KINDS or (k in DOOR_KIND.values() and door == "ask"):
        return "other"
    return k


def door_of(kind):
    """-> the door that a job of `kind` goes through: its own (DOOR_KIND), else the question door. Pure."""
    return next((d for d, k in DOOR_KIND.items() if k == kind), "ask")


def named_art(kind=None):
    """-> True when the caller calls its job art (`kind`, else $RM_CODEX_KIND)."""
    return str(kind or os.environ.get(ENV_KIND) or "").strip().lower() == "art"


def stop_row(p=None, now=None, provider="codex"):
    """-> the live control-layer switch on `all` that holds `provider` (`--provider codex`), as a dict {act, why, said, until,
    except_kind}, or None when none stands. Raises control.Unreadable when the store cannot be read."""
    import control as C
    import time
    now = time.time() if now is None else now
    c = C.read(p)
    try:
        rows = C.blocking(c, ["all"], now)
    finally:
        c.close()
    for r in rows:
        ex = C._extra(r)
        if r["layer"] == "control" and ex.get("provider") == provider:
            return {"act": r["act"], "why": r["why"], "said": C._said(r), "until": r["until"],
                    "except_kind": list(ex.get("except_kind") or [])}
    return None


def refusal(kind=None, p=None, now=None, door="ask", provider="codex"):
    """-> None when a job of `provider` of `kind` through `door` may start, else one line naming the stop (or the cause that the
    store could not be read). Raises only on a door that is no door."""
    k = kind_of(kind, door)
    note = ("; its caller names it art, but a question makes no picture: judging, grading, ranking and captioning go to %s"
            % JUDGE_ROUTE) if door == "ask" and named_art(kind) else ""
    try:
        row = stop_row(p, now, provider)
    except Exception as e:  # noqa: BLE001 - any failure to look is named, never read as "no stop stands"
        if k == "art":
            return None
        return ("COULD NOT LOOK at the %s stop in the control store (%s: %s); a %s %s job is refused until it can be "
                "read%s" % (SHOWN[provider], type(e).__name__, e, k, SHOWN[provider], note))
    if row is None or k in row["except_kind"]:
        return None
    allowed = "/".join(row["except_kind"]) or "no kind"
    return ("%s is held for %s jobs only (stop %s: %s); the job is of kind %s%s. Another provider takes it"
            % (SHOWN[provider], allowed, row["act"], str(row["why"])[:200], k, note))  # cut-ok: terminal display


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="May a Codex job start under the Temporary Stop on Codex?")
    ap.add_argument("kind", nargs="?", help="art, audio, design, pipeline or other (default $RM_CODEX_KIND, else other)")
    ap.add_argument("--door", choices=DOORS, default="ask", help="ask: a question, its answer is text (default); image: makes "
                    "or changes a picture; listen: hears sound files; agent: an agent in a folder")
    ap.add_argument("--provider", choices=sorted(SHOWN), default="codex")
    a = ap.parse_args()
    why = refusal(a.kind, door=a.door, provider=a.provider)
    print("GO" if why is None else "REFUSED: " + why)
    sys.exit(0 if why is None else 4)
