#!/usr/bin/env python3
"""live_wait_lint.py - a new or changed fixed wait, or a clock advance over the tick line, in live test code names what it is for.

Page: design/specs/2026-12-14-live-wait-lint/boundary.md. Review: design/RimMandrake/live_test_waste_review_2026-12-14.md.

    live_wait_lint.py check [--base REV]   exit 0 no new case; 1 a case (each with its REPAIR line); 3 could not look
    live_wait_lint.py list                 every unmarked case of the tree, standing ones included
    live_wait_lint.py baseline             rewrite the baseline from this tree (a gain is refused by `check`)

A fixed wait is a call of a function named `sleep`. A clock advance is a tick count handed to the clock (the page lists
the five shapes) that resolves to a number. A case is a fixed wait, or an advance over TICK_LINE, with no marker
(`# wait-for: <what>` / `# advance-for: <what>`) on its lines or the line above. An unmarked case in the baseline (same
file, kind and source text, up to its count) is standing: counted, not refused. The baseline may lose entries and never
gain one (read against `git merge-base HEAD origin/main`). RM_LIVE_WAIT_LINT_ROOT points the program at another tree.
"""
import argparse
import ast
import glob
import hashlib
import io
import json
import os
import re
import subprocess
import symtable
import sys
import tokenize
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import time_budget  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.environ.get("RM_LIVE_WAIT_LINT_ROOT") or os.path.abspath(os.path.join(HERE, "..", "..", ".."))
BASELINE = "src/RimMandrake/Utils/live_wait_lint_baseline.json"
# Danger: an advance longer than its claim needs lets the map's own events reach the subject and spoil the verdict.
# Evidence: scene_sun_by_height's 6,000-tick advance failed 1 run in 9 on the map's own heat (DirectSun, 2026-12-14);
# the herd dashes that scene_animals_dash waits 5,000 ticks for were seen within 2,500 (live_shade_spread.py). One game
# hour. The line only asks for a reason (boundary.md LIMITS).
TICK_LINE = 2500
LIVE_GLOBS = (
    "src/RimMandrake/Utils/scene.py",
    "src/RimMandrake/Utils/scene_*.py",
    "src/RimMandrake/Utils/range_*.py",
    "src/RimMandrake/Utils/sitting_step.py",
    "src/RimMandrake/Utils/conds_dsl.py",
    "src/RimMandrake/Utils/site_watch.py",
    "src/RimMandrake/Utils/validation_core.py",
    "src/RimMandrake/Utils/northstar_driver/*.py",
    "src/RimMandrake/*/live_*.py",
    "src/RimMandrake/*/*_live.py",
    "src/RimMandrake/*/*/*_live.py",
    "src/RimMandrake/*/live_probes/*.py",
    "src/RimMandrake/*/scenes/*.py",
    "src/RimMandrake/*/northstar/*.py",
    "src/RimMandrake/*/proof/*.py",
    "src/RimMandrake/*/*_range.py",
    "src/RimMandrake/*/*range_scenes.py",
    "src/RimMandrake/*/validation*.py",
    "src/RimMandrake/*/Tools/fw_scenes_*.py",
)
MARK = {"wait": "wait-for", "advance": "advance-for"}
MARK_RX = re.compile(r"#.*?\b(wait-for|advance-for):\s*(.*)")
WORD_RX = re.compile(r"[A-Za-z0-9][A-Za-z0-9'-]+")
ADVANCE_FN = re.compile(r"advance$|^ticks$|wait_ticks$|step(?:_game)?_ticks$")
# A bridge tool named in a call: its tick argument is a clock advance only when the tool plays the clock, or when the
# argument is a played wait (`waitTicks` of jawa/order_pawn and jawa/ordered_job). Any other tool's ticks are a length
# (a pen pin), not an advance.
TOOL_RX = re.compile(r"^(?:jawa|rimworld|rimbridge)/[A-Za-z_]+$")
CLOCK_TOOLS = frozenset(("rimworld/step_game_ticks", "jawa/step_game_ticks", "jawa/safe_advance", "jawa/run_until",
                         "jawa/scene_slice", "jawa/map_comp_timing"))
# A keyword whose name holds one of these is a bound or a length of something else, never the ticks played.
NOT_PLAYED = ("cap", "guard", "budget", "limit", "duration", "ago")
# Calls that build or write a record: their tick keywords are readings, not advances.
RECORD_FNS = frozenset(("dict", "update", "append", "extend", "setdefault", "format", "print", "note", "_note", "record",
                        "_record", "emit", "log"))
REPAIR = {
    "wait": "REPAIR: put `# wait-for: <what the wait is for>` at the end of the line (or the line above), or remove the "
            "wait: poll for the condition instead",
    "advance": "REPAIR: put `# advance-for: <what the claim reads in these ticks>` at the end of the line (or the line "
               "above), or shorten the advance to the least that decides the claim (a long advance is a risk, not a "
               "margin)",
}

FIRST = "first"   # the base held no baseline file at all: nothing to compare


class CouldNotLook(Exception):
    pass


def is_selftest(rel):
    b = os.path.basename(rel)
    return b.startswith("selftest") or b.startswith("test_")


def live_paths(root):
    out = set()
    for g in LIVE_GLOBS:
        for p in glob.glob(os.path.join(root, g)):
            rel = os.path.relpath(p, root).replace(os.sep, "/")
            if os.path.isfile(p) and not is_selftest(rel):
                out.add(rel)
    return sorted(out)


def _name(fn):
    if isinstance(fn, ast.Name):
        return fn.id
    if isinstance(fn, ast.Attribute):
        return fn.attr
    return None


def _local_reads(tree, text, rel, constants):
    """Find references where a local or enclosing binding shadows a module constant."""
    local = set()
    children = {}

    def walk(node, scope):
        if isinstance(node, ast.Name):
            if node.id in constants and node.id in scope.get_identifiers() and not scope.lookup(node.id).is_global():
                local.add(node)
            return
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            if scope not in children:
                children[scope] = {(t.get_lineno(), t.get_name()): t for t in scope.get_children()}
            name = "lambda" if isinstance(node, ast.Lambda) else node.name
            inner = children[scope].get((node.lineno, name), scope)
            # Defaults, decorators and bases are evaluated in the enclosing scope.
            body = {node.body} if isinstance(node, ast.Lambda) else set(node.body)
            for part in ast.iter_child_nodes(node):
                walk(part, inner if part in body else scope)
            return
        for part in ast.iter_child_nodes(node):
            walk(part, scope)

    walk(tree, symtable.symtable(text, rel, "exec"))
    return local


class Consts:
    """Names the module binds once, to a value that resolves to a number."""

    def __init__(self, tree, text, rel):
        seen = {}
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for tgt in node.targets:
                    self._bind(seen, tgt, node.value)
            elif isinstance(node, ast.AnnAssign) and node.value is not None:
                self._bind(seen, node.target, node.value)
        self.exprs = {k: v for k, v in seen.items() if v is not None}
        self.local_reads = _local_reads(tree, text, rel, self.exprs) if self.exprs else set()
        self.cache = {}

    @staticmethod
    def _bind(seen, tgt, value):
        if isinstance(tgt, ast.Name):
            seen[tgt.id] = value if tgt.id not in seen else None      # bound twice: not resolved
        elif isinstance(tgt, (ast.Tuple, ast.List)) and isinstance(value, (ast.Tuple, ast.List)) and len(tgt.elts) == len(value.elts):
            for t, v in zip(tgt.elts, value.elts):
                Consts._bind(seen, t, v)
        elif isinstance(tgt, (ast.Tuple, ast.List)):
            for t in tgt.elts:
                if isinstance(t, ast.Name):
                    seen[t.id] = None

    def value(self, node, depth=0):
        if depth > 20:
            return None
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.Name):
            if node in self.local_reads:
                return None
            if node.id not in self.cache:
                self.cache[node.id] = None
                e = self.exprs.get(node.id)
                self.cache[node.id] = self.value(e, depth + 1) if e is not None else None
            return self.cache[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            v = self.value(node.operand, depth + 1)
            return None if v is None else (-v if isinstance(node.op, ast.USub) else v)
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Div)):
            a, b = self.value(node.left, depth + 1), self.value(node.right, depth + 1)
            if a is None or b is None:
                return None
            try:
                return {ast.Add: a + b, ast.Sub: a - b, ast.Mult: a * b}.get(type(node.op)) if not isinstance(
                    node.op, (ast.FloorDiv, ast.Div)) else (a // b if isinstance(node.op, ast.FloorDiv) else a / b)
            except ZeroDivisionError:
                return None
        if isinstance(node, ast.Call) and _name(node.func) in ("int", "float") and len(node.args) == 1 and not node.keywords:
            return self.value(node.args[0], depth + 1)
        return None


def _tick_key(name):
    n = name.lower()
    return "tick" in n and not any(w in n for w in NOT_PLAYED)


def _tool(call):
    """-> the bridge tool that a call names in a string argument, or None."""
    for a in list(call.args[:2]) + [k.value for k in call.keywords if k.arg == "tool"]:
        if isinstance(a, ast.Constant) and isinstance(a.value, str) and TOOL_RX.match(a.value):
            return a.value
    return None


def _advance_sites(node, consts):
    """-> [(anchor node, ticks)] of one node's advances that resolve to a number."""
    out = []
    if isinstance(node, ast.Call):
        fname = _name(node.func)
        tool = _tool(node)
        for kw in ([] if fname in RECORD_FNS else node.keywords):
            if tool is not None and tool not in CLOCK_TOOLS and "wait" not in (kw.arg or "").lower():
                continue                        # another tool's ticks are a length (a pin); its waitTicks are played
            if kw.arg and (_tick_key(kw.arg) or (kw.arg == "until" and fname == "run")):
                v = consts.value(kw.value)
                if v is not None:
                    out.append((kw.value, v))
        pos = list(node.args)
        if fname and ADVANCE_FN.search(fname):
            args = pos
        elif pos and _name(pos[0]) and ADVANCE_FN.search(_name(pos[0])) and isinstance(pos[0], (ast.Name, ast.Attribute)):
            args = pos[1:]
        else:
            args = []
        for a in args:
            v = consts.value(a)
            if v is not None:
                out.append((a, v))
    elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        a = node.args
        pos = a.posonlyargs + a.args
        for arg, d in zip(pos[len(pos) - len(a.defaults):], a.defaults):
            if _tick_key(arg.arg):
                v = consts.value(d)
                if v is not None:
                    out.append((arg, v))
        for arg, d in zip(a.kwonlyargs, a.kw_defaults):
            if d is not None and _tick_key(arg.arg):
                v = consts.value(d)
                if v is not None:
                    out.append((arg, v))
    return out


def _comments(text):
    """-> {line: [(marker kind, reason, standalone)]} of every `wait-for:` / `advance-for:` comment."""
    out = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT:
                m = MARK_RX.match(tok.string)
                if m:
                    standalone = not tok.line[:tok.start[1]].strip()
                    out.setdefault(tok.start[0], []).append((m.group(1), m.group(2).strip(), standalone))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        pass
    return out


def _marked(comments, kind, first, last):
    for ln in range(first - 1, last + 1):
        for mk, why, standalone in comments.get(ln, ()):
            if ln == first - 1 and not standalone:
                continue
            if mk == MARK[kind] and len(WORD_RX.findall(why)) >= 2:
                return True
    return False


def _norm(src):
    return " ".join(src.split())


def file_cases(rel, text):
    """-> [case dict] of one live file: every fixed wait and every advance over TICK_LINE, marked or not."""
    try:
        tree = ast.parse(text, filename=rel)
        consts = Consts(tree, text, rel)
    except SyntaxError as e:
        raise CouldNotLook("%s does not parse (%s, line %s)" % (rel, e.msg, e.lineno))
    lines = text.splitlines()
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Call, ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if isinstance(node, ast.Call) and _name(node.func) == "sleep":
            found.append(("wait", node, node, None))
        for anchor, v in _advance_sites(node, consts):
            if v > TICK_LINE:
                found.append(("advance", node, anchor, int(v) if float(v).is_integer() else v))
    comments = _comments(text) if found else {}
    out = []
    for kind, node, anchor, ticks in found:
        first = getattr(node, "lineno", 1)
        last = getattr(node, "end_lineno", first) or first
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            first = last = getattr(anchor, "lineno", first)
        src = "\n".join(lines[first - 1:last])
        out.append({"file": rel, "kind": kind, "line": first, "ticks": ticks, "text": _norm(src),
                    "sha": hashlib.sha1(_norm(src).encode()).hexdigest()[:16],
                    "marked": _marked(comments, kind, first, last)})
    out.sort(key=lambda c: (c["line"], c["kind"]))
    return out


def survey(root):
    cases = []
    for rel in live_paths(root):
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError) as e:
            raise CouldNotLook("%s cannot be read (%s)" % (rel, e))
        cases += file_cases(rel, text)
    return cases


def key(c):
    return (c["file"], c["kind"], c["sha"])


def read_baseline_text(text, where):
    try:
        rows = json.loads(text)["standing"]
        return Counter({(r["file"], r["kind"], r["sha"]): int(r["count"]) for r in rows})
    except (ValueError, KeyError, TypeError) as e:
        raise CouldNotLook("the baseline %s cannot be read (%s: %s)" % (where, type(e).__name__, e))


def read_baseline(root):
    try:
        with open(os.path.join(root, BASELINE), encoding="utf-8") as fh:
            return read_baseline_text(fh.read(), BASELINE)
    except (OSError, UnicodeDecodeError) as e:
        raise CouldNotLook("the baseline %s cannot be read (%s)" % (BASELINE, e))


def base_baseline(root, base):
    """-> (Counter or None or FIRST, note)."""
    def git(*args):
        try:
            return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, timeout=time_budget.CALL_S)
        except subprocess.TimeoutExpired:
            return subprocess.CompletedProcess(args, 124, "", "git timed out after %s s" % time_budget.CALL_S)
    if base is None:
        r = git("merge-base", "HEAD", "origin/main")
        if r.returncode:
            return None, "no merge-base with origin/main (%s)" % (r.stderr.strip() or "exit %d" % r.returncode)
        base = r.stdout.strip()
    r = git("cat-file", "-e", "%s^{commit}" % base)
    if r.returncode:
        return None, "the base %s is not a commit here" % base
    r = git("show", "%s:%s" % (base, BASELINE))
    if r.returncode:
        if "does not exist" in r.stderr or "exists on disk, but not in" in r.stderr:
            return FIRST, "the base %s holds no baseline (its first landing)" % base[:10]
        return None, "git show of the base baseline failed (%s)" % r.stderr.strip()
    try:
        return read_baseline_text(r.stdout, "at %s" % base[:10]), "base %s" % base[:10]
    except CouldNotLook as e:
        return None, str(e)


def cmd_check(root, base):
    standing = read_baseline(root)
    cases = survey(root)
    left = Counter(standing)
    bad = held = marked = 0
    for c in cases:
        if c["marked"]:
            marked += 1
            continue
        k = key(c)
        if left[k] > 0:
            left[k] -= 1
            held += 1
            continue
        what = "WAIT" if c["kind"] == "wait" else "ADVANCE"
        extra = "" if c["ticks"] is None else " %s ticks (line %d)" % (c["ticks"], TICK_LINE)
        print("FAIL: UNMARKED %s %s:%d%s: %s" % (what, c["file"], c["line"], extra, c["text"][:160]))  # cut-ok: one line a person reads; the file and line name the whole call
        print("  " + REPAIR[c["kind"]])
        bad += 1
    before, note = base_baseline(root, base)
    if before is None:
        print("baseline growth: COULD NOT LOOK (%s); the rest of the check decided" % note)
    elif before is FIRST:
        print("baseline growth: not compared, %s" % note)
    else:
        gained = sorted(k for k in standing if standing[k] > before.get(k, 0))
        for f, kind, sha in gained:
            print("FAIL: the baseline gained %s %s %s (against %s): a case may leave the baseline, never join it; %s"
                  % (f, kind, sha, note, REPAIR[kind]))
        bad += len(gained)
        if not gained:
            print("baseline growth: none (%d standing against %d at %s)" % (sum(standing.values()), sum(before.values()), note))
    print("live_wait_lint: %d cases in %d live files (tick line %d); marked %d; standing %d (counted: `live_wait_lint.py "
          "list`); new %d" % (len(cases), len({c['file'] for c in cases}), TICK_LINE, marked, held, bad))
    print("FAIL live_wait_lint: %d case(s)" % bad if bad else "PASS live_wait_lint")
    return 1 if bad else 0


def cmd_list(root):
    cases = survey(root)
    n = 0
    for c in cases:
        if not c["marked"]:
            n += 1
            extra = "" if c["ticks"] is None else " %s ticks" % c["ticks"]
            print("UNMARKED %s %s:%d%s: %s" % (c["kind"].upper(), c["file"], c["line"], extra, c["text"][:160]))  # cut-ok: one line a person reads; the file and line name the whole call
    print("%d unmarked case(s) of %d" % (n, len(cases)))
    return 0


def cmd_baseline(root):
    counts = Counter(key(c) for c in survey(root) if not c["marked"])
    data = {
        "_doc": "Standing unmarked cases of live_wait_lint.py: fixed waits, and clock advances over the tick line, in live "
                "test code with no `wait-for:` / `advance-for:` reason, as of 2026-12-14. Written only by "
                "`live_wait_lint.py baseline`; `check` refuses an entry or a count the base did not hold. sha = sha1 of the "
                "call's source text, whitespace collapsed. Page: design/specs/2026-12-14-live-wait-lint/boundary.md.",
        "standing": [{"file": f, "kind": k, "sha": s, "count": n} for (f, k, s), n in sorted(counts.items())],
    }
    path = os.path.join(root, BASELINE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
        fh.write("\n")
    print("baseline: %d standing case(s) in %d entries written to %s" % (sum(counts.values()), len(counts), BASELINE))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--base", default=None, help="the commit whose baseline this one may not exceed")
    sub.add_parser("list")
    sub.add_parser("baseline")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "check":
            return cmd_check(TOP, a.base)
        if a.cmd == "list":
            return cmd_list(TOP)
        return cmd_baseline(TOP)
    except CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e)
        return 3


if __name__ == "__main__":
    sys.exit(main())
