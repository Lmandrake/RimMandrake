#!/usr/bin/env python3
"""launch_providers.py: one registry and resolver for every LLM launch kind across maturation_dispatch.py and
list_dispatch.py.

Page: design/specs/2026-12-12-mod-in-game-provider/boundary.md
Item: RIMMANDRAKE_ROUTE_IN_GAME_VISIT_TO_ANY_PROVIDER
"""
import ast
import os
import re
from collections import Counter
from pathlib import Path

PROVIDERS = ("claude", "gemini", "codex")
DEFAULT_PROVIDER = "claude"
SETTING = "router.launch_providers"
IN_GAME_PROVIDER_SETTING = "mod_pipeline.in_game_provider"

# One authoritative table of every LLM launch kind in maturation_dispatch.py (including maturation_autonomy.py)
# and list_dispatch.py (including codex_lane.py).
# Every kind must either list at least one non-Claude provider (routing outside Claude) or carry a recorded,
# evidence-backed reservation dict {provider, evidence, date}.
LAUNCH_KINDS = {
    # ---- maturation_dispatch.py & maturation_autonomy.py ----
    "maturation.stage3_build": {
        "dispatcher": "maturation_dispatch",
        "module": "src/RimMandrake/rimflow/maturation_dispatch.py",
        "functions": ("decide", "execute", "pilot_launch"),
        "needs": "offline",
        "route_setting": "mod_pipeline.build_provider",
        "fallback_cfg_key": "build_provider",
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "maturation.cert_red_builder": {
        "dispatcher": "maturation_dispatch",
        "module": "src/RimMandrake/rimflow/maturation_dispatch.py",
        "functions": ("cert_red_decide", "cert_launch"),
        "needs": "offline",
        "route_setting": "mod_pipeline.build_provider",
        "fallback_cfg_key": "build_provider",
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "maturation.steward": {
        "dispatcher": "maturation_dispatch",
        "module": "src/RimMandrake/rimflow/maturation_autonomy.py",
        "functions": ("_gate", "_execute_one", "_execute_whole_one"),
        "needs": "offline",
        "route_setting": "mod_pipeline.steward_provider",
        "fallback_cfg_key": "steward_provider",
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "maturation.fixer_offline": {
        "dispatcher": "maturation_dispatch",
        "module": "src/RimMandrake/rimflow/maturation_autonomy.py",
        "functions": ("_gate", "_execute_one", "_execute_whole_one"),
        "needs": "offline",
        "route_setting": "mod_pipeline.steward_provider",
        "fallback_cfg_key": "steward_provider",
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "maturation.fixer_live": {
        "dispatcher": "maturation_dispatch",
        "module": "src/RimMandrake/rimflow/maturation_autonomy.py",
        "functions": ("_gate", "_execute_one", "_execute_whole_one"),
        "needs": "game-up",
        "route_setting": "mod_pipeline.in_game_provider",
        "fallback_cfg_key": "in_game_provider",
        "providers": ("claude", "gemini"),
        "reservation": None,
    },
    "maturation.holder_offline": {
        "dispatcher": "maturation_dispatch",
        "module": "src/RimMandrake/rimflow/maturation_dispatch.py",
        "functions": ("pilot_holders", "road_back_holder"),
        "needs": "offline",
        "route_setting": "mod_pipeline.steward_provider",
        "fallback_cfg_key": "steward_provider",
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "maturation.holder_live": {
        "dispatcher": "maturation_dispatch",
        "module": "src/RimMandrake/rimflow/maturation_dispatch.py",
        "functions": ("pilot_holders", "road_back_holder"),
        "needs": "game-up",
        "route_setting": "mod_pipeline.in_game_provider",
        "fallback_cfg_key": "in_game_provider",
        "providers": ("claude", "gemini"),
        "reservation": None,
    },
    "maturation.form_repair": {
        "dispatcher": "maturation_dispatch",
        "module": "src/RimMandrake/rimflow/maturation_dispatch.py",
        "functions": ("form_repair_step", "repair_launch"),
        "needs": "offline",
        "route_setting": "mod_pipeline.steward_provider",
        "fallback_cfg_key": "steward_provider",
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "maturation.fault_repair": {
        "dispatcher": "maturation_dispatch",
        "module": "src/RimMandrake/rimflow/maturation_dispatch.py",
        "functions": ("fault_repair_step", "repair_launch"),
        "needs": "offline",
        "route_setting": "mod_pipeline.steward_provider",
        "fallback_cfg_key": "steward_provider",
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "maturation.bar_text_repair": {
        "dispatcher": "maturation_dispatch",
        "module": "src/RimMandrake/rimflow/maturation_dispatch.py",
        "functions": ("decide_text_repair", "text_repair_launch"),
        "needs": "offline",
        "route_setting": "router.launch_providers",
        "fallback_cfg_key": "steward_provider",
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "maturation.blind_cycle": {
        "dispatcher": "maturation_dispatch",
        "module": "src/RimMandrake/rimflow/maturation_dispatch.py",
        "functions": ("decide_blind", "decide_void_resume", "execute", "pilot_launch"),
        "needs": "offline",
        "route_setting": "mod_pipeline.blind_provider",
        "fallback_cfg_key": "blind_provider",
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "maturation.card_look": {
        "dispatcher": "maturation_dispatch",
        "module": "src/RimMandrake/rimflow/maturation_dispatch.py",
        "functions": ("launch_card_look",),
        "needs": "offline",
        "route_setting": "router.launch_providers",
        "fallback_cfg_key": None,
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "maturation.look_cal": {
        "dispatcher": "maturation_dispatch",
        "module": "src/RimMandrake/rimflow/maturation_dispatch.py",
        "functions": ("look_cal_launch", "look_cal_worker"),
        "needs": "offline",
        "route_setting": "router.launch_providers",
        "fallback_cfg_key": None,
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    # the walk look unit (walk_stage.py stages, then walk_look.py judge): its judge is routed by judge_beside.look_route
    "maturation.walk_look": {
        "dispatcher": "maturation_dispatch",
        "module": "src/RimMandrake/rimflow/maturation_dispatch.py",
        "functions": ("walk_look_unit", "walk_look_worker"),
        "needs": "game-up",
        "route_setting": "router.launch_providers",
        "fallback_cfg_key": None,
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "maturation.in_game_visit": {
        "dispatcher": "maturation_dispatch",
        "module": "src/RimMandrake/rimflow/maturation_dispatch.py",
        "functions": ("decide_ingame", "execute", "pilot_launch"),
        "needs": "game-up",
        "route_setting": "mod_pipeline.in_game_provider",
        "fallback_cfg_key": "in_game_provider",
        "providers": ("claude", "gemini"),
        "reservation": None,
    },
    "maturation.in_game_share": {
        "dispatcher": "maturation_dispatch",
        "module": "src/RimMandrake/rimflow/maturation_dispatch.py",
        "functions": ("decide_share", "share_launch"),
        "needs": "game-up",
        "route_setting": "mod_pipeline.in_game_provider",
        "fallback_cfg_key": "in_game_provider",
        "providers": ("claude", "gemini"),
        "reservation": None,
    },
    # ---- list_dispatch.py & codex_lane.py ----
    "list.work": {
        "dispatcher": "list_dispatch",
        "module": "src/RimMandrake/rimflow/list_dispatch.py",
        "functions": ("_decide", "router_sends", "execute", "launch_bundle_row"),
        "needs": "offline",
        "route_setting": "router.launch_providers",
        "fallback_cfg_key": None,
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "list.direct": {
        "dispatcher": "list_dispatch",
        "module": "src/RimMandrake/rimflow/list_dispatch.py",
        "functions": ("_decide", "router_sends", "execute"),
        "needs": "offline",
        "route_setting": "router.launch_providers",
        "fallback_cfg_key": None,
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "list.kind_bundle": {
        "dispatcher": "list_dispatch",
        "module": "src/RimMandrake/rimflow/list_dispatch.py",
        "functions": ("_decide", "launch_kinds", "router_sends", "launch_bundle_row"),
        "needs": "offline",
        "route_setting": "router.launch_providers",
        "fallback_cfg_key": None,
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "list.judge": {
        "dispatcher": "list_dispatch",
        "module": "src/RimMandrake/rimflow/list_dispatch.py",
        "functions": ("_decide", "execute"),
        "needs": "offline",
        "route_setting": "router.launch_providers",
        "fallback_cfg_key": None,
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "list.live_check": {
        "dispatcher": "list_dispatch",
        "module": "src/RimMandrake/rimflow/list_dispatch.py",
        "functions": ("_decide", "execute"),
        "needs": "game-up",
        "route_setting": "router.launch_providers",
        "fallback_cfg_key": "in_game_provider",
        "providers": ("claude", "gemini"),
        "reservation": None,
    },
    "list.repair_check": {
        "dispatcher": "list_dispatch",
        "module": "src/RimMandrake/rimflow/list_dispatch.py",
        "functions": ("_decide", "execute"),
        "needs": "offline",
        "route_setting": "router.launch_providers",
        "fallback_cfg_key": None,
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "list.close_fix": {
        "dispatcher": "list_dispatch",
        "module": "src/RimMandrake/rimflow/list_dispatch.py",
        "functions": ("_decide", "execute"),
        "needs": "offline",
        "route_setting": "router.launch_providers",
        "fallback_cfg_key": None,
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "list.take": {
        "dispatcher": "list_dispatch",
        "module": "src/RimMandrake/rimflow/list_dispatch.py",
        "functions": ("_decide", "execute"),
        "needs": "offline",
        "route_setting": "router.launch_providers",
        "fallback_cfg_key": None,
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "list.chain_take": {
        "dispatcher": "list_dispatch",
        "module": "src/RimMandrake/rimflow/list_dispatch.py",
        "functions": ("_decide", "execute"),
        "needs": "offline",
        "route_setting": "router.launch_providers",
        "fallback_cfg_key": None,
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "list.lane_cause": {
        "dispatcher": "list_dispatch",
        "module": "src/RimMandrake/rimflow/list_dispatch.py",
        "functions": ("_decide", "execute"),
        "needs": "offline",
        "route_setting": "router.launch_providers",
        "fallback_cfg_key": None,
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
    "list.bundle_recovery": {
        "dispatcher": "list_dispatch",
        "module": "src/RimMandrake/rimflow/list_dispatch.py",
        "functions": ("_decide", "execute"),
        "needs": "offline",
        "route_setting": "router.launch_providers",
        "fallback_cfg_key": None,
        "providers": ("claude", "gemini", "codex"),
        "reservation": None,
    },
}

# Zero-token local program units (not LLM runs; no provider or model).
ZERO_TOKEN_KINDS = {
    "cert_rerun": {
        "module": "src/RimMandrake/rimflow/maturation_dispatch.py",
        "functions": ("cert_rerun_unit", "cert_rerun_launch"),
        "why": "zero-token local certificate rerun / red-seen replay",
    },
    "game_deploy": {
        "module": "src/RimMandrake/rimflow/maturation_dispatch.py",
        "functions": ("game_deploy_unit", "game_deploy_launch"),
        "why": "zero-token local mod deploy / game-repair unit",
    },
    "preflight": {
        "module": "src/RimMandrake/rimflow/maturation_dispatch.py",
        "functions": ("preflight_unit",),
        "why": "zero-token local preflight check unit",
    },
    "autonomy_acts": {
        "module": "src/RimMandrake/rimflow/maturation_autonomy.py",
        "functions": ("execute",),
        "why": "zero-token local git/ledger/state pipeline acts (NO_SLOT_AUT)",
    },
}

# Mapping from list_dispatch row["kind"] values to canonical LAUNCH_KINDS keys.
LIST_ROW_KIND_MAP = {
    "work": "list.work",
    "direct": "list.direct",
    "judge": "list.judge",
    "close_fix": "list.close_fix",
    "take": "list.take",
    "chain_take": "list.chain_take",
    "lane_cause": "list.lane_cause",
    "consult": "list.bundle_recovery",
    "pilot": "list.bundle_recovery",
    "review": "list.bundle_recovery",
}

# Mapping from maturation_dispatch C.launch_unit families to LAUNCH_KINDS / ZERO_TOKEN_KINDS.
MATURATION_UNIT_FAMILY_MAP = {
    "cert_rerun": ("zero_token", "cert_rerun"),
    "game_deploy": ("zero_token", "game_deploy"),
    "preflight": ("zero_token", "preflight"),
    "card_look": ("llm", "maturation.card_look"),
    "look_cal": ("llm", "maturation.look_cal"),
    "watch_cal": ("llm", "maturation.look_cal"),
    "walk_look": ("llm", "maturation.walk_look"),
}


def read_launch_providers(p=None):
    """-> probe_result.Answer of control store setting router.launch_providers.
    SettingMissing (before migration) is PR.empty(); unreadable store is PR.could_not_look(cause)."""
    import control_settings as S
    import probe_result as PR

    try:
        return PR.value(S.setting(SETTING, p=p))
    except Exception as exc:  # noqa: BLE001
        if type(exc).__name__ == "SettingMissing":
            return PR.empty()
        return PR.could_not_look("%s: %s" % (type(exc).__name__, exc))


def _normalize_provider(raw, mod=None, label="launch_provider"):
    if isinstance(raw, dict):
        mod_key = os.path.basename(os.path.normpath(str(mod))) if mod else None
        if mod and mod in raw:
            raw = raw[mod]
        elif mod_key and mod_key in raw:
            raw = raw[mod_key]
        else:
            raw = raw.get("default")
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    if isinstance(raw, str) and raw.strip().lower() in PROVIDERS:
        return raw.strip().lower()
    raise ValueError("unknown %s %r (expected one of %s or null)" % (label, raw, ", ".join(PROVIDERS)))


def resolve(kind, cfg=None, mod=None, *, table=None):
    """-> 'claude', 'gemini', or 'codex' for canonical launch kind `kind`.
    Precedence:
      1. Explicit non-null entry in `table` (or `cfg['launch_providers']`) for `kind`
      2. Stage fallback setting in `cfg` (e.g. `build_provider`, `steward_provider`, `blind_provider`, `in_game_provider`)
      3. 'claude'
    """
    chosen = _chosen(kind, cfg, mod, table)
    if chosen == "codex":
        # his order of 2026-12-20: Codex is for art generation only; no launch kind here makes art, so a stop on Codex
        # that does not name `other` sends the launch to Claude (or the first other provider the kind lists)
        import codex_art_only
        if codex_art_only.refusal("other"):
            provs = tuple(LAUNCH_KINDS[kind].get("providers") or ())
            return "claude" if (not provs or "claude" in provs) else next(
                (p for p in provs if p != "codex"), DEFAULT_PROVIDER)
    return chosen


def _chosen(kind, cfg, mod, table):
    spec = LAUNCH_KINDS.get(kind)
    if spec is None:
        raise KeyError("unknown launch kind %r" % (kind,))
    cfg = cfg or {}
    lp_map = table if table is not None else cfg.get("launch_providers")
    if isinstance(lp_map, dict) and kind in lp_map:
        chosen = _normalize_provider(lp_map.get(kind), mod=mod, label="launch_providers[%s]" % kind)
        if chosen is not None:
            return chosen
    fb = spec.get("fallback_cfg_key")
    if fb and fb in cfg:
        chosen = _normalize_provider(cfg.get(fb), mod=mod, label=fb)
        if chosen is not None:
            return chosen
    return DEFAULT_PROVIDER


def validate_entry(kind, spec):
    """-> list of failure strings for one LAUNCH_KINDS entry (empty list = valid)."""
    errs = []
    if not isinstance(spec, dict):
        return ["%s: entry is not a dict" % kind]
    providers = tuple(spec.get("providers") or ())
    non_claude = [p for p in providers if p != "claude"]
    res = spec.get("reservation")
    if not non_claude:
        if not (isinstance(res, dict) and str(res.get("provider") or "").strip()
                and str(res.get("evidence") or "").strip() and str(res.get("date") or "").strip()):
            errs.append("%s: no non-Claude provider route and no recorded evidence-backed reservation" % kind)
    if not spec.get("route_setting"):
        errs.append("%s: missing route_setting" % kind)
    if not spec.get("functions"):
        errs.append("%s: missing dispatcher functions" % kind)
    return errs


def _audit_autonomy_launch_sites(tree):
    # These shared launch sites serve the steward and both fixer kinds.
    registered = {("_execute_one", "do_launch"): 1, ("_execute_whole_one", "send_mod_build"): 1}
    seen = Counter()
    failures = []
    for fn in tree.body:
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for call in ast.walk(fn):
            if not isinstance(call, ast.Call):
                continue
            if isinstance(call.func, ast.Name):
                launcher = call.func.id
            elif isinstance(call.func, ast.Attribute):
                launcher = call.func.attr
            else:
                continue
            if launcher not in ("launch_brief", "do_launch", "do_send", "send_mod_build"):
                continue
            site = (fn.name, launcher)
            seen[site] += 1
            if seen[site] > registered.get(site, 0):
                failures.append("maturation_autonomy.py:%d: unregistered autonomy launch %s in %s" %
                                (call.lineno, launcher, fn.name))
    return failures


def audit_dispatcher_launch_kinds(repo_root):
    """Audit maturation_dispatch.py, maturation_autonomy.py, and list_dispatch.py against LAUNCH_KINDS.
    -> {'ok': bool, 'failures': [...], 'llm_kinds': int, 'zero_token_kinds': int}."""
    root = Path(repo_root)
    failures = []
    fn_cache = {}
    trees = {}

    def funcs_of(rel):
        if rel not in fn_cache:
            tree = ast.parse((root / rel).read_text(encoding="utf-8"))
            trees[rel] = tree
            fn_cache[rel] = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
        return fn_cache[rel]

    # 1. Validate every registered LLM launch kind and verify its functions exist.
    for kind, spec in sorted(LAUNCH_KINDS.items()):
        failures.extend(validate_entry(kind, spec))
        mod_rel = spec.get("module")
        if not mod_rel or not (root / mod_rel).is_file():
            failures.append("%s: module %r does not exist" % (kind, mod_rel))
            continue
        have = funcs_of(mod_rel)
        for fn in spec.get("functions") or ():
            if fn not in have:
                failures.append("%s: function %s missing from %s" % (kind, fn, mod_rel))

    # 2. Verify every zero-token kind's functions exist.
    for zkind, zspec in sorted(ZERO_TOKEN_KINDS.items()):
        mod_rel = zspec.get("module")
        if not mod_rel or not (root / mod_rel).is_file():
            failures.append("zero_token.%s: module %r does not exist" % (zkind, mod_rel))
            continue
        have = funcs_of(mod_rel)
        for fn in zspec.get("functions") or ():
            if fn not in have:
                failures.append("zero_token.%s: function %s missing from %s" % (zkind, fn, mod_rel))

    autonomy = trees.get("src/RimMandrake/rimflow/maturation_autonomy.py")
    if autonomy is not None:
        failures.extend(_audit_autonomy_launch_sites(autonomy))

    # 3. Scan maturation_dispatch.py for every C.launch_unit(..., {"family": "..."}) family.
    md_src = (root / "src/RimMandrake/rimflow/maturation_dispatch.py").read_text(encoding="utf-8")
    for fam in sorted(set(re.findall(r'["\']family["\']\s*:\s*["\']([a-z0-9_]+)["\']', md_src))):
        if fam not in MATURATION_UNIT_FAMILY_MAP:
            failures.append("maturation_dispatch.py: unregistered launch_unit family %r" % fam)

    # 4. Scan list_dispatch.py for every explicit launch kind assigned in _decide / execute / BUNDLE_RUN_ROUTES.
    ld_src = (root / "src/RimMandrake/rimflow/list_dispatch.py").read_text(encoding="utf-8")
    # Every kind="..." in _decide row.update(...) or BUNDLE_RUN_ROUTES values
    for m in re.finditer(r'row\.update\([^)]*\bkind\s*=\s*["\']([a-z0-9_]+)["\']', ld_src):
        rk = m.group(1)
        if rk not in LIST_ROW_KIND_MAP:
            failures.append("list_dispatch.py: unregistered row kind %r in _decide" % rk)
    # Check BUNDLE_RUN_ROUTES values in AST
    ld_tree = ast.parse(ld_src)
    for node in ld_tree.body:
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id == "BUNDLE_RUN_ROUTES" and isinstance(node.value, ast.Dict):
                    for val in node.value.values:
                        if isinstance(val, ast.Constant) and isinstance(val.value, str):
                            if val.value not in LIST_ROW_KIND_MAP:
                                failures.append("list_dispatch.py: unregistered BUNDLE_RUN_ROUTES kind %r" % val.value)

    return {
        "ok": not failures,
        "failures": failures,
        "llm_kinds": len(LAUNCH_KINDS),
        "zero_token_kinds": len(ZERO_TOKEN_KINDS),
    }
