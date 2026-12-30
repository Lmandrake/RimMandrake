#!/usr/bin/env python3
"""effort.py - the one table of the effort that every launch of ours states, and the steps of the stuck-worker ladder
(RIMMANDRAKE_PASS_EFFORT_ON_EVERY_LAUNCH_STEVEDESKTOP_RAN_MEDIUM, RIMMANDRAKE_ENACT_FABLE_EFFORT_LOW_BY_DEFAULT_RAISES_ITSELF;
page design/specs/2026-11-25-effort-ladder/boundary.md).

Effort tells a model how hard to think on each step. The owner, by card 2026-11-25: "No medium anywhere" (the floor
is high); a stuck worker: "Effort up, then model up"; a Fable run on stuck work: "High". The owner, 2026-12-03 1:57 PM
PST, replaced the card for Fable 5.2 and the Messenger window: "Please ask Conductor to change the default Fable 5.2
effort to Low for routine work, with the ability to escalate itself to Med or High when needing to think deeply on a
hard problem, then switch back to Low after complex results are done. Please change the default effort of this window
to low". So Fable starts at low and raises itself with the skills effort-high / effort-medium / effort-low (a skill's
frontmatter `effort:` sets the turn's effort; measured 2026-12-03, CLI 2.1.335); a hard Fable run (the ladder's step to
Fable, a Test Pilot sitting, a Rescue) starts at high; Opus and Sonnet keep the floor of high. Before this table no
launcher passed --effort: each run took its machine's settings file, and in three days SteveDesktop ran all 32 Opus
runs at medium.

    effort.py level [--model M] [--hard] [--window W]   print the level a launch states (claude_bounded.sh reads it)
    effort.py args [--model M] [--hard] [--window W]    print the argv words, `--effort <level>`

Every launch passes `effort_args(model)` (or `--effort` with `level(model)`); launch_permissions.py `effort_scan`
reads every launch in the tree and is red on one that does not.
"""
import argparse
import os
import re
import sys

LEVELS = ("low", "medium", "high", "xhigh", "max")     # the CLI's own order (claude --help, 2.1.326)
FLOOR = "high"      # the floor of Opus, Sonnet and a model of no tier (the card of 2026-11-25 stands for them)
# The ladder stops at xhigh: the fleet rule says max effort rarely pays. Danger guarded by the ladder's end: a run that
# climbs without end on a fault that needs the owner (the step after the top model is the Conductor, never a launch).
TOP = "xhigh"
HARD = "high"       # a run that is a hard problem by definition starts at least here (the ladder's Fable step, a pilot)
# The one table: model tier -> the level a launch of it states. Each value is at or over its tier's floor.
EFFORT = {
    "default": "high",
    "sonnet": "high",
    "opus": "high",
    "fable": "low",     # owner 2026-12-03: low for routine work; the run raises itself (effort-high, effort-medium)
}
# Each tier's floor. Opus, Sonnet and the default stay at FLOOR: check_table refuses a lower one.
FLOORS = {"default": FLOOR, "sonnet": FLOOR, "opus": FLOOR, "fable": "low"}
# Named exceptions: a window whose level is its own, whatever its model's floor (owner 2026-12-03 1:58 PM PST, typed in
# the Messenger window: "Please change the default effort of this window to low"; owner 2026-12-05, typed in the
# Conductor window: "I said to make this window's default effort medium from now on"). The Conductor window is named
# under its seat name and its role name. Each window's level lives in the control store (seat_windows.<seat>.effort,
# `./pipe model <seat> --effort <level>`), read at each launch; this names the windows only. A Fable helper has no
# window and still starts at low.
WINDOWS = ("messenger", "bench", "conductor")
# The stuck-worker ladder's model steps: a tier -> the model the next fresh run asks for. Fable is asked for by its
# full name (the fleet rule; the CLI's bare "fable" once launched claude-fable-5-1). Fable has no next tier: its stuck
# run goes to the Conductor, and the fleet allows one Fable attempt on a ticket.
MODEL_UP = {"sonnet": "opus", "opus": "claude-fable-5-2"}


class UnderFloor(ValueError):
    """A level under its model's floor, a word that is no level, or a window that the table does not name."""


def tier(model):
    """-> sonnet | opus | fable for a model alias or id, else None."""
    low = str(model or "").lower()
    hits = [t for t in ("sonnet", "opus", "fable") if t in low]
    return hits[0] if len(hits) == 1 else None


def floor(model=None, window=None, floors=None):
    """-> the lowest level a launch of `model` (or the named `window`) may state; raises UnderFloor for an unknown
    window. Store-managed seat windows read their current effort from the control store."""
    if window is not None:
        if window not in WINDOWS:
            raise UnderFloor("window %r is not in the effort table's WINDOWS (%s)" % (window, ", ".join(sorted(WINDOWS))))
        here = os.path.dirname(os.path.abspath(__file__))
        if here not in sys.path:
            sys.path.insert(0, here)
        import seat_model as SEAT_M
        return SEAT_M.read_seat_effort(window)
    floors = FLOORS if floors is None else floors
    return floors.get(tier(model) or "default", floors.get("default", FLOOR))


def checked(lvl, model=None, window=None, low=None):
    """-> lvl when it is a level at or over the floor of `model` (or `window`); raises UnderFloor by name. `low` is that
    floor when the caller has already read it (a window's floor is a control-store read)."""
    if lvl not in LEVELS:
        raise UnderFloor("effort %r is no level of the CLI (%s)" % (lvl, ", ".join(LEVELS)))
    low = floor(model, window) if low is None else low
    if LEVELS.index(lvl) < LEVELS.index(low):
        raise UnderFloor("effort %r is under the floor %r of %s: the owner ruled \"No medium anywhere\" (card "
                         "2026-11-25) for Opus and Sonnet" % (lvl, low, window or model or "a model of no tier"))
    return lvl


def check_table(table=None, floors=None):
    """-> [what is wrong] with the table: no default, a level under its tier's floor, a floor of Opus, Sonnet or the
    default under FLOOR, or a window level that is no level."""
    table = EFFORT if table is None else table
    floors = FLOORS if floors is None else floors
    bad = [] if "default" in table else ["the table has no default"]
    for k in ("default", "sonnet", "opus"):
        if floors.get(k) != FLOOR:
            bad.append("%s: its floor %r is not %r (the card of 2026-11-25 stands for Opus and Sonnet)"
                       % (k, floors.get(k), FLOOR))
    for k, v in sorted(table.items()):
        f = floors.get(k, floors.get("default", FLOOR))
        if v not in LEVELS:
            bad.append("%s: effort %r is no level" % (k, v))
        elif f in LEVELS and LEVELS.index(v) < LEVELS.index(f):
            bad.append("%s: effort %r is under its floor %r" % (k, v, f))
    return bad


def level(model=None, lvl=None, hard=False, window=None):
    """-> the checked explicit, window, or model level, raised to HARD for a hard run."""
    low = None
    if lvl:
        got = lvl
    elif window is not None:
        got = low = floor(model, window)      # one store read: the window's level is its own floor
    else:
        got = EFFORT.get(tier(model) or "default", EFFORT["default"])
    got = checked(got, model, window, low)
    if hard and LEVELS.index(got) < LEVELS.index(HARD):
        return HARD
    return got


def effort_args(model=None, lvl=None, hard=False, window=None):
    """-> ["--effort", level]: the words every launch carries."""
    return ["--effort", level(model, lvl, hard, window)]


def up(lvl):
    """-> the next level on the ladder, or None at TOP or over it. The ladder climbs Opus and Sonnet from the floor."""
    i = LEVELS.index(checked(lvl))
    return LEVELS[i + 1] if i < LEVELS.index(TOP) else None


def model_up(model):
    """-> the model the next fresh run asks for, or None for the top tier (or a model of no tier)."""
    return MODEL_UP.get(tier(model))


# ---- the route table: every provider's models, rungs and efforts (RIMMANDRAKE_BUILD_CLIMB_FOR_STUCK_CODEX_AND_GEMINI_RUNS;
# design/specs/2026-12-07-one-decider/design.md section 4.4 and 7). A route is a provider, a model family and an effort. The
# climb (left_open_continue.ladder_step) reads only this table: effort up on the same route, another provider on the same
# rung, a model on the next rung. Rung 1: Sonnet, the default Codex model, the default Gemini model. Rung 2: Opus and the
# second model of Codex and of Gemini. Rung 3: Fable 5.2 alone.
# Evidence for the Codex and Gemini rows (2026-12-07): the Codex default `gpt-6.1-sol` is the Dispatch worker's default
# (~/dev/Dispatch/providers/chatgpt/bin/codex_worker.py) and `gpt-6.2-sol` is the model of the fresh reader (fresh_read_beside.READER_MODEL);
# the Gemini default `gemini-4-neon-high` is gemini_lane.DEFAULT_MODEL, and Carbon is the only other Gemini family at full
# strength: Dispatch's agy README scores Neon high 59.8 and xhigh 61.5, Carbon high 60.1 (it offers no xhigh), Hydrogen
# "the fast tier" 50.8 (so it is not a rung). Carbon's rung is a guess [~60%]: the scores sit within noise of Neon's; the
# daily review (design.md section 8) corrects this table when the records say so.
PROVIDERS = ("claude", "codex", "gemini")
# rung -> provider -> {family, start effort, top effort the climb reaches, launch model}. For Gemini the launch model is the
# family and the effort joined (`gemini-4-neon-high`); for Codex it is `-m <model>` and `model_reasoning_effort`.
RUNGS = {
    1: {"claude": {"family": "sonnet", "start": "high", "top": "xhigh", "model": "sonnet"},
        "codex": {"family": "gpt-6.1-sol", "start": "high", "top": "xhigh", "model": "gpt-6.1-sol"},
        "gemini": {"family": "gemini-4-neon", "start": "high", "top": "xhigh", "model": None}},
    2: {"claude": {"family": "opus", "start": "high", "top": "xhigh", "model": "opus"},
        "codex": {"family": "gpt-6.2-sol", "start": "high", "top": "xhigh", "model": "gpt-6.2-sol"},
        "gemini": {"family": "gemini-4-carbon", "start": "high", "top": "high", "model": None}},
    3: {"claude": {"family": "fable", "start": "high", "top": "high", "model": "claude-fable-5-2"}},
}
# The order in which work that no provider must do is offered: Gemini, whose week expires unused, then Codex, whose week art
# needs, then Claude (its account is the scarcest). The climb, the sealed readers (fresh_read_beside.SEALED_PROVIDERS) and
# the consults (Utils/gpt_consult.py) follow it. Not a limit: every provider on the rung is offered before the next rung.
STEP_ORDER = ("gemini", "codex", "claude")
# The Codex art model: known to the table (so a store row and a launch may name it) but on NO rung, so the climb never offers
# it to a stuck non-art run. Danger guarded: GPT-6.3 Astra is reserved to art outside HanSolo (the owner, S20261221T071816Z-3ee5, 2026-12-20
# 11:18 PM PST: "please utilize that model when calling Codex for art"); codex_art_model.py reads which model art uses from
# the control store (role codex-art); this entry only says the name is a real Codex model that takes the CLI's levels.
CODEX_ART_MODELS = ("gpt-6.3-astra",)
# HanSolo only (owner, 2026-12-28). Do not add these specialists to the general climb.
HANSOLO_CODEX = {
    "fable": CODEX_ART_MODELS[0],
    "opus": RUNGS[2]["codex"]["model"],
    "sonnet": RUNGS[1]["codex"]["model"],
    "pictures": "gpt-6.1-terra",
}
_NO_MODEL = (None, "", "inherit", "config", "default")      # a Codex or Gemini run with no named model runs rung 1's


def _family(provider, model):
    """-> (family, effort named in the model or None) for a model as a launch spells it, else (None, None)."""
    m = str(model or "")
    if provider == "claude":
        return tier(m), None
    if provider == "codex":
        return (RUNGS[1]["codex"]["family"] if m in _NO_MODEL else m), None
    if provider == "gemini":
        if m in _NO_MODEL:
            m = RUNGS[1]["gemini"]["family"] + "-" + RUNGS[1]["gemini"]["start"]
        for lv in ("xhigh", "high", "medium", "low"):
            if m.endswith("-" + lv):
                return m[:-len(lv) - 1], lv
        return m, None
    return None, None


def rung_of(provider, model):
    """-> the rung (1, 2, 3) of a provider's model, or None for a model that the table does not name (no step is guessed)."""
    fam, _ = _family(provider, model)
    for r, row in sorted(RUNGS.items()):
        if provider in row and row[provider]["family"] == fam:
            return r
    return None


def route_efforts(provider, rung):
    """-> the efforts the climb walks on one route, lowest first: its start, then up to its top."""
    row = (RUNGS.get(rung) or {}).get(provider)
    if not row:
        return []
    i0, i1 = LEVELS.index(row["start"]), LEVELS.index(row["top"])
    return list(LEVELS[i0:i1 + 1])


def route(provider, model=None, lvl=None):
    """-> (provider, family, effort) of a run's route, normalised, or None for a route the table does not name."""
    if provider not in PROVIDERS:
        return None
    fam, named = _family(provider, model)
    r = rung_of(provider, model)
    if fam is None or r is None:
        return None
    eff = lvl or named or RUNGS[r][provider]["start"]
    if eff not in LEVELS:
        return None
    return provider, fam, eff


def route_key(provider, model=None, lvl=None):
    """-> "provider/family/effort", the one spelling of a route in a job's tried list, or None for an unnamed route."""
    got = route(provider, model, lvl)
    return "/".join(got) if got else None


def parse_route_key(key):
    """-> {key, provider, family, model, effort, rung} for a route key of RUNGS, or None for an unknown or under-floor route."""
    parts = str(key or "").strip().split("/")
    if len(parts) != 3:
        return None
    provider, family, lvl = parts
    if provider not in PROVIDERS or lvl not in LEVELS:
        return None
    for r, row in sorted(RUNGS.items()):
        entry = row.get(provider)
        if not entry or entry["family"] != family:
            continue
        lm = launch_model(provider, r, lvl)
        if not lm:
            return None
        if provider == "claude" and LEVELS.index(lvl) < LEVELS.index(floor(lm)):
            return None
        norm = route_key(provider, lm, lvl)
        if norm != "/".join((provider, family, lvl)):
            return None
        return {"key": norm, "provider": provider, "family": family, "model": lm, "effort": lvl, "rung": r}
    return None


def route_start(provider, rung):
    """-> (launch model, start effort) of a provider on a rung, or None when the provider has no model there."""
    row = (RUNGS.get(rung) or {}).get(provider)
    return (launch_model(provider, rung, row["start"]), row["start"]) if row else None


def launch_model(provider, rung, lvl=None):
    """-> the model a launch of this route asks for (Gemini: its id with the effort), or None."""
    row = (RUNGS.get(rung) or {}).get(provider)
    if not row:
        return None
    if provider == "gemini":
        return "%s-%s" % (row["family"], lvl or row["start"])
    return row["model"]


def effort_next(provider, model, lvl=None):
    """-> the next effort on the same route, or None at the route's top."""
    got = route(provider, model, lvl)
    if got is None:
        return None
    walk = route_efforts(provider, rung_of(provider, model))
    return walk[walk.index(got[2]) + 1] if got[2] in walk and walk.index(got[2]) + 1 < len(walk) else None


_CLAUDE_VERSIONED_RX = re.compile(
    r"^claude-(sonnet|opus|fable)-[0-9]+(?:-[0-9]+)*(?:-(low|medium|high|xhigh|max))?$"
)


def known_models(provider=None):
    """-> ordered list of valid launch model names from RUNGS for `provider` (or all providers when None)."""
    provs = (str(provider).strip().lower(),) if provider else PROVIDERS
    out = []
    for p in provs:
        if p not in PROVIDERS:
            continue
        for r, row in sorted(RUNGS.items()):
            entry = row.get(p)
            if not entry:
                continue
            if p == "gemini":
                for lv in route_efforts("gemini", r):
                    m = launch_model("gemini", r, lv)
                    if m and m not in out:
                        out.append(m)
            else:
                m = entry.get("model")
                if m and m not in out:
                    out.append(m)
        if p == "codex":
            out.extend(m for m in CODEX_ART_MODELS if m not in out)
    return out


def valid_model_names(provider=None):
    """-> comma-separated string of valid model names from RUNGS for `provider` (or all providers)."""
    return ", ".join(known_models(provider))


def _claude_known_entry(model):
    """-> (rung, entry, embedded_effort) if `model` is a known Claude model in RUNGS, else None."""
    low = str(model or "").strip().lower()
    if not low:
        return None
    for r, row in sorted(RUNGS.items()):
        entry = row.get("claude")
        if entry and low in (entry["family"], str(entry["model"]).lower()):
            return r, entry, None
    m = _CLAUDE_VERSIONED_RX.fullmatch(low)
    if m:
        fam, emb = m.group(1), m.group(2)
        for r, row in sorted(RUNGS.items()):
            entry = row.get("claude")
            if entry and entry["family"] == fam:
                return r, entry, emb
    return None


def is_known_model(model, provider=None):
    """-> True when `model` is known in RUNGS for `provider` (or any provider when None)."""
    if model is None or not str(model).strip():
        return False
    provs = (str(provider).strip().lower(),) if provider else PROVIDERS
    for p in provs:
        m, _e, err = resolve_model(p, model, None)
        if err is None and m:
            return True
    return False


def resolve_model(provider, model=None, lvl=None):
    """Validate and resolve `(provider, model, lvl)` strictly against RUNGS/EFFORT/FLOORS.

    -> (launch_model, effort, None) on success, or (None, None, error_text_with_valid_names) on failure.
    Never guesses an unknown model or unsupported effort.
    """
    prov = str(provider or "").strip().lower()
    if prov not in PROVIDERS:
        return None, None, "unknown provider %r (valid providers: %s)" % (provider, ", ".join(PROVIDERS))
    m_str = "" if model is None else str(model).strip()
    l_str = None if lvl is None or not str(lvl).strip() else str(lvl).strip().lower()
    if l_str is not None and l_str not in LEVELS:
        return None, None, "unknown effort %r (valid efforts: %s; valid %s models: %s)" % (
            lvl, ", ".join(LEVELS), prov, valid_model_names(prov))

    if prov == "claude":
        if not m_str or m_str in _NO_MODEL:
            r, entry, emb = 1, RUNGS[1]["claude"], None
        else:
            hit = _claude_known_entry(m_str)
            if hit is None:
                return None, None, "unknown claude model %r (not in effort.py); valid names: %s" % (
                    model, valid_model_names("claude"))
            r, entry, emb = hit
        lm = entry["model"]
        eff = l_str or emb or level(lm)
        try:
            eff = checked(eff, lm)
        except UnderFloor as exc:
            return None, None, "%s; valid names: %s" % (exc, valid_model_names("claude"))
        return lm, eff, None

    if prov == "codex":
        if m_str in CODEX_ART_MODELS:               # off the ladder: no rung, the levels of the CLI
            return m_str, l_str or RUNGS[1]["codex"]["start"], None
        if not m_str or m_str in _NO_MODEL:
            r, entry = 1, RUNGS[1]["codex"]
        else:
            found = None
            for rk, row in sorted(RUNGS.items()):
                e = row.get("codex")
                if e and m_str in (e["family"], e["model"]):
                    found = (rk, e)
                    break
            if found is None:
                return None, None, "unknown codex model %r (not in effort.py); valid names: %s" % (
                    model, valid_model_names("codex"))
            r, entry = found
        eff = l_str or entry["start"]
        allowed = route_efforts("codex", r)
        if eff not in allowed:
            return None, None, "unsupported effort %r for codex model %s (valid efforts: %s); valid names: %s" % (
                eff, entry["model"], ", ".join(allowed), valid_model_names("codex"))
        return entry["model"], eff, None

    # gemini
    if not m_str or m_str in _NO_MODEL:
        r, entry, named = 1, RUNGS[1]["gemini"], None
    else:
        fam, named = _family("gemini", m_str)
        found = None
        for rk, row in sorted(RUNGS.items()):
            e = row.get("gemini")
            if e and e["family"] == fam:
                found = (rk, e)
                break
        if found is None:
            return None, None, "unknown gemini model %r (not in effort.py); valid names: %s" % (
                model, valid_model_names("gemini"))
        r, entry = found
    if named and l_str and named != l_str:
        return None, None, "conflicting gemini model %r and effort %r; valid names: %s" % (
            model, l_str, valid_model_names("gemini"))
    eff = l_str or named or entry["start"]
    allowed = route_efforts("gemini", r)
    if eff not in allowed:
        return None, None, "unsupported effort %r for gemini model %s (valid efforts: %s); valid names: %s" % (
            eff, entry["family"], ", ".join(allowed), valid_model_names("gemini"))
    return launch_model("gemini", r, eff), eff, None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("level", "args", "check"))
    ap.add_argument("--model")
    ap.add_argument("--hard", action="store_true", help="a run that is a hard problem by definition: at least %s" % HARD)
    ap.add_argument("--window", help="a named window of the table (%s)" % ", ".join(sorted(WINDOWS)))
    a = ap.parse_args(argv)
    if a.cmd == "check":
        bad = check_table()
        print("\n".join(bad) if bad else "OK: every level is at or over its floor")
        return 1 if bad else 0
    try:
        words = effort_args(a.model, hard=a.hard, window=a.window)
    except UnderFloor as e:
        print("REFUSED: %s" % e, file=sys.stderr)
        return 2
    print(words[1] if a.cmd == "level" else " ".join(words))
    return 0


if __name__ == "__main__":
    sys.exit(main())
