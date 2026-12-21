#!/usr/bin/env python3
"""role_models.py - every role's model and effort, held in the control store and read at launch time.

Item RIMMANDRAKE_HOLD_EVERY_ROLE_MODEL_AND_EFFORT_IN_STORE; page design/specs/2026-12-11-role-models-in-store/boundary.md;
tests src/RimMandrake/Utils/selftest_role_models_from_store.py.

The owner, 2026-12-09: "Please capture all model role definitions into the control store along with the conductor one
so switching models and effort is trivial." One table of the control store (the settings rows) holds each role's
`model` and `effort`: the seat windows in `seat_windows.<seat>.*` (seat_model.py, the first part of this table) and
every other role in `role_models.<role>.*` (control_settings.py, step `role-models`, seeded from ROLE_SEEDS). This module
says what each role is (its kind, its provider, who reads it, when a change applies) and is the one door for reading,
setting and listing a role's values:

    ./pipe model                                         every role: model, effort, who set it and when
    ./pipe model <role>                                  one role
    ./pipe model <role> <model> [--effort <level>] --why "..."   set (no git commit; `default` = the seeded value)
    python3 src/RimMandrake/rimflow/role_models.py agents [--write]   .claude/agents/rm-*.md lines from the store
    python3 src/RimMandrake/rimflow/role_models.py check [--root DIR]  red on a second copy of a model in code or JSON
    python3 src/RimMandrake/rimflow/role_models.py values <role>       '<model>\\t<effort>' for a shell reader

A reader calls model(role) / effort_args(role) at launch time. An unreadable store raises Unreadable naming the store
and the key; no reader falls back to a constant.
"""
import argparse
import ast
import json
import os
import re
import sqlite3
import subprocess
import sys
from contextlib import closing

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import control as C  # noqa: E402
import control_settings as CS  # noqa: E402
import effort as EF  # noqa: E402

REPO = C.REPO
AGENTS_DIR = os.path.join(".claude", "agents")

# What a change applies to, by the kind of role.
APPLIES = {
    "seat": "applies at the next seat restart",
    "scheduled": "applies at the role's next launch by the Dispatcher",
    "launched": "applies at the next launch",
    "agent": ("applies once the agent file carries it: `python3 src/RimMandrake/rimflow/role_models.py agents --write`, "
              "then ./publish the file (the Claude CLI reads .claude/agents/, never the store)"),
}

# A judge whose calibration was measured on one model: a new model leaves its calibration unmeasured for that model.
_GATE = "the calibration gate (judge_calibration_watch.py) over %s"


def _role(kind, provider, reads, aliases=(), tiers=False, effort=True, calibration=None, models_ok=None, models_why=None):
    return {"kind": kind, "provider": provider, "reads": reads, "aliases": tuple(aliases), "tiers": tiers,
            "effort": effort, "calibration": calibration, "models_ok": models_ok, "models_why": models_why}


# The roles whose runs are stopped by a cap priced for Opus 5.5 (list_dispatch.json <tier>_cap_usd, maturation_dispatch.json
# cap_tokens): only Opus and Sonnet carry one.
_CAPPED = ("opus", "sonnet")
_CAPPED_WHY = ("its runs stop at a cap that exists only for Opus and Sonnet (ticket_lane.opus_cap_usd, sonnet_cap_usd) "
               "and is priced for Opus 5.5 (mod_model.CAPS_PRICED_FOR): a Fable run would find no cap and be refused, or "
               "stop at half the work; pin one mod to Fable with `./pipe model <Mod> fable`, which scales its caps")
_JUDGES = ("opus", "fable")
_JUDGES_WHY = ("a judging role runs on Opus or Fable: Agent_Policy forbids a cheaper tier for a judge (maturation.JUDGE_MODELS); "
               "a cheaper judge passes what it cannot see")
_MODES_WHY = "a mode run below Sonnet breaks the floor of Agent_Policy (Haiku banned 2026-10-31); role_launch.MODELS_OK"


# The registry: every role of the table. `reads` names the launch that reads the value. `tiers`: the launch takes a tier
# (fable, opus, sonnet) and resolves the id itself (detached_helper's model gate, role_launch.model_id). `effort`:
# False when the launch states no effort (it is in the Gemini model's name, Codex reads its own config, a mode run takes
# its role's). `calibration`: the gate that decides a judge whose calibration was measured on one model.
ROLES = {
    "conductor": _role("seat", "claude", "seat_restart.py, seat_loop.sh (seat_windows.conductor.*)", ("bench",)),
    "messenger": _role("seat", "claude", "messenger_loop.sh, install_wt_seat_profiles.py (seat_windows.messenger.*)"),
    "conductor-check": _role("scheduled", "claude", "dispatcher_schedule.json role Conductor (dispatcher.load_schedule)",
                             ("role:conductor",), tiers=True),
    "operations": _role("scheduled", "claude", "dispatcher_schedule.json role Operations (dispatcher.load_schedule)",
                        ("role:operations",), tiers=True),
    "operations-alarm": _role("scheduled", "claude", "Operations' alarm runs (model_by_mode.alarm)", tiers=True,
                              effort=False, models_ok=("opus", "sonnet"), models_why=_MODES_WHY),
    "operations-revisit": _role("scheduled", "claude", "Operations' revisit runs (model_by_mode.revisit)", tiers=True,
                                effort=False, models_ok=("opus", "sonnet"), models_why=_MODES_WHY),
    "designer": _role("scheduled", "claude", "dispatcher_schedule.json role Designer (dispatcher.load_schedule)",
                      ("role:designer",), tiers=True),
    "builder": _role("launched", "claude", "a Stage 3 mod build (maturation_dispatch.json model), a Workshop ticket "
                     "that needs a judgement (list_dispatch), a work bundle, a fast add", ("mod-builder",), tiers=True, models_ok=_CAPPED, models_why=_CAPPED_WHY),
    "fixer": _role("launched", "claude", "a Workshop ticket whose check runs a selftest (list_dispatch.pick_model)",
                   tiers=True, models_ok=_CAPPED, models_why=_CAPPED_WHY),
    "mod-steward": _role("launched", "claude", "a mod's steward, route-back and offline fix runs "
                         "(maturation_dispatch steward_model)", ("steward",), tiers=True, models_ok=_CAPPED, models_why=_CAPPED_WHY),
    "in-game-driver": _role("launched", "claude", "a mod's in-game visit driver (maturation_dispatch ingame_model)",
                            ("driver",), tiers=True, models_ok=_CAPPED, models_why=_CAPPED_WHY),
    "judge": _role("launched", "claude", "the blind judge and the judge beside the game (mod_model.judge_model, "
                   "judge_beside.py look)", tiers=True, calibration=_GATE % "look_judge_calibration.py",
                   models_ok=_JUDGES, models_why=_JUDGES_WHY),
    "scene-look-judge": _role("launched", "claude", "the north-star frame judge (northstar_driver/judge_cli.py)",
                              calibration=_GATE % "scene_look_calibration.py", models_ok=_JUDGES,
                              models_why=_JUDGES_WHY),
    "coverage-judge": _role("launched", "claude", "coverage_judge.py",
                            calibration=_GATE % "coverage_calibration.py", models_ok=_JUDGES,
                            models_why=_JUDGES_WHY),
    "set-down-judge": _role("launched", "claude", "set_down_judge.py (RM_SET_DOWN_JUDGE_MODEL still overrides one call)",
                            calibration="refusal_contract.status, row set_down_judge of the judge calibration registry",
                            models_ok=_JUDGES, models_why=_JUDGES_WHY),
    "tweak-reader": _role("launched", "claude", "tweak.py's Claude reader"),
    "codex-lander": _role("launched", "claude", "codex_lane.py's lander of a Codex job", tiers=True, models_ok=_CAPPED, models_why=_CAPPED_WHY),
    "guiding-prose-reader": _role("launched", "claude", "guiding_prose.py's reader",
                                  calibration="refusal_contract.status, row guiding_prose_reader"),
    "fresh-reader-claude": _role("launched", "claude", "fresh_read_claude.py (the Claude fresh reader of a fix, asked after "
                                 "Codex and Gemini)", tiers=True, models_ok=("opus", "sonnet"), models_why=_MODES_WHY),
    "codex-art": _role("launched", "codex", "codex_art_model.py (every Codex art job: a picture call, a whole art job, "
                       "the art daemon's image call)", effort=False),
    "fresh-reader": _role("launched", "codex", "fresh_read_beside.py (the fresh reader of a fix)", effort=False),
    "gemini-lane": _role("launched", "gemini", "gemini_lane.py's default model (whole jobs, tweak's Gemini reader)",
                         effort=False),
    "outside-reviewer": _role("launched", "gemini", "outside_reviewer_keeper.py", effort=False),
    "art-image": _role("launched", "gemini-image", "artpiped.py's image call", effort=False),
    "rm-bridge": _role("agent", "claude", ".claude/agents/rm-bridge.md"),
    "rm-builder": _role("agent", "claude", ".claude/agents/rm-builder.md"),
    "rm-consult": _role("agent", "claude", ".claude/agents/rm-consult.md"),
    "rm-fixer": _role("agent", "claude", ".claude/agents/rm-fixer.md"),
    "rm-judge": _role("agent", "claude", ".claude/agents/rm-judge.md (the art judge: art_calibration.py)",
                      calibration=_GATE % "art_calibration.py (row art_judge_brief)",
                      models_ok=_JUDGES, models_why=_JUDGES_WHY),
    "rm-testpilot": _role("agent", "claude", ".claude/agents/rm-testpilot.md (a Test Pilot sitting)", ("test-pilot",)),
}
_ALIASES = {a: name for name, r in ROLES.items() for a in (name, *r["aliases"])}


class RoleUnreadable(C.Unreadable):
    """The store cannot give a role's value: the launch stops, naming the store and the key."""


def resolve(name):
    """-> the canonical role name for `name` (a role, an alias, `seat:<seat>`), or None."""
    raw = str(name or "").strip().lower()
    if raw.startswith("seat:"):
        raw = raw[5:]
    if raw.startswith("agent:"):
        raw = raw[6:]
    import seat_model as SEAT_M
    seat = SEAT_M.normalize_seat(raw)
    if seat is not None:
        return seat
    return _ALIASES.get(raw)


def _canon(role):
    canon = resolve(role)
    if canon is None:
        raise C.Refused("unknown role %r; roles: %s" % (role, ", ".join(ROLES)))
    return canon


def setting_names(role):
    """-> (model setting, effort setting) of a role in the one table."""
    canon = _canon(role)
    if ROLES[canon]["kind"] == "seat":
        import seat_model as SEAT_M
        info = SEAT_M.SEATS[canon]
        return info["model_setting"], info["effort_setting"]
    return CS.role_setting(canon, "model"), CS.role_setting(canon, "effort")


def _where(p):
    try:
        import control_snapshot as SNAP
        if p is None and SNAP.use_snapshot():
            return "the store copy of this machine (control_snapshot)"
    except Exception:       # noqa: BLE001  naming the store is best effort; the read below raises its own cause
        pass
    return "the control store %s" % (p or C.db_path())


def read(role, p=None):
    """-> {'role', 'model', 'effort'} from the store, at call time. Raises RoleUnreadable naming the store and the keys
    when the store cannot be read or holds no row for the role (run `control_settings.py migrate role-models`)."""
    canon = _canon(role)
    names = setting_names(canon)
    try:
        vals = CS.read_snapshot(list(names), p=p)
    except (CS.SettingMissing, C.Unreadable) as exc:
        raise RoleUnreadable("role %s: cannot read %s from %s: %s" % (canon, " and ".join(names), _where(p), exc)) \
            from exc
    return {"role": canon, "model": vals[names[0]], "effort": vals[names[1]]}


def model(role, p=None):
    """-> the role's model, read from the store now."""
    return read(role, p)["model"]


def effort(role, p=None):
    """-> the role's effort (None: the launch states the effort table's level for its model), read from the store now."""
    return read(role, p)["effort"]


def effort_for(role, model_name=None, p=None):
    """-> the effort a launch of `role` on `model_name` states: the role's stored effort when it launches on the role's
    own model (or names none), else None (the effort table's level for that other model: a pin or a router route chose
    it, and the role's effort was checked against the role's model only)."""
    cur = read(role, p)
    return cur["effort"] if model_name in (None, cur["model"]) else None


def effort_override(role, model_name, p=None):
    """-> the role's stored effort when a launch of `role` on `model_name` must state it because it differs from the
    effort table's level for that model, else None (the launch states the table's level, as it did before the store).
    For launchers whose rows carry an effort only when something chose one (list_dispatch's climb routes)."""
    lvl = effort_for(role, model_name, p)
    return lvl if lvl and lvl != EF.level(model_name) else None


def effort_args(role, model_name=None, p=None, hard=False):
    """-> ["--effort", level] for a Claude launch of `role` on `model_name` (default: the role's own model)."""
    cur = read(role, p)
    m = model_name or cur["model"]
    return EF.effort_args(m, cur["effort"] if m == cur["model"] else None, hard=hard)


# ---------------------------------------------------------------- the Dispatcher's schedule

# dispatcher_schedule.json role name -> (its role, {mode: the mode's role}). DesignerCodex is none: its codex runner
# launches on codex_model, CODEX_MODEL or Codex's config (role_launch.py, the record's model_id), never on `model`.
SCHEDULE_ROLES = {
    "Conductor": ("conductor-check", {}),
    "Operations": ("operations", {"alarm": "operations-alarm", "revisit": "operations-revisit"}),
    "Designer": ("designer", {}),
}


def overlay_schedule(sch, p=None):
    """-> the schedule with each scheduled role's model, effort and model_by_mode read from the store in one read.
    Raises RoleUnreadable."""
    roles = sorted({r for base, modes in SCHEDULE_ROLES.values() for r in (base, *modes.values())})
    names = [n for r in roles for n in setting_names(r)]
    try:
        vals = CS.read_snapshot(names, p=p)
    except (CS.SettingMissing, C.Unreadable) as exc:
        raise RoleUnreadable("the scheduled roles: cannot read their models from %s: %s" % (_where(p), exc)) from exc
    got = {r: {"model": vals[setting_names(r)[0]], "effort": vals[setting_names(r)[1]]} for r in roles}
    out = json.loads(json.dumps(sch))
    for row in out.get("roles") or []:
        hit = SCHEDULE_ROLES.get(row.get("name"))
        if not hit:
            continue
        base, modes = hit
        row["model"] = got[base]["model"]
        lvl = got[base]["effort"]
        # the row states an effort only when it differs from the table's level (the launch states that level anyway)
        if lvl and lvl != EF.level(row["model"]):
            row["effort"] = lvl
        else:
            row.pop("effort", None)
        if modes:
            row["model_by_mode"] = {mode: got[r]["model"] for mode, r in modes.items()}
    return out


# ---------------------------------------------------------------- the mod pipeline's settings

# maturation_dispatch's settings keys that name a role's model (their JSON keys are gone; the loaders fill them here).
MOD_PIPELINE_KEYS = {"model": "builder", "ingame_model": "in-game-driver", "steward_model": "mod-steward",
                     "_judge_model": "judge"}


def overlay_mod_pipeline(cfg, p=None):
    """Return cfg with the pipeline's role models and efforts from one store snapshot."""
    names_by_role = {role: setting_names(role) for role in MOD_PIPELINE_KEYS.values()}
    names = [name for pair in names_by_role.values() for name in pair]
    try:
        vals = CS.read_snapshot(names, p=p)
    except (CS.SettingMissing, C.Unreadable) as exc:
        raise RoleUnreadable("the mod pipeline's role models and efforts: cannot read %s from %s: %s"
                             % (", ".join(names), _where(p), exc)) from exc
    out = dict(cfg)
    for key, role in MOD_PIPELINE_KEYS.items():
        model_name, effort_name = names_by_role[role]
        out[key] = vals[model_name]
        out[key.removesuffix("model") + "effort"] = vals[effort_name]
    return out


def cfg_model(cfg, key):
    """-> the model `cfg` (maturation_dispatch's settings) names under `key`, else its role's model from the store now
    (a partial settings dict, as a test passes, carries none)."""
    return cfg.get(key) or model(MOD_PIPELINE_KEYS[key])


# ---------------------------------------------------------------- the guards of a value

def _codex_ok(m):
    return (EF.rung_of("codex", m) is not None or m in EF.CODEX_ART_MODELS) and m not in (None, "", "inherit", "config", "default")


def _gemini_ok(m):
    import gemini_lane as GL
    return m in GL.KNOWN_GEMINI_MODELS


def _image_ok(m):
    utils = os.path.join(HERE, "..", "Utils", "artpipe")
    text = open(os.path.join(utils, "artpiped.py"), encoding="utf-8").read()
    hit = re.search(r"^GEMINI_MODEL_COST_USD\s*=\s*(\{[^}]*\})", text, re.M)
    return bool(hit) and m in ast.literal_eval(hit.group(1))


_PROVIDER_OK = {
    "claude": (lambda m: EF._claude_known_entry(m) is not None,
               "a Claude tier or id of effort.py (%s)" % EF.valid_model_names("claude")),
    "codex": (_codex_ok, "a Codex model of effort.RUNGS (%s)" % EF.valid_model_names("codex")),
    "gemini": (_gemini_ok, "a Gemini model of gemini_lane.KNOWN_GEMINI_MODELS"),
    "gemini-image": (_image_ok, "an image model priced in artpiped.GEMINI_MODEL_COST_USD"),
}


def pair_fault(role, model_name, lvl):
    """-> None when (model_name, lvl) may be the role's value, else the refusal, naming the danger it guards."""
    canon = resolve(role)
    if canon is None or ROLES[canon]["kind"] == "seat":
        return None if canon else "unknown role %r" % role
    r = ROLES[canon]
    m = str(model_name or "").strip()
    ok, words = _PROVIDER_OK[r["provider"]]
    if not m or not ok(m.lower()):
        return ("model %r is not %s. Danger: the role runs on %s by its launch and its provider reservation (art is "
                "Codex, audio is Gemini: router_reservations); a model of another provider or an unknown name would "
                "send its work where the reservation forbids or fail at launch" % (model_name, words, r["provider"]))
    if r["models_ok"] and (EF.tier(m) or m) not in r["models_ok"]:
        return ("model %r for %s must be one of %s. Danger: %s" % (m, canon, ", ".join(r["models_ok"]), r["models_why"]))
    if r["tiers"] and m not in ("fable", "opus", "sonnet"):
        return ("model %r for %s must be a tier: fable, opus or sonnet. Danger: its launch gate takes a tier and "
                "resolves the id itself; a full id was refused there and FlowWorks paused "
                "(RIMMANDRAKE_PASS_PILOT_ALIAS_TO_THE_LAUNCH_GATE, 2026-11-21)" % (m, canon))
    if lvl is None:
        return None
    if not r["effort"]:
        return ("%s takes no effort: its launch states none (a Gemini model names its effort, Codex reads its config, "
                "a mode run takes its role's). Danger: a stored effort no launch reads is a switch that changes "
                "nothing" % canon)
    try:
        EF.checked(lvl, m)
    except EF.UnderFloor as exc:
        return "%s. Danger: effort.py FLOORS guard the owner's card of 2026-11-25" % exc
    return None


def _seed(canon):
    return CS.ROLE_SEEDS[canon]


def set_role(role, *, model_name=None, lvl=None, why, owner_said=None, per_ruling=None, by_card=None, idem=None, p=None):
    """Set a role's model and/or effort in the store in one act (no git commit). `default` restores the seeded value;
    effort `none` clears it. -> {'role', 'before', 'after', 'act', 'applies', 'notice', 'replayed'}."""
    canon = _canon(role)
    if model_name is None and lvl is None:
        raise C.Refused("give a model, --effort <level>, or both for role %s" % canon)
    if not isinstance(why, str) or not why.strip():
        raise C.Refused("--why is required")
    r = ROLES[canon]
    if r["kind"] == "seat":
        import seat_model as SEAT_M
        res = SEAT_M.set_seat(canon, model=model_name, effort=lvl, why=why, owner_said=owner_said,
                              per_ruling=per_ruling, by_card=by_card, idem=idem, p=p)
        return {"role": canon, "before": res["before"], "after": res["after"], "act": res["act"],
                "applies": APPLIES["seat"], "notice": None, "replayed": res["replayed"], "seat": res}
    cur = read(canon, p)
    new_model = cur["model"]
    if model_name is not None:
        new_model = _seed(canon)[0] if str(model_name).strip().lower() == "default" else str(model_name).strip()
        if (new_model.lower() == "fable" and r["provider"] == "claude" and not r["tiers"] and r["kind"] == "launched"
                and model_name.strip().lower() != "default"):
            import seat_model as SEAT_M
            new_model = SEAT_M.validate_model("fable")  # the full id: the CLI's bare `fable` once launched claude-fable-5-1
    new_effort = cur["effort"]
    if lvl is not None:
        low = str(lvl).strip().lower()
        new_effort = _seed(canon)[1] if low == "default" else None if low == "none" else low
    fault = pair_fault(canon, new_model, new_effort)
    if fault:
        raise C.Refused("pipe model %s: %s" % (canon, fault))
    m_name, e_name = setting_names(canon)
    changes = {}
    if new_model != cur["model"]:
        changes[m_name] = new_model
    if new_effort != cur["effort"]:
        changes[e_name] = new_effort
    notice = None
    if r["calibration"] and m_name in changes:
        notice = ("NOTICE: %s's calibration was measured on %s; for %s it is now unmeasured, and %s decides the rest"
                  % (canon, cur["model"], new_model, r["calibration"]))
    if not changes:
        return {"role": canon, "before": cur, "after": cur, "act": None, "applies": APPLIES[r["kind"]],
                "notice": None, "replayed": False}
    act = CS.set_values(changes, why, owner_said=owner_said, by_card=by_card, per_ruling=per_ruling, idem=idem, p=p)
    return {"role": canon, "before": {"model": cur["model"], "effort": cur["effort"]},
            "after": {"model": new_model, "effort": new_effort}, "act": act, "applies": APPLIES[r["kind"]],
            "notice": notice, "replayed": False}


def format_write_lines(res):
    """-> the lines `./pipe model <role> ...` prints: old -> new, when it applies, the act and its undo."""
    if res.get("seat"):
        import seat_model as SEAT_M
        return SEAT_M.format_write_lines(res["seat"])
    b, a = res["before"], res["after"]
    if res["act"] is None:
        return ["%s: model %s, effort %s: already so; nothing changed" % (res["role"], a["model"], _eff(a["effort"]))]
    out = ["%s: model %s -> %s, effort %s -> %s; %s" % (res["role"], b["model"], a["model"], _eff(b["effort"]),
                                                         _eff(a["effort"]), res["applies"])]
    if res["notice"]:
        out.append(res["notice"])
    act = res["act"]
    out += ["act %s rev %s at %s; no git commit" % (act["id"], act["rev"], act.get("at_pacific")),
            'undo: ./pipe undo %s --why "..."' % act["id"]]
    return out


def _eff(lvl):
    return lvl if lvl else "none"


# ---------------------------------------------------------------- the listing

def listing(p=None):
    """-> [{'role', 'kind', 'model', 'effort', 'who', 'at', 'act'}] for every role, from one read of the store. On
    SteveDesktop the values come from the pushed copy, which carries no acts: who and when read 'copy'."""
    names = {canon: setting_names(canon) for canon in ROLES}
    flat = [n for pair in names.values() for n in pair]
    prov = {}
    try:
        import control_snapshot as SNAP
        copy = p is None and SNAP.use_snapshot()
    except Exception:       # noqa: BLE001
        copy = False
    try:
        if copy:
            vals = CS.read_snapshot(flat, p=p)
        else:
            with closing(C.read(p, timeout=CS.READ_WAIT_S)) as conn:
                conn.execute("BEGIN")
                vals = {name: CS.setting(name, conn=conn) for name in flat}
                q = ("SELECT s.name, s.act, s.rev, a.who, a.at_pacific FROM settings s LEFT JOIN acts a ON a.id=s.act AND "
                     "a.rev=s.rev WHERE s.name IN (%s)" % ",".join("?" * len(flat)))
                prov = {row["name"]: row for row in conn.execute(q, flat)}
    except (CS.SettingMissing, C.Unreadable, sqlite3.Error) as exc:
        raise RoleUnreadable("the role listing cannot read %s: %s" % (_where(p), exc)) from exc
    out = []
    for canon, (mn, en) in names.items():
        rows = [prov.get(mn), prov.get(en)]
        rows = [r for r in rows if r is not None]
        last = max(rows, key=lambda r: int(r["rev"] or 0)) if rows else None
        out.append({"role": canon, "kind": ROLES[canon]["kind"], "model": vals[mn], "effort": vals[en],
                    "who": (last["who"] if last else "copy"), "at": (last["at_pacific"] if last else "copy"),
                    "act": (last["act"] if last else None)})
    return out


def listing_lines(p=None):
    rows = listing(p)
    w = max(len(r["role"]) for r in rows)
    out = ["every role's model and effort (control store; `./pipe model <role> <model> [--effort <level>] --why ...`)"]
    for r in rows:
        out.append("%-*s  %-9s  %-20s %-6s  set by %s at %s" % (w, r["role"], r["kind"], r["model"], _eff(r["effort"]),
                                                                  r["who"], r["at"]))
    return out


def show_line(role, p=None):
    canon = _canon(role)
    cur = read(canon, p)
    return "%s: model %s, effort %s (control store; %s; reads: %s)" % (
        canon, cur["model"], _eff(cur["effort"]), APPLIES[ROLES[canon]["kind"]], ROLES[canon]["reads"])


# ---------------------------------------------------------------- the agent files

def _agent_path(root, canon):
    return os.path.join(root, AGENTS_DIR, canon + ".md")


def agent_text(text, model_name, lvl):
    """-> `text` with its frontmatter's `model:` line set to model_name and its `effort:` line set to lvl (removed when
    lvl is None). Raises ValueError when the file has no frontmatter or no model line."""
    m = re.match(r"\A---\n(.*?\n)---\n", text, re.S)
    if not m:
        raise ValueError("no frontmatter")
    lines = m.group(1).splitlines(True)
    mi = [i for i, ln in enumerate(lines) if ln.startswith("model:")]
    if len(mi) != 1:
        raise ValueError("frontmatter needs exactly one model: line")
    lines = [ln for ln in lines if not ln.startswith("effort:")]
    mi = [i for i, ln in enumerate(lines) if ln.startswith("model:")][0]
    lines[mi] = "model: %s\n" % model_name
    if lvl:
        lines.insert(mi + 1, "effort: %s\n" % lvl)
    return "---\n" + "".join(lines) + "---\n" + text[m.end():]


def agents(write=False, root=None, p=None):
    """-> [(path, what differs)] between each agent file and the store; with write, rewrites the files to match."""
    root = root or REPO
    diffs = []
    for canon, r in ROLES.items():
        if r["kind"] != "agent":
            continue
        cur = read(canon, p)
        path = _agent_path(root, canon)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        want = agent_text(text, cur["model"], cur["effort"])
        if want != text:
            diffs.append((path, "model %s, effort %s in the store" % (cur["model"], _eff(cur["effort"]))))
            if write:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(want)
    return diffs


# ---------------------------------------------------------------- the standing check: no second copy

# A literal that names a model of ours (a Claude tier or id, a Gemini or GPT model).
_MODEL_LIT = re.compile(r"^(opus|sonnet|fable|claude-[a-z0-9.-]+|gemini-[a-z0-9.-]+|gpt-[a-z0-9.-]+)$")
# The JSON keys that held a role's model before the migration; each must stay gone.
GONE_JSON = (
    ("src/RimMandrake/rimflow/maturation_dispatch.json", ("model",)),
    ("src/RimMandrake/rimflow/maturation_dispatch.json", ("ingame_model",)),
    ("src/RimMandrake/rimflow/maturation_dispatch.json", ("steward_model",)),
    ("src/RimMandrake/rimflow/dispatcher_schedule.json", ("roles", "Conductor", "model")),
    ("src/RimMandrake/rimflow/dispatcher_schedule.json", ("roles", "Operations", "model")),
    ("src/RimMandrake/rimflow/dispatcher_schedule.json", ("roles", "Operations", "model_by_mode")),
    ("src/RimMandrake/rimflow/dispatcher_schedule.json", ("roles", "Designer", "model")),
)
# The `--model` defaults of the launchers that read a role; each takes its default from the store.
ROLE_CLI = ("src/RimMandrake/rimflow/judge_beside.py", "src/RimMandrake/Utils/northstar_driver/judge_cli.py",
            "src/RimMandrake/rimflow/fast_add.py", "src/RimMandrake/rimflow/maturation.py")
# Files that may name a model as a literal at module level, each with its reason: the migration seed, and catalogues.
SEED_FILES = {
    "src/RimMandrake/rimflow/control_settings.py": "ROLE_SEEDS and the seat seeds: the migration seed, the one copy",
    "src/RimMandrake/rimflow/effort.py": "the effort table, its floors and the climb's route table (RUNGS, MODEL_UP): "
                                         "routes of the climb, no role's value",
}


def _json_has(doc, key):
    cur = doc
    for part in key:
        if isinstance(cur, list):
            cur = next((x for x in cur if isinstance(x, dict) and x.get("name") == part), None)
            if cur is None:
                return False
            continue
        if not isinstance(cur, dict) or part not in cur:
            return False
        cur = cur[part]
    return True


def _tracked_py(root):
    r = subprocess.run(["git", "-C", root, "ls-files", "-z", "--", "src/RimMandrake"], capture_output=True, text=True,
                       timeout=120)  # budget: danger=a hung git read holds the standing check with no end; evidence=git ls-files of this tree; longest=0.1s (one measured run, 2026-12-11)
    if r.returncode != 0:
        raise OSError("git ls-files: %s" % r.stderr.strip())
    return [f for f in r.stdout.split("\0") if f.endswith(".py") and "/fixtures/" not in f
            and not os.path.basename(f).startswith(("selftest_", "test_"))]


def copies(root=None, json_too=True):
    """-> [one line per second copy]: a module-level NAME holding MODEL bound to a model literal in any tracked
    non-test Python file (but SEED_FILES), a role launcher's `--model` default that is a literal, or (json_too) a JSON
    key of GONE_JSON. A test passes json_too=False for this tree: its settings files are the fleet's live settings,
    which a test may not open (live_settings_guard.py). Raises OSError when it cannot look."""
    root = root or REPO
    out = []
    for rel in _tracked_py(root):
        if rel in SEED_FILES:
            continue
        path = os.path.join(root, rel)
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except FileNotFoundError:
            continue
        if "model" not in text.lower() and rel not in ROLE_CLI and '"codex"' not in text:
            continue
        try:
            tree = ast.parse(text, filename=rel)
        except SyntaxError as exc:
            raise OSError("%s does not parse: %s" % (rel, exc))
        # A `codex exec` argv names its model (-m): with none, Codex runs on its CLI default (GPT-6.3 Astra, 2026-12-20,
        # too strong a model for review). `--help` argvs start no model.
        for node in ast.walk(tree):
            if (isinstance(node, ast.List) and len(node.elts) >= 2
                    and all(isinstance(e, ast.Constant) for e in node.elts[:2])
                    and tuple(e.value for e in node.elts[:2]) == ("codex", "exec")):
                words = [e.value for e in node.elts if isinstance(e, ast.Constant)]
                if "-m" not in words and "--help" not in words:
                    out.append("%s:%d: a `codex exec` argv names no model (-m): Codex would run on its CLI default; pass "
                               "-m role_models.model(<role>)" % (rel, node.lineno))
        for node in tree.body:
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                val = node.value
                if isinstance(val, ast.Constant) and isinstance(val.value, str) and _MODEL_LIT.match(val.value):
                    for target in targets:
                        if isinstance(target, ast.Name) and "model" in target.id.lower():
                            out.append("%s:%d: %s = %r is a second copy of a role's model; read role_models.model(<role>)"
                                       % (rel, node.lineno, target.id, val.value))
        if rel in ROLE_CLI:
            for node in ast.walk(tree):
                if (isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "add_argument" and node.args
                        and isinstance(node.args[0], ast.Constant) and node.args[0].value == "--model"):
                    for kw in node.keywords:
                        if (kw.arg == "default" and isinstance(kw.value, ast.Constant)
                                and isinstance(kw.value.value, str) and _MODEL_LIT.match(kw.value.value)):
                            out.append("%s:%d: --model default %r is a second copy of a role's model; default None "
                                       "and read role_models.model(<role>)" % (rel, node.lineno, kw.value.value))
    for rel, key in (GONE_JSON if json_too else ()):
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as f:
                doc = json.load(f)
        except FileNotFoundError:
            continue
        if _json_has(doc, key):
            out.append("%s: key %s is a second copy of a role's model; the store holds it (./pipe model)"
                       % (rel, ".".join(key)))
    return out


def orphan_settings():
    """-> the declared settings of the role family (`role_models.<role>.model|effort`) that no role in ROLES reads, in
    name order. The harm: a declared role setting with no role is a knob that turns nothing; `./pipe set` takes a value
    for it and no launch changes. read() reaches a role's two settings through setting_names(); a name outside those
    has no reader."""
    read_by_a_role = {n for canon in ROLES for n in setting_names(canon)}
    return sorted(n for n in CS.DECLARATIONS if n.startswith("role_models.") and n not in read_by_a_role)


def check(root=None, p=None, agents_too=True, json_too=True):
    """-> (exit code, lines): 0 no second copy and every agent file matches the store, 1 a copy or a difference,
    2 could not look."""
    try:
        bad = copies(root, json_too=json_too)
        bad += ["%s is declared in the control store and no role in ROLES reads it: add the role or delete the "
                "declaration" % n for n in orphan_settings()]
        if agents_too:
            bad += ["%s differs from the store (%s): role_models.py agents --write" % (os.path.relpath(path, root or
                                                                                                          REPO), why)
                    for path, why in agents(write=False, root=root, p=p)]
    except (OSError, ValueError, subprocess.SubprocessError, C.Unreadable) as exc:
        return 2, ["role_models check could not look: %s" % exc]
    if bad:
        return 1, bad
    return 0, ["role_models check: no second copy of a role's model; every agent file matches the store"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="every role's model and effort, with who set it and when")
    v = sub.add_parser("values", help="print '<model>\\t<effort>' of a role (for shell readers)")
    v.add_argument("role")
    a = sub.add_parser("agents", help="compare (or with --write, rewrite) .claude/agents/rm-*.md against the store")
    a.add_argument("--write", action="store_true")
    c = sub.add_parser("check", help="exit 1 on a second copy of a model or an agent file that differs from the store")
    c.add_argument("--root", default=None)
    c.add_argument("--no-agents", action="store_true", help="the code and JSON copies only (no store read)")
    o = ap.parse_args(argv)
    try:
        if o.cmd == "list":
            print("\n".join(listing_lines()))
            return 0
        if o.cmd == "values":
            cur = read(o.role)
            print("%s\t%s" % (cur["model"], cur["effort"] or ""))
            return 0
        if o.cmd == "agents":
            diffs = agents(write=o.write)
            for path, why in diffs:
                print("%s %s: %s" % ("WROTE" if o.write else "DIFFERS", os.path.relpath(path, REPO), why))
            if not diffs:
                print("every agent file matches the store")
            return 0 if (o.write or not diffs) else 1
        if o.cmd == "check":
            rc, lines = check(o.root, agents_too=not o.no_agents)
            print("\n".join(lines))
            return rc
    except C.Unreadable as exc:
        print("role_models: %s" % exc, file=sys.stderr)
        return C.UNREADABLE
    except C.Refused as exc:
        print("role_models: %s" % exc, file=sys.stderr)
        return C.REFUSED
    return 2


if __name__ == "__main__":
    sys.exit(main())
