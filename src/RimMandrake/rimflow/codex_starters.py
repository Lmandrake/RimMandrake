#!/usr/bin/env python3
"""codex_starters.py: the census of every start of Codex work in the pipeline's code, red for a start that no path into
it asks Codex's leave line. Deterministic Python: no model, no tokens.

Page: design/specs/2026-11-27-codex-lane/boundary.md ## Running Codex jobs stop at the line, and every starter of Codex
work asks the line (promise: every codex start asks the line). Item
RIMMANDRAKE_FREEZE_RUNNING_CODEX_JOBS_AT_LINE_EVERY_STARTER_ASKS. Case (2026-12-12): fresh reads, a hand thaw loop and a
job's own subagents started Codex work after the line, and none asked (design/RimMandrake/codex_week_spent_2026-12-12.md).

Words:
  a start    a function whose own code starts Codex work: an argv of `codex exec`, a call of Dispatch's Codex door
             (`.ask`, `.agent` on what `dispatch_door.load()` returned), an argv of `codex_image.py`, or a thaw of a unit
             (an argv, tuple or first argument "thaw").
  asks       a function asks the line when `account_plan.meter_answer` or `agent_runner.quota_gate` is reachable from it
             in the call graph of work_starters.Graph (codex_advice.advice and codex_advice.gate reach the first).
  covered    a start is covered when it asks the line itself, or when it has callers and every caller is covered (each
             path into it from the code passes a function that asks).

The census is red for a start that is not covered and that EXCUSED does not name, and for an EXCUSED entry that makes no
start now. What it does not see (as work_starters): a reader called through a value the graph cannot name; an ask that is
on the path but does not refuse the start; a start of a form not named above; a start outside rimflow/ and Utils/ (a hand
script, another repo's program).

    python3 src/RimMandrake/rimflow/codex_starters.py census     exit 0 none, 1 faults (each named), 2 could not look
    python3 src/RimMandrake/rimflow/codex_starters.py starts     every start and whether it is covered
"""
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import work_starters as WS  # noqa: E402

SRC = WS.SRC
READERS = ("account_plan.meter_answer", "agent_runner.quota_gate")
DOOR_SPEND = ("ask", "agent")
HINTS = ("codex", "thaw", "dispatch_door", "CODEX_IMAGE")

# "<file>::<function>" -> why the start spends no Codex, or why no program decides it
_IMAGE = ("it draws a picture through codex_image.py; picture calls do not show on Codex's weekly meter (about 1 Mw of "
          "381 on 2026-12-11 to 12, UNMEASURED: design/RimMandrake/codex_week_spent_2026-12-12.md section 1), and Codex "
          "makes all graphics by the user's reservation of 2026-12-07; the art pipeline's own schedule paces it")
EXCUSED = {
    "rimflow/fresh_read_beside.py::read_with_codex": "its `codex exec fork --help` reads the help text: no model call; "
                                                     "its reads go through codex_call, which asks",
    "rimflow/role_models.py::copies": "it reads source text for a (\"codex\", \"exec\") argv to name a missing -m: a pattern "
                                      "it compares against, no argv it runs",
    "Utils/art/diagonal_front_back.py::draw": _IMAGE,
    "Utils/art/facing_regen.py::gen": _IMAGE,
    "Utils/mockups/messy_conduit/round5_art_jobs.py::run": "a person's one-off script of one mockup round; " + _IMAGE,
    "Utils/mockups/messy_conduit/round6_art_jobs.py::run": "a person's one-off script of one mockup round; " + _IMAGE,
}


def _name(f):
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""


def _codex_marker(e):
    """An argv element that names the Codex program: "codex", ".../codex", or a call such as str(D.find_codex(...))."""
    if isinstance(e, ast.Constant) and isinstance(e.value, str):
        return e.value == "codex" or e.value.endswith("/codex")
    return isinstance(e, ast.Call) and any(isinstance(x, ast.Call) and "codex" in _name(x.func).lower()
                                           for x in ast.walk(e))


def _image_names(nodes):
    """-> the module names bound to the image program (an expression naming CODEX_IMAGE or "codex_image.py")."""
    out = set()
    for n in nodes:
        if isinstance(n, ast.Assign) and any(_image_marker(x, ()) for x in ast.walk(n.value)):
            out |= {t.id for t in n.targets if isinstance(t, ast.Name)}
    return out


def _image_marker(e, names):
    if isinstance(e, ast.Constant) and isinstance(e.value, str):
        return e.value.endswith("codex_image.py")
    if isinstance(e, ast.Attribute):
        return e.attr == "CODEX_IMAGE" or e.attr in names
    return isinstance(e, ast.Name) and e.id in names


def _door_load(e):
    return (isinstance(e, ast.Call) and isinstance(e.func, ast.Attribute) and e.func.attr == "load"
            and _name(e.func.value) == "dispatch_door")


def _door_names(nodes):
    """-> the names bound to `dispatch_door.load(...)` among `nodes`."""
    out = set()
    for n in nodes:
        if isinstance(n, ast.Assign) and _door_load(n.value):
            out |= {t.id for t in n.targets if isinstance(t, ast.Name)}
    return out


def starts(g, rel):
    """-> [(qualified function, line, what)] of each Codex start in the file `rel`."""
    text = g.text(rel)
    if text is None or not any(h in text for h in HINTS):
        return []
    m = g.mod(rel)
    if m is None:
        return []
    top = list(WS.own_nodes(m.tree))       # the module's own statements, at any depth outside its functions
    module_doors = _door_names(top)
    images = _image_names(top)
    out = []
    for q, node in m.funcs.items():
        nodes = list(WS.own_nodes(node))
        doors = module_doors | _door_names(nodes)
        for n in nodes:
            what = None
            if isinstance(n, (ast.List, ast.Tuple)):
                strs = WS._strs(n)
                if "exec" in strs and any(_codex_marker(e) for e in n.elts):
                    what = "codex exec"
                elif any(_image_marker(x, images) for e in n.elts for x in ast.walk(e)):
                    what = "codex_image.py"
                elif "thaw" in strs:
                    what = "thaw"
            elif isinstance(n, ast.Call) and n.args and isinstance(n.args[0], ast.Constant) and n.args[0].value == "thaw":
                what = "thaw"
            elif isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load) and n.attr in DOOR_SPEND \
                    and (_door_load(n.value) or isinstance(n.value, ast.Name) and n.value.id in doors):
                what = "door .%s" % n.attr
            if what:
                out.append((q, n.lineno, what))
    return out


class Census(object):
    """The coverage of starts on one Graph."""

    def __init__(self, g):
        self.g = g
        self.readers = set()
        for r in READERS:
            hit = g.func(r, "rimflow/x.py") or g.func(r, "Utils/x.py")
            if hit is None:
                raise WS.Unreadable("the reader %s cannot be found under %s" % (r, g.root))
            self.readers.add(hit)
        self._asks, self._covered, self._callers = {}, {}, {}

    def asks(self, k):
        if k not in self._asks:
            self._asks[k] = bool(self.g.reach([k]) & self.readers)
        return self._asks[k]

    def callers(self, k):
        """-> the functions of the tree with an edge to k (found among the files whose text names k's function)."""
        if k not in self._callers:
            simple = k[1].rsplit(".", 1)[-1]
            out = set()
            for rel in sorted(self.g.paths):
                text = self.g.text(rel)
                if text is None or simple not in text:
                    continue
                m = self.g.mod(rel)
                if m is None:
                    continue
                for q in m.funcs:
                    if (rel, q) != k and k in self.g.edges(rel, q):
                        out.add((rel, q))
            self._callers[k] = out
        return self._callers[k]

    def covered(self, k, stack=()):
        if k in self._covered:
            return self._covered[k]
        if k in stack:
            return False        # a cycle with no ask on it is no ask
        ok = self.asks(k)
        if not ok:
            up = self.callers(k)
            ok = bool(up) and all(self.covered(c, stack + (k,)) for c in up)
        self._covered[k] = ok
        return ok


def census(root=SRC, excused=None, graph=None):
    """-> [one line per fault]. Raises WS.Unreadable when the tree or a reader cannot be read."""
    excused = EXCUSED if excused is None else excused
    if not os.path.isdir(os.path.join(root, "rimflow")):
        raise WS.Unreadable("no rimflow/ under %s" % root)
    g = graph or WS.Graph(root)
    c = Census(g)
    bad, seen = [], set()
    for rel in sorted(g.paths):
        for q, line, what in starts(g, rel):
            key = "%s::%s" % (rel, q)
            if key in excused:
                seen.add(key)
                continue
            if not c.covered((rel, q)):
                bad.append("%s:%d %s() starts Codex work (%s) and a path into it does not ask the line: ask "
                           "codex_advice.gate (or account_plan.meter_answer) on that path, or name it in EXCUSED with "
                           "its reason" % (rel, line, q, what))
    for key in sorted(set(excused) - seen):
        bad.append("EXCUSED names %s, which starts no Codex work now: delete the entry (a stale entry would excuse a "
                   "new start there)" % key)
    return bad


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    verb = argv[0] if argv else "census"
    try:
        if verb == "census":
            bad = census()
            for line in bad:
                print("FAULT " + line)
            print("%d fault(s)" % len(bad) if bad else "none: every start of Codex work asks the line")
            return 1 if bad else 0
        if verb == "starts":
            g = WS.Graph(SRC)
            c = Census(g)
            for rel in sorted(g.paths):
                for q, line, what in starts(g, rel):
                    key = "%s::%s" % (rel, q)
                    state = "excused" if key in EXCUSED else "asks" if c.asks((rel, q)) else \
                        "covered by its callers" if c.covered((rel, q)) else "NOT COVERED"
                    print("%s:%d %s() %s: %s" % (rel, line, q, what, state))
            return 0
    except WS.Unreadable as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    print("usage: codex_starters.py census|starts", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
