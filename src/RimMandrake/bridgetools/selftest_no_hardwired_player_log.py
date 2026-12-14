"""selftest_no_hardwired_player_log.py - no script reads a Player.log path that is written into its own source.

Bridge code review 2026-12-13, family-hardwired-one-six-player-log: four proofs read
%USERPROFILE%\\AppData\\LocalLow\\...\\Player.log, where RimWorld 1.6 wrote its log. RimWorld 1.7 writes it under Logs\\
(or Logs.a for game a), and a named game writes it in its own folder (game_paths.PLAYER_LOG). On a machine with a stale
1.6 log the proofs read a file nothing writes and report a clean log; on a machine without one they crash before the
first sample. The one rule for the path is game_paths.PLAYER_LOG. Offline: reads source only.
"""
import ast
import os
import re
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
WIRED = re.compile(r"LocalLow[\\/]+Ludeon Studios[\\/]+RimWorld by Ludeon Studios[\\/]+Player\.log")

def divided_path_hits(text):
    """Find obsolete path components written as separate operands in a pathlib slash expression."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return set()

    def parts(node):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            return parts(node.left) + parts(node.right)
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return [node.value]
        return [""]

    return {node.lineno for node in ast.walk(tree)
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div) and WIRED.search("/".join(parts(node)))}


example = 'LOG = Path(profile) / "AppData" / "LocalLow" / "Ludeon Studios" / "RimWorld by Ludeon Studios" / "Player.log"'
bad = [] if divided_path_hits(example) == {1} else ["probe: a legacy path built from pathlib components must be detected"]
for d, _, files in os.walk(ROOT):
    for f in files:
        p = os.path.join(d, f)
        if not f.endswith(".py") or p == os.path.abspath(__file__):
            continue
        try:
            text = open(p, encoding="utf-8", errors="replace").read()
        except OSError as e:
            bad.append("%s: could not read (%s)" % (p, e))
            continue
        divided = divided_path_hits(text) if "Player.log" in text else set()
        for n, line in enumerate(text.splitlines(), 1):
            if n in divided or (WIRED.search(line) and not line.lstrip().startswith("#")):
                bad.append("%s:%d reads a Player.log path written in its source; use game_paths.PLAYER_LOG"
                           % (os.path.relpath(p, ROOT), n))
for b in bad:
    print("FAIL:", b)
print("selftest_no_hardwired_player_log: %s" % ("PASS" if not bad else "FAIL"))
sys.exit(1 if bad else 0)
