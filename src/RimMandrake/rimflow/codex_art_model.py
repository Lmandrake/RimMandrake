#!/usr/bin/env python3
"""codex_art_model.py: the one reader of which model every Codex ART job runs on. Every route that starts Codex work for a
picture reads it here: a whole art job (whole_jobs.run), a Codex call of kind art (agent_runner.run), the art daemon's image
call (artpipe/imagecall.call) and a hand script that draws (FlowWorks/art_source/BridgeRedraw). Nothing else names the model.

Order (his, S20261221T071816Z-3ee5, 2026-12-20 11:18 PM PST): "I want to really utilize the creativity of CODEX here and
leverage the awesome abilities of the recently released Astra, so please utilize that model when calling Codex for art."
The value lives in the control store as the role `codex-art` (seeded gpt-6.3-astra; `./pipe model codex-art` reads it,
`./pipe model codex-art <model> --why "..."` changes it). A job that is not art keeps its own model (the floor is Sol: the
default of ~/.codex/config.toml is gpt-6.2-sol because Astra is too strong for review).

Danger guarded: a Codex art job that runs on the floor model draws a weaker picture than the owner ordered, and nothing in
the picture says so. A store that cannot be read raises (role_models.RoleUnreadable): an art route does not fall back to a
constant, and does not run on the floor in silence.

    python3 src/RimMandrake/rimflow/codex_art_model.py        print the model art runs on now
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

ROLE = "codex-art"
KIND = "art"


def art_model(p=None):
    """-> the model a Codex art job runs on, read from the control store now. Raises when the store cannot be read."""
    import role_models as RM
    return RM.model(ROLE, p)


def is_art(kind=None):
    """True when `kind` (else $RM_CODEX_KIND) is the kind `art` (control.JOB_KINDS)."""
    return str(kind or os.environ.get("RM_CODEX_KIND") or "").strip().lower() == KIND


def model_for(kind, model=None, p=None):
    """-> the model a Codex job of `kind` runs on: the art model for an art job, whatever model was named (a climb's rung or
    the router's route names the floor model; art does not climb down), else `model` unchanged."""
    return art_model(p) if is_art(kind) else model


if __name__ == "__main__":
    print(art_model())
