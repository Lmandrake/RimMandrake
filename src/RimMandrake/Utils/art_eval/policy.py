#!/usr/bin/env python3
"""The art-eval decision policy — pure functions, no I/O beyond reading the skill's policy files.

The owner's pipeline (2026-10-23, his words): *"Opus scores first. If it says good, auto-accept. If it says really
bad, regen. If it says weak/need a call, send to GPT. If GPT says strong accept, accept, otherwise regen."*

Every rule below is that pipeline plus one of the seat's guards (skill `rimworld-art-evaluation`,
`references/pipeline.md`):

  band (Opus)      GOOD       zero policy-blocking findings, every applicable checklist item answered ok (or an
                              allowed n/a), no gross code, and the model itself did not say weak/really_bad
                   REALLY_BAD a gross code, or a policy-blocking finding at confidence >= high_confidence
                   WEAK       everything else (low-confidence blocking, unreadable items, model doubt)
  GPT outcome      ACCEPT only on strong_accept + every concern refuted WITH evidence + no policy-blocking finding
                   of its own; anything else REGEN
  regen            reason-driven (the blocking findings' fixes), at most max_rounds per subject, then ESCALATE
  owner-kept art   MAY be redrawn when the pipeline says regen (owner card 2026-10-23 06:42, KEPT_ART_CARD) — only
                   with a revert record (the kept picture's install path + sha), flagged on the next shadow sheet as
                   "replaced your kept art" with a one-click revert; no revert record -> HOLD_KEPT
  catch items      follow their living creature: living REGEN/ESCALATE -> REGEN_AFTER_SOURCE
  incomplete card  HOLD_INPUT, never sent to a model
  wrong canvas     a render the pipeline itself ordered (artpipe_job arteval_*) whose canvas is not the shipping rule
                   for its drawSize (canvas_rule) -> HOLD_CANVAS, never sent to a model (the owner flagged regen
                   renders at huge resolution, 2026-10-24: every r2 on the leaningscrub sheets was 1024)

Severity is decided by `references/severity_policy.md` (a ```json policy block), never by the model; the
model's own severity guess is kept beside it so disagreement is visible.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SKILL = ROOT / "skills" / "rimworld-art-evaluation"
# ART_EVAL_REFS points at a full copy of references/ holding a prompt VARIANT under test (variant comparison,
# references/prompt_variants_2026-10-23.md). Its files carry their own version tags, so a variant's decisions are
# never pooled with the incumbent's (versions_key). Production runs leave it unset.
REFS = Path(os.environ["ART_EVAL_REFS"]) if os.environ.get("ART_EVAL_REFS") else SKILL / "references"
TEMPLATES = ("creature", "plant", "machine", "head", "apparel", "weapon", "droid", "item")
STATUSES = ("ok", "fail", "unreadable", "n/a")
BANDS = ("GOOD", "WEAK", "REALLY_BAD")
KEPT_ART_CARD = "Kept art judged really bad: may the pipeline redraw it on its own? → Yes, but show me after"
KEPT_ART_EVENT = "1792763093645804582"          # the OWNER ledger event (tsn) carrying that card
DECISIONS = ("ACCEPT", "REGEN", "ESCALATE", "HOLD_KEPT", "HOLD_INPUT", "REGEN_AFTER_SOURCE", "HOLD_ERROR",
             "HOLD_CANVAS")
# The regeneration rounds before ESCALATE live in the control store, one value for the runner and auto_judge
# (item RIMMANDRAKE_WIRE_UNREAD_STORE_KEYS_AND_AWAY_HOOK): `./pipe settings testing.art_eval.regen_rounds_before_escalate`.
REGEN_ROUNDS_SETTING = "testing.art_eval.regen_rounds_before_escalate"
DEFAULT_SETTINGS = {
    "min_refute_evidence_chars": 15,
    "shadow": {t: {"on": True, "off_after_consecutive_clean": 30} for t in TEMPLATES},
}


class SchemaError(ValueError):
    """A reviewer reply that does not fit the schema (the runner re-asks once, then HOLD_ERROR)."""


# ------------------------------------------------------------------ policy files
# A view-only redraw keeps some installed facings (card `kept_facings`). A finding of a code with
# `polish_when_kept_facing_shares` whose `where` says a kept facing shows it too is polish: the new views cannot add
# what the kept picture lacks without breaking the same-animal rule.
# Item RIMMANDRAKE_EXEMPT_INHERITED_DEPARTURE_KEPT_SIDE_BLOCKS_VIEWS; page design/specs/2026-12-03-art-eval-kept-facings/.
# The reading of `where` fails closed: a negation, "new" or "only" keeps the finding blocking.
FACINGS = ("south", "east", "north", "west")
KEPT_FACING = "kept_facing:"
_WHERE_FACING = {"south": ("south",), "front": ("south",), "north": ("north",), "back": ("north",),
                 "rear": ("north",), "east": ("east",), "west": ("west",), "side": ("east", "west")}
_WHERE_ALL = re.compile(r"\b(all|every|each)\b")
_WHERE_NOT = re.compile(r"\b(not|no|except|excluding|but|fine|ok|okay|correct|unlike|new|only|apart|save)\b|n't")
# A recolour of the kept adult (spec `recolour_of`: the adult's kept views, recoloured by program, alpha measured equal by
# cards.gates). A finding the reviewer marks `inherited` (the kept adult shows the same fault) is polish: the recolour
# copies the adult's form by construction. The Conductor's decision of 2026-12-05 on item
# EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN; page design/specs/2026-12-03-art-eval-kept-facings/. Fails closed: an unmarked
# finding, or a card whose alpha was not measured equal, keeps the finding as the table says.
RECOLOUR_OF_KEPT = "recolour_of_kept"
_YES = (True, "true", "yes")
_BLOCK_RE = re.compile(r"```json (\w+)\n(.*?)\n```", re.S)


def json_block(md_text: str, tag: str) -> dict:
    """The ```json <tag> block of a markdown file, parsed. Raises if absent or not exactly one."""
    blocks = [b for t, b in _BLOCK_RE.findall(md_text) if t == tag]
    if len(blocks) != 1:
        raise ValueError(f"expected exactly one ```json {tag} block, found {len(blocks)}")
    return json.loads(blocks[0])


def load_policy(path: Path | None = None) -> dict:
    return json_block(Path(path or REFS / "severity_policy.md").read_text(), "policy")


def load_template(name: str, path: Path | None = None) -> dict:
    if name not in TEMPLATES and path is None:
        raise ValueError(f"unknown template {name!r}; one of {TEMPLATES}")
    text = Path(path or REFS / "templates" / f"{name}.md").read_text()
    t = json_block(text, "template")
    t["module_text"] = text.split("```json template")[0].rstrip()   # the part sent to the reviewer
    return t


def prompt_version(path: Path) -> dict:
    """{'tag': 'preamble@v1', 'sha': '<12 hex>'} — the tag is the file's own version line, the sha its bytes."""
    text = Path(path).read_text()
    m = re.search(r"<!-- version: (\S+) -->", text) or re.search(r'"version": "([^"]+)"', text)
    return {"tag": m.group(1) if m else "UNVERSIONED", "sha": hashlib.sha256(text.encode()).hexdigest()[:12]}


# ------------------------------------------------------------------ card facts and checklist
def card_facts(card: dict, policy: dict | None = None) -> set:
    """The facts the policy's `when` / `polish_when` clauses test, derived from the card. With the policy, also the
    MEASURED facts its `measured` block defines from the card's deterministic gates (cards.gates):
    `size_steady` = every facing's visible height within `size_steady_max_spread` of the others."""
    f = set()
    m = (policy or {}).get("measured") or {}
    spread = (card.get("gates") or {}).get("height_spread")
    if m.get("size_steady_max_spread") is not None and spread is not None and spread <= m["size_steady_max_spread"]:
        f.add("size_steady")
    f.add("invented" if card.get("invented") else "not_invented")
    for key in ("departures", "canon", "siblings", "owner_notes", "flight", "swim_lane", "ports"):
        if card.get(key):
            f.add(key)
    # a picture set is on the card's panels, never a top-level key (build_card drops `images`): without this the
    # flight items were never asked (selftest_flyer_c5a, CL-047)
    for key in ("flight", "parts"):
        if (card.get("panels") or {}).get(key):
            f.add(key)
    if card.get("earth_body_named"):
        f.add("earth_body_named")
    if card.get("body_plan"):
        f.add("body_plan:" + card["body_plan"])
    if card.get("module"):
        f.add("module:" + card["module"])
    panels = card.get("panels") or {}
    if card.get("recolour_of") and (card.get("gates") or {}).get("recolour_alpha_same") is True:
        f.add(RECOLOUR_OF_KEPT)      # every view is the kept adult's own picture recoloured, its alpha measured equal
    for face in card.get("kept_facings") or []:
        if face in FACINGS and panels.get(face):      # a kept facing the reviewer was not shown demotes nothing
            f.add(KEPT_FACING + face)
    return f


def inherited_from(finding: dict, facts: set) -> list:
    """The kept facings (facts `kept_facing:<f>`) that the finding's `where` says show it too; [] when none, when
    `where` is empty, or when `where` carries a negation or names the new views ("east is fine", "except east")."""
    kept = sorted(x[len(KEPT_FACING):] for x in facts if x.startswith(KEPT_FACING))
    where = str(finding.get("where") or "").lower()
    if not kept or not where.strip() or _WHERE_NOT.search(where):
        return []
    named = {face for w in re.findall(r"[a-z]+", where) for face in _WHERE_FACING.get(w, ())}
    if _WHERE_ALL.search(where):
        named |= set(FACINGS)
    return [k for k in kept if k in named]


def checklist_for(template: dict, module: str, facts: set) -> list:
    out = []
    for it in template["checklist"]:
        if "modules" in it and module not in it["modules"]:
            continue
        if module in it.get("not_modules", []):
            continue
        if it.get("when") and it["when"] not in facts:
            continue
        out.append(it)
    return out


def required_panels(template: dict, module: str) -> list:
    rp = template["required_panels"]
    return rp.get(module, rp.get("*", []))


def missing_panels(template: dict, module: str, panels: dict) -> list:
    return [p for p in required_panels(template, module) if not panels.get(p)]


def severity(code: str, facts: set, policy: dict, confidence=None) -> str:
    """blocking | polish | gross | input. An unknown code is blocking (fail closed) — a reviewer inventing a code
    must not be able to slip a defect past the policy. A blocking code with `polish_below_confidence` is polish
    when the reviewer's own confidence is below it (a doubt is recorded, never a regen on its own)."""
    c = policy["codes"].get(code)
    if c is None:
        return "blocking"
    if c["default"] == "blocking" and any(cond in facts for cond in c.get("polish_unless", [])):
        return "blocking"
    if c["default"] == "blocking" and any(cond in facts for cond in c.get("polish_when", [])):
        return "polish"
    floor = c.get("polish_below_confidence")
    if c["default"] == "blocking" and floor is not None and confidence is not None:
        try:
            if float(confidence) < float(floor):
                return "polish"
        except (TypeError, ValueError):
            pass
    return c["default"]


# ------------------------------------------------------------------ reviewer replies
def parse_reply(text: str) -> dict:
    """The JSON object in a model reply (tolerates a code fence or leading prose)."""
    text = (text or "").strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if m:
        text = m.group(1)
    else:
        i, j = text.find("{"), text.rfind("}")
        if i < 0 or j < i:
            raise SchemaError("no JSON object in the reply")
        text = text[i:j + 1]
    try:
        return json.loads(text)
    except ValueError as e:
        raise SchemaError(f"reply JSON does not parse: {e}") from e


def _check_findings(fs):
    if not isinstance(fs, list):
        raise SchemaError("findings is not a list")
    for f in fs:
        if not isinstance(f, dict) or not f.get("code"):
            raise SchemaError(f"finding without a code: {f!r}")
        try:
            float(f.get("confidence", 0.5))
        except (TypeError, ValueError):
            raise SchemaError(f"finding {f.get('code')} has a non-numeric confidence") from None


def validate_opus(reply: dict, items: list) -> dict:
    if not isinstance(reply, dict) or reply.get("schema") != "rm-art-eval/opus@v1":
        raise SchemaError("schema is not rm-art-eval/opus@v1")
    cl = reply.get("checklist")
    if not isinstance(cl, dict):
        raise SchemaError("checklist missing")
    for it in items:
        a = cl.get(it["id"])
        if not isinstance(a, dict) or a.get("status") not in STATUSES:
            raise SchemaError(f"checklist item {it['id']} not answered with one of {STATUSES}")
    _check_findings(reply.get("findings", []))
    if reply.get("overall") not in ("good", "weak", "really_bad"):
        raise SchemaError("overall must be good|weak|really_bad")
    return reply


def validate_gpt(reply: dict, concerns: list) -> dict:
    if not isinstance(reply, dict) or reply.get("schema") != "rm-art-eval/gpt@v1":
        raise SchemaError("schema is not rm-art-eval/gpt@v1")
    _check_findings(reply.get("findings", []))
    if reply.get("verdict") not in ("strong_accept", "regen", "unsure"):
        raise SchemaError("verdict must be strong_accept|regen|unsure")
    if not isinstance(reply.get("concerns", []), list):
        raise SchemaError("concerns is not a list")
    return reply


# ------------------------------------------------------------------ the Opus band
def classify_findings(findings: list, facts: set, policy: dict) -> dict:
    out = {"blocking": [], "polish": [], "gross": []}
    for f in findings:
        # A synthetic finding stands for a checklist `fail`, a definite observation: its stand-in confidence must not
        # let a code's polish_below_confidence floor demote it to polish (it would then pass silently).
        sev = severity(f["code"], facts, policy, None if f.get("synthetic") else f.get("confidence"))
        g = dict(f, policy_severity=sev)
        shared = inherited_from(f, facts) if (policy["codes"].get(f["code"]) or {}).get(
            "polish_when_kept_facing_shares") and sev == "blocking" else []
        if shared:
            sev = g["policy_severity"] = "polish"
            g["inherited_from"] = shared
        if sev in ("blocking", "gross") and RECOLOUR_OF_KEPT in facts and (
                f.get("inherited") if isinstance(f.get("inherited"), bool) else str(f.get("inherited")).lower()) in _YES:
            sev = g["policy_severity"] = "polish"
            g["inherited_from"] = ["kept adult"]
        out.get(sev, out["blocking"]).append(g)
    return out


def opus_band(reply: dict, items: list, facts: set, policy: dict) -> tuple[str, dict]:
    """(band, detail). A checklist `fail` with no matching finding becomes a finding of that item's code at
    confidence 0.7 (a definite observation, but not a confident defect report), so it can never pass silently: the 0.7
    only weighs against high_confidence; no polish_below_confidence floor applies to it (classify_findings)."""
    findings = list(reply.get("findings", []))
    codes = {f["code"] for f in findings}
    incomplete = []
    for it in items:
        a = reply["checklist"][it["id"]]
        if a["status"] == "fail" and it["code"] not in codes:
            findings.append({"code": it["code"], "where": "checklist " + it["id"], "seen": a.get("seen", ""),
                             "confidence": 0.7, "fix": "", "synthetic": True})
            codes.add(it["code"])
        elif a["status"] == "unreadable":
            incomplete.append(it["id"])
        elif a["status"] == "n/a" and not it.get("when") and "modules" not in it:
            incomplete.append(it["id"] + " (n/a on an unconditional item)")
    cls = classify_findings(findings, facts, policy)
    hi = policy.get("high_confidence", 0.8)
    confident_blocking = [f for f in cls["blocking"] if float(f.get("confidence", 0.5)) >= hi]
    if cls["gross"] or confident_blocking:
        band = "REALLY_BAD"
    elif not cls["blocking"] and not incomplete and reply.get("overall") == "good":
        band = "GOOD"
    else:
        band = "WEAK"
    return band, {"blocking": cls["blocking"], "polish": cls["polish"], "gross": cls["gross"],
                  "incomplete": incomplete, "model_overall": reply.get("overall"),
                  "severity_disagreements": [f["code"] for f in cls["blocking"] + cls["polish"]
                                             if f.get("model_severity") and f.get("model_severity") != f["policy_severity"]]}


def concerns_from(detail: dict) -> list:
    """What GPT is asked to settle: every blocking finding and every unreadable checklist item."""
    ks = []
    for f in detail["blocking"]:
        ks.append({"id": f"K{len(ks) + 1}", "code": f["code"], "where": f.get("where", ""), "seen": f.get("seen", ""),
                   "kind": "finding"})
    for item in detail["incomplete"]:
        ks.append({"id": f"K{len(ks) + 1}", "code": "CHECKLIST", "where": item,
                   "seen": "the first reviewer could not tell from the images", "kind": "unreadable"})
    if not ks and detail.get("model_overall") != "good":
        ks.append({"id": "K1", "code": "OVERALL", "where": "whole subject",
                   "seen": "the first reviewer rated it '%s' without a blocking finding" % detail.get("model_overall"),
                   "kind": "doubt"})
    return ks


def gpt_outcome(reply: dict, concerns: list, facts: set, policy: dict, min_evidence: int = 15) -> tuple[str, dict]:
    answers = {c.get("id"): c for c in reply.get("concerns", []) if isinstance(c, dict)}
    unsettled = []
    for k in concerns:
        a = answers.get(k["id"])
        if not a or a.get("answer") != "refuted" or len((a.get("evidence") or "").strip()) < min_evidence:
            unsettled.append(k["id"])
    cls = classify_findings(reply.get("findings", []), facts, policy)
    own_blocking = cls["blocking"] + cls["gross"]
    strong = reply.get("verdict") == "strong_accept" and not unsettled and not own_blocking
    return ("ACCEPT" if strong else "REGEN"), {"unsettled": unsettled, "blocking": own_blocking,
                                               "polish": cls["polish"], "verdict": reply.get("verdict")}


# ------------------------------------------------------------------ routing
def canvas_rule(draw) -> int | None:
    """The shipping canvas edge for a drawSize: smallest power of two >= drawSize x 128, clamped to [256, 1024]
    (artpipe/common.canvas_for_cells, fauna_drive.canvas_for). None when the size is unknown."""
    try:
        d = float(draw[0] if isinstance(draw, (list, tuple)) else draw)
    except (TypeError, ValueError, IndexError):
        return None
    if d <= 0:
        return None
    c = 256
    while c < d * 128 and c < 1024:
        c *= 2
    return c


def canvas_mismatch(card: dict) -> list:
    """[(panel, [w, h], rule)] for a render the pipeline ordered (artpipe_job arteval_*) whose source canvas is not
    the shipping rule for the card's drawSize. Installed / owner art and renders of unknown size are never checked:
    their canvas is not ours to dictate, and a missing size must not hold anything."""
    if not str(card.get("artpipe_job") or "").startswith("arteval_"):
        return []
    rule = canvas_rule(((card.get("size") or {}).get("drawSize")))
    if rule is None:
        return []
    # A view-only redraw (new north/south beside the installed east) lists the installed facings: they are owner /
    # shipped art, not ours to dictate, and a new facing drawn on the SAME canvas as them keeps the set consistent.
    installed = set(card.get("installed_facings") or [])
    px = card.get("canvas_px") or {}
    ok = [[rule, rule]] + [list(px[f]) for f in installed if f in px]
    return [(k, wh, rule) for k, wh in sorted(px.items()) if k not in installed and list(wh) not in ok]


def pre_route(card: dict, template: dict, living_decision: str | None) -> str | None:
    """A decision taken before any model is asked, or None to proceed."""
    if missing_panels(template, card.get("module", ""), card.get("panels", {})):
        return "HOLD_INPUT"
    if canvas_mismatch(card):
        return "HOLD_CANVAS"
    if card.get("module") == "catch" and living_decision in ("REGEN", "ESCALATE", "REGEN_AFTER_SOURCE"):
        return "REGEN_AFTER_SOURCE"
    return None


def after_opus(band: str, card: dict) -> str:
    """'ACCEPT' | 'REGEN' | 'GPT' | 'HOLD_KEPT'. Owner-kept art routes like any other (owner card 2026-10-23:
    "Yes, but show me after") — but only when it can be put back: no revert record -> HOLD_KEPT."""
    if card.get("owner_kept") and not revert_record_ok(card):
        return "HOLD_KEPT"
    return {"GOOD": "ACCEPT", "REALLY_BAD": "REGEN", "WEAK": "GPT"}[band]


def revert_record_ok(card: dict) -> bool:
    """A kept picture can be put back only if the card names every kept file: [{mod, rel, sha}]."""
    k = card.get("kept_install")
    return bool(k) and all(isinstance(x, dict) and x.get("mod") and x.get("rel") and x.get("sha") for x in k)


def revert_commands(card_or_rec: dict, by_card: str) -> list:
    """art.py install argv lists that put the owner-kept picture(s) back (the one-click revert)."""
    return [["python3", "src/RimMandrake/Utils/art/art.py", "install", k["mod"], k["rel"], k["sha"], "--by-card", by_card]
            for k in card_or_rec.get("kept_install") or []]


def replaces_kept(card: dict, decision: str) -> bool:
    return bool(card.get("owner_kept")) and decision in ("REGEN", "ACCEPT")  # an accepted redraw is installed over his kept art


def cap_regen(decision: str, prior_rounds: int, max_rounds: int) -> tuple[str, int]:
    """(decision, round). A REGEN past the cap becomes ESCALATE (one line to the owner, not a sheet)."""
    if decision != "REGEN":
        return decision, prior_rounds
    if prior_rounds >= max_rounds:
        return "ESCALATE", prior_rounds
    return "REGEN", prior_rounds + 1


def regen_findings(opus_detail: dict, gpt_detail: dict | None, gpt_reply: dict | None) -> list:
    """The findings a regeneration must fix: Opus's blocking ones that GPT did not refute, plus GPT's own."""
    blocking = opus_detail["blocking"]
    if gpt_reply and gpt_detail is not None:
        # concerns_from numbers blocking findings in order, before any checklist concerns.
        unsettled = set(gpt_detail["unsettled"])
        blocking = [finding for i, finding in enumerate(blocking, 1) if f"K{i}" in unsettled]
    out = blocking + opus_detail["gross"]
    if gpt_detail:
        out += gpt_detail["blocking"]
    return out


def deterministic_regen_prompt(card: dict, findings: list, previous_prompt: str | None = None) -> dict:
    """The fallback next prompt when the regen-prompt model call fails: description + every fix, positive.
    previous_prompt: for a finding that faults only geometry (a facing-truth FLAG), the round's own prompt is the
    design and is kept, with the fixes appended; rebuilding from the description alone throws the design away."""
    fixes = [f.get("fix") for f in findings if f.get("fix")]
    anatomy = any(f["code"] in ("STYLE_EARTHLY", "DEPARTURE_MISSING", "X_WRONG", "CATCH_WRONG") for f in findings)
    if previous_prompt and previous_prompt.strip():
        body = [previous_prompt.strip()] + fixes
    else:
        body = [f"{card.get('label') or card['subject']}: {card.get('description', '').strip()}"]
        if card.get("departures"):
            body.append("It is NOT an Earth animal: " + "; ".join(card["departures"]) + ".")
        body += fixes
        body.append("Painterly vanilla RimWorld style, realistic, transparent background.")
    return {"schema": "rm-art-eval/regen@v1", "subject": card["subject"],
            "edits": [{"finding": f["code"], "change": f.get("fix", "")} for f in findings],
            "invariants": [], "reference": "none" if anatomy else "keep", "prompt": " ".join(body),
            "by": "deterministic"}


# ------------------------------------------------------------------ shadow mode
def _instant(at) -> dt.datetime:
    """`at` as a UTC instant: ISO strings either side of a DST change (-07:00 / -08:00) do not order as text.
    Missing or unparseable is the earliest instant (the sort is stable, so such rows keep their given order)."""
    try:
        return dt.datetime.fromisoformat(str(at)).astimezone(dt.timezone.utc)
    except (TypeError, ValueError):
        return dt.datetime.min.replace(tzinfo=dt.timezone.utc)


def shadow_status(template: str, shadow_rows: list, settings: dict) -> dict:
    """Per template: consecutive owner-reviewed subjects since the last BLOCKING override, and whether the shadow
    sheet is still owed. shadow_rows are {template, at, override: bool, blocking: bool} in time order."""
    cfg = settings["shadow"].get(template, DEFAULT_SETTINGS["shadow"]["creature"])
    streak = 0
    for r in sorted((r for r in shadow_rows if r.get("template") == template), key=lambda r: _instant(r.get("at"))):
        if r.get("override") and r.get("blocking"):
            streak = 0
        else:
            streak += 1
    need = cfg["off_after_consecutive_clean"]
    return {"template": template, "on_setting": cfg["on"], "consecutive_clean": streak, "threshold": need,
            "shadow_owed": bool(cfg["on"]) and streak < need,
            "eligible_to_turn_off": streak >= need}


def regen_rounds() -> int:
    """The regeneration rounds a subject gets before ESCALATE, read afresh from the control store. An unreadable store
    raises (control_settings.SettingUnreadable): no reader falls back to a default."""
    import sys
    rimflow = str(ROOT / "src" / "RimMandrake" / "rimflow")
    if rimflow not in sys.path:
        sys.path.append(rimflow)  # appended: shadows nothing
    import control_settings as CS
    return int(CS.setting(REGEN_ROUNDS_SETTING))


def load_settings(path: Path | None = None) -> dict:
    p = Path(path or ROOT / "infrastructure/state/art_eval/settings.json")
    s = json.loads(json.dumps(DEFAULT_SETTINGS))
    if p.is_file():
        user = json.loads(p.read_text())
        if "max_regen_rounds" in user:
            raise ValueError("%s sets max_regen_rounds, a second home of the round cap: remove it; the cap is the control "
                             "store's %s" % (p, REGEN_ROUNDS_SETTING))
        for k, v in user.items():
            if k == "shadow":
                for t, cfg in v.items():
                    s["shadow"].setdefault(t, {}).update(cfg)
            elif not k.startswith("_"):
                s[k] = v
    s["max_regen_rounds"] = regen_rounds()
    return s
