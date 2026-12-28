"""contracts.models -- the Pydantic v2 contract of one audits.jsonl line (pinned: contracts/requirements.lock).

audits.problems() uses AuditRecord. A reader the dispatcher tick imports uses the stdlib rules in contracts.compat and
contracts.jsonl instead: pydantic costs ~50 ms (measured 2026-10-27, WSL python 3.14), so never import this from a hook.
"""
import re
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

HEX7_40 = r"^[0-9a-f]{7,40}$"


class Open(BaseModel):
    model_config = ConfigDict(extra="allow", strict=True, frozen=True)


def errors(model, value):
    """-> [] when `value` validates against `model`, else one 'loc: msg' string per error. Never raises."""
    try:
        model.model_validate(value)
        return []
    except ValidationError as e:
        return ["%s: %s" % (".".join(str(x) for x in er["loc"]) or "<root>", er["msg"]) for er in e.errors()]
    except Exception as e:  # noqa: BLE001 - a contract check never crashes its reader
        return ["<root>: %s: %s" % (type(e).__name__, e)]


# ------------------------------------------------------------------ audits.jsonl (rimflow/audits.py)

def _py_pattern(p):
    rx = re.compile(p)

    def check(v):
        if not rx.fullmatch(v):     # fullmatch: re.search let `$` match before a final newline ('abcdef1\n' passed)
            raise ValueError("does not match %s" % p)
        return v
    return check


class AuditRecord(Open):
    """One line of the retired Auditor's record == audits.schema.json (additionalProperties true, so extra keys stay allowed). This IS the
    acceptance rule audits.problems() now delegates to; selftest_contracts proves it equals the old interpreter."""
    ts: str
    item: str = Field(min_length=1)
    sha: str
    run: str = Field(min_length=1)
    why_picked: Literal["mandatory", "disagreement", "flag", "rank", "random"]
    flags: list[str]
    verdict: Literal["SOUND", "DEFECT", "UNRESOLVED"]
    defect_class: Optional[str]
    evidence: list[str]
    waiting_for: Optional[str] = None

    @field_validator("sha")
    @classmethod
    def _sha(cls, v):
        return _py_pattern(HEX7_40)(v)

    @model_validator(mode="after")
    def _conditionals(self):
        dc = self.defect_class
        if self.verdict == "DEFECT" and not (isinstance(dc, str) and dc.strip()):
            raise ValueError("a DEFECT needs a defect_class")
        if self.verdict in ("SOUND", "UNRESOLVED") and dc is not None:
            raise ValueError("defect_class must be null unless verdict is DEFECT")
        if self.waiting_for not in (None, "") and self.verdict != "UNRESOLVED":
            raise ValueError("waiting_for only on an UNRESOLVED line")
        return self


def audits_problems(d):
    if not isinstance(d, dict):
        return ["not a JSON object"]
    return errors(AuditRecord, d)
