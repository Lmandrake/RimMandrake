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


def t_a_master_edit_refused_only_by_the_validator_is_taken_as_drawn():
    with Env() as e:
        X.FACE_REDRAW_FROM[KIND] = "master"
        for f in ("south", "north"):
            jid = f"owedface_{KIND}_v3_{f}"
            e.job(jid, state="failed")
            (e.q / "failed" / f"{jid}.manifest.json").write_text(json.dumps(
                {"validator": "REJECT", "validator_findings": ["REJECT subject aspect 1.13 against the reference's 1.22"]}))
        rc = X.main(["faces-derive", KIND, "south", "--render", f"owedface_{KIND}_v3_south", "--why", "test"])
        rc2 = X.main(["faces-derive", KIND, "north", "--render", f"owedface_{KIND}_v3_north", "--why", "test"])
        s4, n4 = X.derived_file(f"owedface_{KIND}_v4_south"), X.derived_file(f"owedface_{KIND}_v4_north")
        check(rc == 0 and rc2 == 0 and s4.is_file() and n4.is_file() and X.face_version(KIND, e.q) == 4,
              "a-master-edit-refused-only-by-the-validator-is-taken-as-drawn: both facings land in one next version",
              (rc, rc2, sorted(p.name for p in s4.parent.glob("*.png"))))
        side = json.loads(s4.with_suffix(".json").read_text())
        check(side.get("validator_cross_view") == ["REJECT subject aspect 1.13 against the reference's 1.22"],
              "a-master-edit-refused-only-by-the-validator-is-taken-as-drawn: the sidecar carries the findings", side)
        X.FACE_REDRAW_FROM[KIND] = "draw"
        e.job(f"owedface_{KIND}_v5_south", state="failed")
        (e.q / "failed" / f"owedface_{KIND}_v5_south.manifest.json").write_text(json.dumps({"validator": "REJECT"}))
        rc3 = X.main(["faces-derive", KIND, "south", "--render", f"owedface_{KIND}_v5_south", "--why", "test"])
        check(rc3 == 2, "a-master-edit-refused-only-by-the-validator-is-taken-as-drawn: a failed draw is refused", rc3)


def t_a_regen_redraws_only_the_facings_not_installed():
    import types as _t
    with Env() as e:
        for f in ("south", "north"):
            e.job(f"owedface_{KIND}_v3_{f}")
        e.install("north")
        run = e.repo / "infrastructure/state/art_eval/runs/runX"
        run.mkdir(parents=True)
        (run / "decisions.jsonl").write_text(json.dumps({"subject": f"{KIND}__faces", "decision": "REGEN",
                                                          "candidate": "r3"}) + "\n")
        (run / "regen_jobs.json").write_text(json.dumps([{"target_def": f"{KIND}__faces", "prompt": "Fix the rear."}]))
        got = []
        keep = X.file_rows
        X.file_rows = lambda rows, out, dry: got.extend(rows) or 0
        try:
            X.cmd_faces_file(_t.SimpleNamespace(regen_from="runX", from_verdict=False, kinds=[KIND], dry_run=True))
            check([(r["id"], r["facings"], r.get("source_run")) for r in got] == [(f"owedface_{KIND}_v4", ["south"], "runX")]
                  and "FIX from review (south): Fix the rear." in got[0]["prompt"],
                  "a-regen-redraws-only-the-facings-not-installed: the installed north stays, south is filed", got)
            got.clear()
            (run / "decisions.jsonl").write_text(json.dumps({"subject": f"{KIND}__faces", "decision": "REGEN",
                                                              "candidate": "r2"}) + "\n")
            X.cmd_faces_file(_t.SimpleNamespace(regen_from="runX", from_verdict=False, kinds=[KIND], dry_run=True))
            check(got == [], "a-regen-redraws-only-the-facings-not-installed: a run that judged an older version files "
                  "nothing", got)
        finally:
            X.file_rows = keep


def t_a_whole_redraw_draws_a_new_east_and_derives_the_rest():
    with Env() as e:
        for f in ("south", "north"):
            e.job(f"owedface_{KIND}_v2_{f}")
        X.FACE_REDRAW_FROM[KIND] = "whole"
        rows = X.redraw_rows(KIND, e.q, e.data, {"south": "Add the sac.", "north": "Add the sac."})
        by = {r["facings"][0]: r for r in rows}
        check([r["facings"][0] for r in rows] == ["east", "south", "north"]
              and by["east"].get("canon_reference") and "derive_from" not in by["east"]
              and by["south"].get("derive_from") == by["north"].get("derive_from") == f"owedface_{KIND}_v3_east",
              "a-whole-redraw-draws-a-new-east-and-derives-the-rest: east drawn first, south and north derived from it",
              [(r["facings"], r.get("derive_from")) for r in rows])
        check("accepted side view" not in by["east"]["prompt"] and "first drawn" in by["east"]["prompt"],
              "a-whole-redraw-draws-a-new-east-and-derives-the-rest: the new east is not told to copy the one picture")
        for f in ("east", "south", "north"):
            e.job(f"owedface_{KIND}_v3_{f}")
        jobs = X.face_jobs(KIND, e.q, set())
        check([f for f, _ in jobs] == ["east", "south", "north"] and X.face_version(KIND, e.q) == 3,
              "a-whole-redraw-draws-a-new-east-and-derives-the-rest: the drawn east is one of the set's jobs", jobs)


def t_a_drawn_facing_is_fitted_by_the_lint_and_a_derived_one_never():
    with Env() as e:
        e.job(f"owedface_{KIND}_v2_south")
        e.job(f"owedface_{KIND}_v2_north")
        _png(e.install("south"), box=(5, 10, 30, 56))  # feet four rows above the east anchor
        X.main(["faces-derive", KIND, "north", "--mirror", "south", "--why", "test"])   # v3 north derived
        e.job(f"owedface_{KIND}_v3_south")                                               # v3 south drawn
        calls = []
        fv = types.ModuleType("facing_view_fit")

        def fit(imgs, new, out_dir, kind=None, plan=None, view="elevation"):
            calls.append(list(new))
            out_dir = Path(out_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
            res = dict(imgs)
            for f in new:
                res[f] = str(_png(out_dir / f"{f}.png", box=(10, 30, 40, 60)))
            return res, {}
        fv.fit_new_views = fit
        sp = types.ModuleType("scale_panel")
        sp.render_panel = lambda *a, **k: None
        saved = {m: sys.modules.get(m) for m in ("facing_view_fit", "scale_panel")}
        sys.modules.update({"facing_view_fit": fv, "scale_panel": sp})
        try:
            spec = json.loads(X.faces_spec(KIND, e.q, e.data / "specs").read_text())
        finally:
            for m, v in saved.items():
                if v is None:
                    sys.modules.pop(m, None)
                else:
                    sys.modules[m] = v
        check(calls == [["south"]], "a-drawn-facing-is-fitted-by-the-lint-and-a-derived-one-never: only the drawn "
              "south goes to the fit", calls)
        north = X.derived_file(f"owedface_{KIND}_v3_north")
        check(Path(spec["images"]["north"]) == north and "fitted" in spec["images"]["south"],
              "a-drawn-facing-is-fitted-by-the-lint-and-a-derived-one-never: the judge gets the original derived north",
              spec["images"])


def main() -> int:
    for t in (t_a_later_version_redraws_only_the_refused_facings,
              t_a_missing_facing_that_is_not_installed_is_never_left_out,
              t_the_verdict_of_an_older_version_is_refused,
              t_only_refused_facings_are_filed_with_their_own_fix,
              t_a_previous_redraw_edits_the_refused_render,
              t_a_derived_candidate_is_judged_like_a_render,
              t_a_master_edit_refused_only_by_the_validator_is_taken_as_drawn,
              t_a_regen_redraws_only_the_facings_not_installed,
              t_a_whole_redraw_draws_a_new_east_and_derives_the_rest,
              t_a_drawn_facing_is_fitted_by_the_lint_and_a_derived_one_never):
        try:
            t()
        except Exception as ex:          # a missing function on old code is a FAIL of that promise, not a crash
            check(False, t.__name__[2:].replace("_", "-"), f"{type(ex).__name__}: {ex}")
    print(f"{'OK' if not FAILS else 'FAILED'}: {len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
