#!/usr/bin/env python3
"""selftest_xart_faces_redraw.py — the promises of design/specs/2026-12-05-owed-facing-redraw/boundary.md.

The owed-facing path of xart_drive.py after a judge refused part of a set (item CREATURE_FACINGS_REDRAW_ONE_PICTURE_ZOO,
2026-12-05): a later version redraws only the refused facings and keeps the accepted ones; each refused facing is filed
with its own fix from the newest verdict; a facing can be made without a draw (a mirror, a render as drawn) and judged
like a render. Each test builds a fake artpipe queue, a fake repo and a fake verdict in a temp dir; no live state.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import xart_drive as X  # noqa: E402

FAILS = []
KIND = "RM_Fake"
TEX = "Things/Pawn/Animal/RM_Fake/RM_Fake"
MOD = "RimMandrake/FakeMod"


def check(cond, msg, detail=""):
    print(("PASS " if cond else "FAIL ") + msg + ("" if cond else f"  [{str(detail)[:300]}]"))
    if not cond:
        FAILS.append(msg)


def _png(p: Path, box=(10, 20, 40, 60)):
    from PIL import Image
    p.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    im.paste((200, 100, 50, 255), box)
    im.save(p)
    return p


class Env:
    """A temp repo, queue, data dir and delegated dir, patched into X for the life of the block."""

    def __enter__(self):
        self.td = Path(tempfile.mkdtemp())
        self.repo, self.q, self.data = self.td / "repo", self.td / "q", self.td / "data"
        for d in ("done", "failed", "active", "pending", "_artsrc"):
            (self.q / d).mkdir(parents=True)
        self.data.mkdir()
        self.tex_dir = self.repo / "src" / MOD / "Textures" / Path(TEX).parent
        self.master = _png(self.repo / "src" / MOD / "Textures" / f"{TEX}.png")
        self.keep = {n: getattr(X, n) for n in ("REPO", "DELEGATED", "data", "artpipe", "face_master", "base_spec")}
        X.REPO, X.DELEGATED = self.repo, self.repo / "infrastructure/state/delegated"
        X.data = lambda: self.data
        X.artpipe = lambda: self.q
        X.face_master = lambda kind, out: (MOD, TEX, self.master)
        X.base_spec = lambda kind: {"label": "fake", "description": "A fake.", "departures": ["broad shoulders"],
                                    "size": {"drawSize": [1.5, 1.5]}}
        X.FACE_KINDS[KIND] = ("east", ["south", "north"])
        self.L = types.ModuleType("artledger")
        self.L.store_put_file = lambda p: "sha-of-" + Path(p).name
        self.L.store_path = lambda sha: Path("/store") / sha
        self.L.read_events = lambda: []
        self.saved_L = sys.modules.get("artledger")
        sys.modules["artledger"] = self.L
        X._SHAS = {}
        return self

    def job(self, jid, state="done", render=True):
        (self.q / state / f"{jid}.json").write_text("{}")
        if render:
            _png(self.q / "_artsrc" / jid / f"{jid}.png")

    def install(self, facing):
        return _png(self.tex_dir / f"{Path(TEX).name}_{facing}.png", box=(5, 10, 30, 60))

    def verdict(self, candidate, verdicts):
        p = X.DELEGATED / "2026-12-02" / f"{KIND}__faces__{candidate}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"subject": f"{KIND}__faces", "candidate": candidate, "verdicts": verdicts}))

    def __exit__(self, *exc):
        for n, v in self.keep.items():
            setattr(X, n, v)
        X.FACE_KINDS.pop(KIND, None)
        getattr(X, "FACE_REDRAW_FROM", {}).pop(KIND, None)
        if self.saved_L is not None:
            sys.modules["artledger"] = self.saved_L
        else:
            sys.modules.pop("artledger", None)
        X._SHAS = None
        shutil.rmtree(self.td, ignore_errors=True)
        return False


REDO_S = {"facing": "south", "verdict": "REDO", "would_pass": "Remove the legs."}
KEEP_N = {"facing": "north", "verdict": "KEEP"}


def t_a_later_version_redraws_only_the_refused_facings():
    with Env() as e:
        for f in ("south", "north"):
            e.job(f"owedface_{KIND}_v2_{f}")
        e.install("north")
        e.job(f"owedface_{KIND}_v3_south", state="pending", render=False)
        jobs = X.face_jobs(KIND, e.q, {"north"})
        check(jobs == [("south", f"owedface_{KIND}_v3_south")],
              "a-later-version-redraws-only-the-refused-facings: v3 holds south only; the installed north is kept", jobs)


def t_a_missing_facing_that_is_not_installed_is_never_left_out():
    with Env() as e:
        e.job(f"owedface_{KIND}_v3_south", state="pending", render=False)
        jobs = X.face_jobs(KIND, e.q, set())
        check(jobs == [("south", f"owedface_{KIND}_v3_south"), ("north", f"owedface_{KIND}_v3_north")],
              "a-missing-facing-that-is-not-installed-is-never-left-out: north stays owed at v3", jobs)
        try:
            X.faces_spec(KIND, e.q, e.data / "specs")
            check(False, "a-missing-facing-that-is-not-installed-is-never-left-out: the spec is refused")
        except SystemExit as ex:
            check("v3" in str(ex), "a-missing-facing-that-is-not-installed-is-never-left-out: the spec is refused", ex)


def t_the_verdict_of_an_older_version_is_refused():
    with Env() as e:
        for f in ("south", "north"):
            e.job(f"owedface_{KIND}_v2_{f}")
        e.verdict("r1", [REDO_S])
        try:
            X.verdict_fixes(KIND, e.q)
            check(False, "the-verdict-of-an-older-version-is-refused")
        except SystemExit as ex:
            check("r1" in str(ex) and "r2" in str(ex), "the-verdict-of-an-older-version-is-refused", ex)


def t_only_refused_facings_are_filed_with_their_own_fix():
    with Env() as e:
        for f in ("south", "north"):
            e.job(f"owedface_{KIND}_v2_{f}")
        e.verdict("r2", [REDO_S, KEEP_N])
        rows = X.verdict_rows(KIND, e.q, e.data)
        check(len(rows) == 1 and rows[0]["facings"] == ["south"] and rows[0]["id"] == f"owedface_{KIND}_v3"
              and "FIX from review (south): Remove the legs." in rows[0]["prompt"],
              "only-refused-facings-are-filed-with-their-own-fix", rows)
        check(rows and rows[0].get("canon_reference") == "/store/sha-of-RM_Fake.png" and "reference" not in rows[0]
              and "derive_from" not in rows[0], "only-refused-facings-are-filed-with-their-own-fix: a draw from the "
              "one picture by default", rows)


def t_a_previous_redraw_edits_the_refused_render():
    with Env() as e:
        for f in ("south", "north"):
            e.job(f"owedface_{KIND}_v2_{f}")
        e.verdict("r2", [REDO_S, dict(REDO_S, facing="north", would_pass="Thicker seams.")])
        X.FACE_REDRAW_FROM[KIND] = "previous"
        rows = {r["facings"][0]: r for r in X.verdict_rows(KIND, e.q, e.data)}
        check(rows["south"].get("derive_from") == f"owedface_{KIND}_v2_south"
              and rows["north"].get("derive_from") == f"owedface_{KIND}_v2_north"
              and "reference" not in rows["south"] and "canon_reference" not in rows["south"]
              and "Thicker seams." in rows["north"]["prompt"] and "Thicker seams." not in rows["south"]["prompt"],
              "a-previous-redraw-edits-the-refused-render: each facing edits its own v2 render with its own fix", rows)
        check(all("accepted side view" not in r["prompt"] for r in rows.values()),
              "a-previous-redraw-edits-the-refused-render: the edit prompt never calls the render the side view")
        X.FACE_REDRAW_FROM[KIND] = "master"
        rows = X.verdict_rows(KIND, e.q, e.data)
        check(all(r.get("reference") == "/store/sha-of-RM_Fake.png" and "derive_from" not in r
                  and "canon_reference" not in r for r in rows),
              "a-previous-redraw-edits-the-refused-render: a master redraw edits the one picture", rows)
        X.FACE_REDRAW_FROM.pop(KIND)
        check(all("accepted side view" in r["prompt"] for r in X.verdict_rows(KIND, e.q, e.data)),
              "a-previous-redraw-edits-the-refused-render: a draw names the one picture as the side view")


def t_a_derived_candidate_is_judged_like_a_render():
    from PIL import Image
    with Env() as e:
        for f in ("south", "north"):
            e.job(f"owedface_{KIND}_v2_{f}")
        south = e.install("south")
        rc = X.main(["faces-derive", KIND, "north", "--mirror", "south", "--why", "test"])
        jid = f"owedface_{KIND}_v3_north"
        d = X.derived_file(jid)
        check(rc == 0 and d.is_file(), "a-derived-candidate-is-judged-like-a-render: faces-derive writes v3 north", rc)
        a, b = Image.open(south).convert("RGBA"), Image.open(d).convert("RGBA")
        check(b.tobytes() == a.transpose(Image.FLIP_LEFT_RIGHT).tobytes(),
              "a-derived-candidate-is-judged-like-a-render: a mirror is the installed picture flipped left to right")
        side = json.loads(d.with_suffix(".json").read_text())
        check(side.get("source_sha256") == X._sha(south) and "mirror" in side.get("how", ""),
              "a-derived-candidate-is-judged-like-a-render: the sidecar names the source and how", side)
        check(X.face_version(KIND, e.q) == 3 and X.face_state(e.q, jid) == "done" and X.render_file(e.q, jid) == d,
              "a-derived-candidate-is-judged-like-a-render: it is the done v3 render of north")
        rc2 = X.main(["faces-derive", KIND, "south", "--render", f"owedface_{KIND}_v9_south", "--why", "test"])
        check(rc2 == 2, "a-derived-candidate-is-judged-like-a-render: a render that is not a done job is refused", rc2)


def main() -> int:
    for t in (t_a_later_version_redraws_only_the_refused_facings,
              t_a_missing_facing_that_is_not_installed_is_never_left_out,
              t_the_verdict_of_an_older_version_is_refused,
              t_only_refused_facings_are_filed_with_their_own_fix,
              t_a_previous_redraw_edits_the_refused_render,
              t_a_derived_candidate_is_judged_like_a_render):
        try:
            t()
        except Exception as ex:          # a missing function on old code is a FAIL of that promise, not a crash
            check(False, t.__name__[2:].replace("_", "-"), f"{type(ex).__name__}: {ex}")
    print(f"{'OK' if not FAILS else 'FAILED'}: {len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
