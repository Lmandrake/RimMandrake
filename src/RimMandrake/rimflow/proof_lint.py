"""proof_lint.py -- which live-proof command lines a mod proof may name (refused_proof, live_rules): one literal command with no
expansion, no game load or kill and no write to the owner's ledger. Read by the binding tests of the mods."""
import glob
import os
import re
import sys
try:                                    # whole text, never a silent cut (RIMMANDRAKE_STORE_TEXT_WHOLE_NO_CUTS)
    from . import fulltext
except ImportError:
    import fulltext  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULTS = {
    "forbid_re": r"modlist_swap|modcheck\s+run|deploy_custom_mods\.py\b.*--apply|(^|[\s/;&|()])game\s+(UP|DOWN|DEPLOYING|LOADING)\b"
                 r"|stop_game|launch_game|load_game|execute_debug_action|--yes-i-know-this-is-live",
    "proof_max_s": 600,
    "plan_max_s": 500,
    "gate_plan_max_s": 180,  # relentless_live_round._plan_into: deploy_custom_mods.py --gate, inside a supervisor tick
    "site_max_s": 480,
    "health_max_s": 120,
    "repeat_unmeasured": 3,
    "infra_games": 3,       # INFRA on this many games for one build: a harness fault, held, never a strike
}
def live_rules(r):
    out = dict(DEFAULTS)
    out.update((r or {}).get("live") or {})
    return out


# ---------------------------------------------------------------- criterion and proof checks

sys.path.insert(0, HERE)
import model                                   # noqa: E402  the ledger's legacy cap and criterion line


# `$(wslpath -w <literal path>)`: the one expansion a gate can still read, for its output is that path's Windows spelling.
# LIVE_RUNS_FIX_MOSTLY_MEASURE_NOTHING: all 17 '$' refusals since 7c16acb1 were this idiom. The path holds no quote, space,
# `$`, backtick, glob, brace or shell operator and never starts with `-` (an option: wslpath prints nothing), and the
# expansion is a whole word, so no command name can be spliced from it (`$(wslpath -w x)game UP`). Its output differs
# from its text (`\\wsl.localhost\...`), so refused_proof gates both the text with the path in and with it gone.
# Quotes around it are left in place (a swallowed lone `"` would let unquoted() misread every quote after it).
WSLPATH = re.compile(r"(?:(?<![^\s=])|(?<=^\")|(?<=[\s=]\"))\$\(\s*wslpath\s+-w\s+([A-Za-z0-9_./][A-Za-z0-9_./+-]*)\s*\)"
                     r"(?=[\s;|&<>]|$|\"(?:[\s;|&<>]|$))")


def unquoted(text):
    """`text` with the inside of every single-quoted span dropped: bash expands nothing there (`'{"a":1,"b":2}'` is no
    brace expansion, `'$x'` no variable). A `'` inside double quotes or after a backslash opens nothing. An unclosed
    span keeps its text, so the gate still reads it. Pure."""
    out, i, dq = [], 0, False
    while i < len(text):
        c = text[i]
        if c == "\\" and i + 1 < len(text):
            out.append(text[i:i + 2])
            i += 2
            continue
        if c == '"':
            dq = not dq
        elif c == "'" and not dq:
            j = text.find("'", i + 1)
            if j >= 0:
                out.append("''")
                i = j + 1
                continue
        out.append(c)
        i += 1
    return "".join(out)


# a live proof that reads the owner's own ledger shard measures his act (a look, a keep), which no game can show
OWNER_LEDGER = re.compile(r"\bOWNER\.jsonl\b")


def refused_proof(lr, title, text, proof):
    """-> why this run may not happen on the live game, or None."""
    if OWNER_LEDGER.search(proof or ""):
        return ("owner act: the proof reads his ledger (OWNER.jsonl), not the running game, so every live round fails "
                "it until he acts (OPS_CHURN_DIAGNOSE_WATER_PPCC_FKGE); the game lane skips such a clause (owner_look) and "
                "holds the item on him once the rest PASS")
    gone = WSLPATH.sub(" ", proof or "")
    # unquoted() knows no comment or heredoc, either of which can end a quote on another line: such a proof is read raw
    scan = gone if ("\n" in gone or "<<" in gone) else unquoted(gone)
    m = re.search(r"\$|`|\\\n|\beval\b|\{[^}]*,[^}]*\}", scan)     # expansion: bash builds the command at run time
    if m:
        return "the proof text builds its command at run time (%r): a gate cannot read what bash will run" % m.group(0)
    m = next((m for m in (re.search(lr["forbid_re"], re.sub(r"[\'\"\\]", "", t))      # bash drops quotes: ap''ply is --apply
                          for t in (WSLPATH.sub(r"\1", proof or ""), gone)) if m), None)
    if m:
        return "the proof would change the running game (%r): a load or a mutation is not this tier" % m.group(0)
    return None


# ---------------------------------------------------------------- the one run


_FOLDER_SEEN = {}


def is_package(name, folder=None):
    """A `live-mods:` name that is a workshop packageId (7f.alienworlds), not a mod folder of ours: it holds a dot and no
    mod folder has that exact name (modlist_swap.is_mod_folder: the game's Mods folder, a repo mod, a folded source or a
    compose target). OPS_CHURN_DIAGNOSE_OLLOPOM_JLHV_AJHK: the composed folder RimMandrake.Biomes, named on 9 live_proofs
    files, read as packageId 'rimmandrake.biomes' "installed in neither the Steam workshop folder nor the game's Mods
    folder", so OLLOPOM_BEAUTY_VERIFY_DEPLOYED_NOT_SEEN's gate could never pass (8.1M weighted tokens restaging).
    `folder` is injectable for the selftest. Only a folder is cached: is_mod_folder answers False on an unreadable repo
    (SystemExit from mod_dirs) or a folder not yet deployed, and a cached False would refuse that folder all process."""
    if "." not in (name or ""):
        return False
    if folder is not None:
        return not folder(name)
    if name not in _FOLDER_SEEN:
        import mod_names     # the one resolver (LIVE_MODS_ENFORCE_ROLL_CALL_BEFORE_BOARDING); it caches no blind read
        if not mod_names.default_index().is_folder(name):
            return True
        _FOLDER_SEEN[name] = True
    return not _FOLDER_SEEN[name]
