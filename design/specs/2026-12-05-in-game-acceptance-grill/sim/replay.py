#!/usr/bin/env python3
"""Part 1, the replay: for each commit that touched src/RimMandrake/Ignition, ask the REAL change relation
(src/RimMandrake/rimflow/rerun_relation.py, which build_match.py and maturation.ingame_to_run call) which Stage 6 checks
that commit sends back, and why. Standard library only, plus the repository's own modules; it reads git history and
writes nothing in the repository unless --out is given.

  python3 design/specs/2026-12-05-in-game-acceptance-grill/sim/replay.py [--since 2026-12-03] [--out FILE.json]

The relation is read at each commit as it stood then: the test table and exercises.json at that commit (from git), the
check's last row on the commit's parent. The code that relates is the code of today (the present keying).

Keyings (each a function (ctx, old, new) -> {check: why}):
  present     rerun_relation.Relation + _relate, exactly as relate() runs it, with the declarations of that commit.
  exit_gate   build_match.compare on top of present: a row whose deployed mod hash is unchanged counts whatever the
              relation says (the Stage 6 exit's gate). The hash changes when the commit changes a file that
              deploy_custom_mods.shippable() ships.
  a_members   each check declares the C# members that its scene names (declaration_check.Evidence.wanted at that
              commit), as `F.cs::member,...` parts, plus its Python reads; then the same relation.
  b_kernel    present, but a check sent back only by C# under Source/Kernel goes back only when the same commit changed
              a kernel test (Source/SelfTest) that names a changed member: the offline kernel test of that member changed
              its result (a test-first commit). A record-only PROXY: no kernel test is run here.
  c_batch     no check goes back before the last fix of a batch: a batch is the commits between two live runs
              (scene_runs.jsonl); at its last commit the present relation from the batch's first parent, else nothing.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
RIMFLOW = os.path.join(REPO, "src", "RimMandrake", "rimflow")
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for p in (RIMFLOW, UTILS):
    if p not in sys.path:
        sys.path.insert(0, p)

import rerun_relation as RR  # noqa: E402

TT = "design/concepts/%s/version/test_table.json"
DECL = "design/concepts/%s/version/exercises.json"


def _scratch():
    try:
        out = subprocess.run([sys.executable, os.path.expanduser("~/dev/Lodestar/bin/lib/agent_storage.py")],
                             capture_output=True, text=True, timeout=60).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        out = ""
    if not out:
        raise SystemExit("agent_storage.py printed no root: set the agent storage root")
    d = os.path.join(out, "scratch", "ingame_grill")
    os.makedirs(d, exist_ok=True)
    return d


class Context:
    """Git reads of one repository, cached; every answer is read at a commit."""

    def __init__(self, root, mod):
        self.root, self.mod = root, mod
        self.git = RR.Git(root)
        self._tests, self._decl, self._diff, self._par = {}, {}, {}, {}
        self._tmp = None
        import maturation as M
        self.M = M

    def rev(self, sha):
        r = self.git.rev(sha)
        if not r:
            raise ValueError("git cannot resolve %s" % sha)
        return r

    def parent(self, sha):
        s = self.rev(sha)
        if s not in self._par:
            self._par[s] = self.rev(s + "^")
        return self._par[s]

    def tests_at(self, sha):
        s = self.rev(sha)
        if s not in self._tests:
            raw = self.git.show(s, TT % self.mod)
            tt = json.loads(raw) if raw else {}
            self._tests[s] = dict(self.M.ingame_tests(tt))
        return self._tests[s]

    def decl_at(self, sha):
        """read_declarations' answer for exercises.json at the commit (the real parser, on a copy of the blob)."""
        s = self.rev(sha)
        if s not in self._decl:
            raw = self.git.show(s, DECL % self.mod)
            if raw is None:
                self._decl[s] = ({}, {}, "")
            else:
                if self._tmp is None:
                    self._tmp = _scratch()
                p = os.path.join(self._tmp, "exercises_%s.json" % s[:12])
                with open(p, "w", encoding="utf-8") as f:
                    f.write(raw)
                self._decl[s] = RR.read_declarations(p)
        return self._decl[s]

    def changed(self, old, new):
        k = (self.rev(old), self.rev(new))
        if k not in self._diff:
            self._diff[k] = set(self.git.changed(k[0], k[1], ["."]) or [])
        return self._diff[k]

    def table_at(self, sha):
        """Every test of the table at the commit (stage 6 and the rest), {id: spec}."""
        raw = self.git.show(self.rev(sha), TT % self.mod)
        t = (json.loads(raw) if raw else {}).get("tests") or {}
        return t if isinstance(t, dict) else {x.get("id"): x for x in t}

    def scenarios_of(self, sha, checks):
        """The dense scenarios that hold the checks (the test table's `scenario`; a check with none is its own)."""
        tests = self.table_at(sha)
        return {(tests.get(t) or {}).get("scenario") or t for t in checks}

    def relation(self, new, tests=None, decl=None):
        rel = RR.Relation(self.root, self.mod, tests if tests is not None else self.tests_at(new), new=self.rev(new))
        rel.declare(decl if decl is not None else self.decl_at(new))
        return rel


def _sent_back(out):
    return {t: "%s: %s" % ("no readable relation" if r["state"] == "unreadable" else "touched", r["why"])
            for t, r in out["rows"].items() if r["state"] in ("touched", "unreadable")}


def relate_rows(ctx, new, rows, tests=None, decl=None):
    """The real _relate on rows {check: {mod_sha}} at commit `new`."""
    rel = ctx.relation(new, tests, decl)
    return RR._relate(rel, rel.tests, {t: r for t, r in rows.items() if t in rel.tests})


def present(ctx, old, new):
    tests = ctx.tests_at(new)
    return _sent_back(relate_rows(ctx, new, {t: {"mod_sha": ctx.rev(old)} for t in tests}))


def stage_to_run(ctx, key, old, new, not_pass):
    """The stage's rule (maturation.ingame_to_run): a check runs when the keying sends it back or its last row is not a
    PASS (`not_pass`, read from the visit's rows)."""
    got = dict(key(ctx, old, new))
    got.update({t: "its last row is not a PASS" for t in not_pass if t not in got})
    return got


def keyed_from_rows(ctx, key, rows, new):
    """A keying asked from rows on several commits: the union over each distinct commit of its rows."""
    by = {}
    for t, r in rows.items():
        by.setdefault(r["mod_sha"], set()).add(t)
    out = {}
    for sha, ts in by.items():
        got = key(ctx, sha, new)
        out.update({t: w for t, w in got.items() if t in ts or t not in rows})
    return out


def carried_visit_rows(ctx, n):
    """{check: {mod_sha}}: each check's last row of visit n (rows.jsonl, in file order)."""
    p = os.path.join(ctx.root, "design/concepts/%s/version/in_game/visit_%d/rows.jsonl" % (ctx.mod, n))
    out = {}
    with open(p, encoding="utf-8") as f:
        for ln in f:
            if ln.strip():
                r = json.loads(ln)
                out[r["test"]] = {"mod_sha": r["mod_sha"]}
    return out


# ---- the exit gate --------------------------------------------------------------------------------------------------

def shipped_changed(ctx, old, new):
    import deploy_custom_mods as D
    pre = "src/RimMandrake/%s/" % ctx.mod
    return sorted(f for f in ctx.changed(old, new) if f.startswith(pre) and D.shippable(f[len(pre):].replace("/", os.sep)))


def exit_gate(ctx, old, new):
    """build_match.compare with a stand-in walk: same game build and list; the mod hash differs iff a shipped file
    changed."""
    import build_match as BM
    tests = ctx.tests_at(new)
    rel = relate_rows(ctx, new, {t: {"mod_sha": ctx.rev(old)} for t in tests})
    mods = ["ludeon.rimworld", "mandrake.rm.%s" % ctx.mod.lower()]
    hash_new = "new" if shipped_changed(ctx, old, new) else "old"
    walk = {"mod_hash": hash_new, "game_build": "1.6.4871 rev590", "active_mods": mods}
    rows = {t: {"mod_hash": "old", "game_build": "1.6.4871 rev590", "active_mods": mods, "tier": s.get("tier") or "T",
                "mod_sha": ctx.rev(old)} for t, s in tests.items()}
    res = BM.compare(list(tests.items()), rows, walk, lambda tier: (mods, ""), relation=rel)
    return {t: res["rows"][t]["why"] for t in res["rerun"]}


# ---- keying (a): each check declares the C# members its scene names --------------------------------------------------

def member_decl(ctx, new):
    """-> {check: spec} where each check's exercises are the C# members that its scene names at `new`
    (declaration_check.Evidence.wanted), as parts `F.cs::name,...`, and its reads are its own reads with no C# path
    (no `Source/`); exercises.json is not read. The same specs stand at the old commit (Relation's old_tests), so only
    the code's change relates, never the change of the declaration itself."""
    import declaration_check as DC
    tests = ctx.tests_at(new)
    rel = ctx.relation(new)
    ev = DC.Evidence(rel)
    out = {}
    for t, spec in tests.items():
        by_file = {}
        try:
            got = ev.wanted(t, rel.new)
        except Exception:     # noqa: BLE001  could not look: the check declares its whole mod (the safe side)
            got = None
        for _kind, _name, _sym, units in got or ():
            for f, key in units:
                by_file.setdefault(f, set()).add(key.split("/")[-1].split("(")[0])
        ex = ["*"] if got is None else (["%s%s%s" % (f, RR.PART, ",".join(sorted(n for n in names if n)))
                                         for f, names in sorted(by_file.items()) if any(names)] or ["none"])
        reads = [r for r in RR._aslist(spec.get("reads")) if "/Source/" not in r and not r.endswith(".cs")]
        out[t] = dict(spec, exercises=ex, reads=reads)
    return out


def a_members(ctx, old, new):
    tests = member_decl(ctx, new)
    o = ctx.rev(old)
    rel = RR.Relation(ctx.root, ctx.mod, tests, new=ctx.rev(new), old_tests={o: tests})
    rel.declare(({}, {}, "off: keying (a) declares from the scene itself"))
    return _sent_back(RR._relate(rel, rel.tests, {t: {"mod_sha": o} for t in tests}))


# ---- keying (b): a kernel change goes back only when its kernel test changed --------------------------------------------

KERNEL = "src/RimMandrake/%s/Source/Kernel/"
SELFTEST = "src/RimMandrake/%s/Source/SelfTest/"


def _changed_members(ctx, old, new, f):
    a = RR.cs_units(ctx.git.show(ctx.rev(old), f) or "")
    b = RR.cs_units(ctx.git.show(ctx.rev(new), f) or "")
    names = set()
    for k in RR.cs_changed(a, b):
        u = b.get(k) or a.get(k)
        if u is not None and getattr(u, "name", None):
            names.add(u.name)
    return names


def b_kernel(ctx, old, new):
    base = present(ctx, old, new)
    ch = ctx.changed(old, new)
    kern = sorted(f for f in ch if f.startswith(KERNEL % ctx.mod) and f.endswith(".cs"))
    tests_changed = [f for f in ch if f.startswith(SELFTEST % ctx.mod) and f.endswith(".cs")]
    if not kern:
        return base
    diff = ctx.git._git("diff", ctx.rev(old), ctx.rev(new), "--", *tests_changed) if tests_changed else b""
    diff_text = (diff or b"").decode("utf-8", "replace")
    tested = set()
    for f in kern:
        for n in _changed_members(ctx, old, new, f):
            if len(n) >= 4 and re.search(r"\b%s\b" % re.escape(n), diff_text):
                tested.add(f)
                break
    out = {}
    for t, why in base.items():
        files = set(_files_of(why, ch))
        if files and all(f.startswith(KERNEL % ctx.mod) for f in files) and not (files & tested):
            continue        # only untested kernel members touched it: an offline kernel result did not change
        out[t] = why
    return out


def _files_of(why, changed):
    return [f for f in changed if f in why]


# ---- the commits ------------------------------------------------------------------------------------------------------

def commits(ctx, since, path):
    out = ctx.git._git("log", "--reverse", "--format=%H%x09%cI%x09%s", "--since=%s" % since, "--", path)
    rows = []
    for ln in (out or b"").decode("utf-8", "replace").splitlines():
        h, t, s = ln.split("\t", 2)
        rows.append({"sha": h, "time": t, "subject": s})
    return rows


def live_run_times(ctx):
    """The start times (UTC) of every recorded live run of the mod (scene_runs.jsonl)."""
    p = os.path.join(ctx.root, "design/concepts/%s/version/scene_runs.jsonl" % ctx.mod)
    out = []
    with open(p, encoding="utf-8") as f:
        for ln in f:
            if ln.strip():
                r = json.loads(ln)
                t = r.get("at") or r.get("started") or r.get("time")
                if t:
                    out.append(_utc(t))
    return sorted(out)


def _utc(t):
    d = datetime.fromisoformat(t.replace("Z", "+00:00"))
    return d.astimezone(timezone.utc) if d.tzinfo else d.replace(tzinfo=timezone.utc)


def batches(ctx, cs):
    """Split the commits at each live run: a batch is the commits between two consecutive live runs."""
    runs = live_run_times(ctx)
    out, cur, last_bucket = [], [], None
    for c in cs:
        b = sum(1 for r in runs if r <= _utc(c["time"]))
        if cur and b != last_bucket:
            out.append(cur)
            cur = []
        cur.append(c)
        last_bucket = b
    if cur:
        out.append(cur)
    return out


def what_changed(ctx, c):
    ch = ctx.changed(c["sha"] + "^", c["sha"])
    pre = "src/RimMandrake/%s/" % ctx.mod
    groups = {}
    for f in ch:
        if f.startswith(pre):
            rest = f[len(pre):]
            g = rest.split("/")[0] if "/" in rest else rest
            if rest.startswith("Source/"):
                g = "/".join(rest.split("/")[:2]) if rest.count("/") >= 2 else "Source"
            groups[g] = groups.get(g, 0) + 1
        elif "/test_table.json" in f or "/exercises.json" in f:
            groups[os.path.basename(f)] = groups.get(os.path.basename(f), 0) + 1
    return ", ".join("%s(%d)" % (g, n) for g, n in sorted(groups.items()))


KEYINGS = {"present": present, "exit_gate": exit_gate, "a_members": a_members, "b_kernel": b_kernel}


def replay(ctx, cs, keyings=("present", "exit_gate", "a_members", "b_kernel"), log=None):
    rows = []
    for c in cs:
        old = ctx.parent(c["sha"])
        r = {"sha": c["sha"][:10], "time": c["time"], "subject": c["subject"][:120], "what": what_changed(ctx, c),
             "n_tests": len(ctx.tests_at(c["sha"]))}
        for k in keyings:
            try:
                got = KEYINGS[k](ctx, old, c["sha"])
                r[k] = {"n": len(got), "checks": sorted(got), "why": {t: w[:300] for t, w in sorted(got.items())}}
            except Exception as e:      # noqa: BLE001  a keying that could not read this commit: COULD NOT LOOK
                r[k] = {"n": None, "checks": [], "why": {}, "could_not_look": "%s: %s" % (type(e).__name__, e)}
        rows.append(r)
        if log:
            log("%s %s %s" % (c["sha"][:10], c["time"][5:16], " ".join("%s=%s" % (k, r[k]["n"]) for k in keyings)))
        RR.forget()
    # keying (c): batch
    for b in batches(ctx, cs):
        first, last = b[0], b[-1]
        got = present(ctx, ctx.parent(first["sha"]), last["sha"])
        for c in b:
            r = next(x for x in rows if x["sha"] == c["sha"][:10])
            r["c_batch"] = ({"n": len(got), "checks": sorted(got), "batch": "%s..%s" % (first["sha"][:8], last["sha"][:8]),
                             "why": {t: w[:300] for t, w in sorted(got.items())}} if c is last else
                            {"n": 0, "checks": [], "batch": "%s..%s" % (first["sha"][:8], last["sha"][:8]), "why": {}})
        RR.forget()
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--since", default="2026-12-03T00:00:00-08:00")
    ap.add_argument("--mod", default="Ignition")
    ap.add_argument("--out")
    ap.add_argument("--only", help="comma list of keyings")
    a = ap.parse_args(argv)
    ctx = Context(REPO, a.mod)
    cs = commits(ctx, a.since, "src/RimMandrake/%s" % a.mod)
    ks = tuple(a.only.split(",")) if a.only else ("present", "exit_gate", "a_members", "b_kernel")
    rows = replay(ctx, cs, ks, log=lambda s: print(s, flush=True))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=1)
        print("wrote %s (%d commits)" % (a.out, len(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
