#!/usr/bin/env python3
"""codex_art_only.py: the one reader of "Codex is held for some kinds of job" for every program that starts Codex work.

Order (his, S20261221T065703Z-a67b, 2026-12-20 10:57 PM PST): "Please reserve Codex for art generation for the time
being, no using it for secondary code reviews etc. We need its generating capacity for art this week." It stands as a
Temporary Stop in the control store: `pipe off all --provider codex --except-kind art ...`. A Codex job carries a KIND
(control.JOB_KINDS: art, design, pipeline, other); the stop holds every kind it does not name.

Two readers of the one row, both here:
  refusal(kind)   the Codex door's callers (codex_advice.advice/gate, agent_runner, the router's snapshot): -> None when a
                  job of `kind` may start, else the line that says why not.
  control.run_passes  a launch (control.admit / blocked): the same row, read as every provider stop is read.

Danger guarded: a non-art Codex job spends the generating capacity that he reserved for art this week. A store that cannot
be read refuses a non-art job (COULD NOT LOOK, named) and lets an art job through: "could not look" is no finding that no
stop stands, and the job that the order never meant to hold is not held by a broken reader.

    python3 src/RimMandrake/rimflow/codex_art_only.py [kind]     print the answer for one kind (default other)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

ENV_KIND = "RM_CODEX_KIND"


def kind_of(kind=None):
    """-> the kind of a Codex job: `kind`, else $RM_CODEX_KIND, else `other`. An unknown word is `other`. Pure."""
    import control as C
    k = str(kind or os.environ.get(ENV_KIND) or "").strip().lower()
    return k if k in C.JOB_KINDS else "other"


def stop_row(p=None, now=None):
    """-> the live control-layer switch on `all` that holds Codex (`--provider codex`), as a dict {act, why, said, until,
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
        if r["layer"] == "control" and ex.get("provider") == "codex":
            return {"act": r["act"], "why": r["why"], "said": C._said(r), "until": r["until"],
                    "except_kind": list(ex.get("except_kind") or [])}
    return None


def refusal(kind=None, p=None, now=None):
    """-> None when a Codex job of `kind` may start, else one line naming the stop (or the cause that the store could not
    be read). Never raises."""
    k = kind_of(kind)
    try:
        row = stop_row(p, now)
    except Exception as e:  # noqa: BLE001 - any failure to look is named, never read as "no stop stands"
        if k == "art":
            return None
        return ("COULD NOT LOOK at the Codex stop in the control store (%s: %s); a %s Codex job is refused until it can be "
                "read" % (type(e).__name__, e, k))
    if row is None or k in row["except_kind"]:
        return None
    allowed = "/".join(row["except_kind"]) or "no kind"
    return ("Codex is held for %s jobs only (stop %s: %s); the job is of kind %s. Another provider takes it"
            % (allowed, row["act"], str(row["why"])[:200], k))  # cut-ok: terminal display


if __name__ == "__main__":
    why = refusal(sys.argv[1] if len(sys.argv) > 1 else None)
    print("GO" if why is None else "REFUSED: " + why)
    sys.exit(0 if why is None else 4)
