#!/usr/bin/env python3
"""selftest_donor_regen_jobs.py — the blind-read and stranded-job guards of art/donor_regen_jobs.py (review wave 87).

  1. recent_429s: journalctl exits 0 with no lines for a unit systemd does not know, so an empty journal is "no 429s"
     only when the unit is loaded; otherwise it raises and the caller backs off (was: 0 -> files during a 429 storm).
  2. requeue_one: a manifest that cannot be archived puts the job back in failed/ (was: job stranded under a hidden
     .requeue name, invisible to every queue reader).
  3. build: an unparseable pending/active job refuses the build before any scan (was: its def looked untargeted and
     was filed again as a duplicate job).
  4. requeue --dry-run lists the job a real run would requeue and moves nothing.
Offline: temp dirs only, the fill subprocess uses only fixture queue directories.
"""
from __future__ import annotations

import atexit
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

tempfile.tempdir = os.environ["TMPDIR"] = tempfile.mkdtemp(prefix="st_selftest_donor_regen_jobs_")
atexit.register(shutil.rmtree, tempfile.tempdir, True)

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import donor_regen_jobs as DJ  # noqa: E402

FAILS = []
RL = {"status": "failed", "worker_stderr_tail": "last status: 429 Too Many Requests"}


def check(cond, msg, detail=""):
    print(("PASS " if cond else "FAIL ") + msg + ("" if cond else f"  [{str(detail)[:400]}]"))
    if not cond:
        FAILS.append(msg)


def new_art(refs=True):
    art = Path(tempfile.mkdtemp(prefix="art_"))
    for d in ("pending", "active", "failed", "done") + (("_refs",) if refs else ()):
        (art / d).mkdir()
    return art


@contextlib.contextmanager
def swap(obj, **kw):
    old = {k: getattr(obj, k) for k in kw}
    for k, v in kw.items():
        setattr(obj, k, v)
    try:
        yield
    finally:
        for k, v in old.items():
            setattr(obj, k, v)


def failjob(art, jid):
    (art / "failed" / f"{jid}.json").write_text(json.dumps({"id": jid, "target_def": "RM_X", "facings": []}))
    (art / "failed" / f"{jid}.manifest.json").write_text(json.dumps(RL))


def case_our_deployed_copy_is_no_donor():
    """gametex.py records every picture in the game folder as kind donor, our own deployed mods too. On 2026-12-25 that
    put 214 pictures of ours on the redraw list as borrowed, 192 of them kept by the user."""
    import texture_regen_audit as TA
    ours = {"kind": "donor", "donor_pkg": "mandrake.rm.biomes"}
    theirs = {"kind": "donor", "donor_pkg": "Mlie.StarWarsAnimalCollection"}
    pics = {"redrawn": [{"kind": "artpipe"}, {"kind": "git"}, ours], "plain": [{"kind": "git"}, ours],
            "borrowed": [{"kind": "git"}, theirs], "copied": [ours, theirs], "nameless": [{"kind": "donor"}]}
    want = {"redrawn": "REGEN", "plain": "UNPROVEN", "borrowed": "DONOR", "copied": "DONOR", "nameless": "DONOR"}
    root = Path(tempfile.mkdtemp(prefix="repo_"))
    idx = DJ.BA.A.Index(events=[])
    for n, vs in pics.items():
        p = root / f"src/T/M/Textures/{n}.png"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(n.encode())
        idx.variants[DJ.BA.sha_of(p)] = vs
    inst, aud = DJ.BA.Cls.__new__(DJ.BA.Cls), TA.Classifier.__new__(TA.Classifier)
    inst.idx = aud.idx = idx
    aud.cache = {}
    with swap(DJ.BA, REPO=root), swap(DJ.BA.PD, placeholder_reason=lambda b: None, pixel_metrics=lambda p: None,
                                      is_placeholder=lambda p: False):
        got = {n: inst.of(f"src/T/M/Textures/{n}.png") for n in pics}
        idx.protected = lambda sha: sha == DJ.BA.sha_of(root / "src/T/M/Textures/borrowed.png")
        kept = [n for n in pics if inst.kept(f"src/T/M/Textures/{n}.png")] + [inst.kept("src/T/M/Textures/absent.png")]
        seen = {n: aud.file_class(root / f"src/T/M/Textures/{n}.png")[0] for n in pics}
    check(kept == ["borrowed", False], "a picture that the user kept is known as his; an absent one is not", kept)
    check(got == want, "the installer calls our own deployed picture ours, a borrowed one borrowed", got)
    check(seen == want, "the audit calls our own deployed picture ours, a borrowed one borrowed", seen)


def case_what_a_row_asks_for():
    """A corpse is asked for with its living animal beside it; a machine that turns gets three views; nothing under 256."""
    root = Path(tempfile.mkdtemp(prefix="repo_"))
    tex, defs = root / "src/T/M/Textures", root / "src/T/M/Defs"
    for k in ("A/RM_Beast_east", "A/Dessicated_east", "A/RM_BeastYoung_east", "Kept/K"):
        (tex / k).parent.mkdir(parents=True, exist_ok=True)
        (tex / f"{k}.png").write_bytes(k.encode())
    for k in "abc":
        (tex / "Log").mkdir(exist_ok=True)
        (tex / f"Log/L_{k}.png").write_bytes(k.encode())
    defs.mkdir(parents=True)
    g = "<li><{0}><texPath>A/{1}</texPath><drawSize>{2}</drawSize></{0}></li>".format
    (defs / "a.xml").write_text(
        "<Defs><PawnKindDef><defName>RM_Beast</defName><label>beast</label><race>RM_Beast</race><lifeStages>"
        + g("bodyGraphicData", "RM_BeastYoung", 1) + g("dessicatedBodyGraphicData", "Dessicated", 1)
        + g("bodyGraphicData", "RM_Beast", 2) + g("dessicatedBodyGraphicData", "Dessicated", 2) + "</lifeStages></PawnKindDef>"
        "<ThingDef><defName>RM_Vat</defName><label>vat</label><category>Building</category><graphicData>"
        "<texPath>Things/Vat</texPath><graphicClass>Graphic_Multi</graphicClass></graphicData></ThingDef>"
        "<ThingDef><defName>RM_Log</defName><label>log</label><graphicData><texPath>Log</texPath>"
        "<graphicClass>Graphic_StackCount</graphicClass></graphicData></ThingDef>"
        "<ThingDef><defName>RM_Kept</defName><label>kept</label><graphicData><texPath>Kept/K</texPath>"
        "</graphicData></ThingDef></Defs>")
    audit, census, out = (root / n for n in ("audit.json", "census.json", "out.json"))
    audit.write_text(json.dumps({"roster": {}, "defs": {"M": {"group": "x", "rows": [
        {"def": d, "class": "DONOR"} for d in ("RM_Beast", "RM_Vat", "RM_Log", "RM_Kept")]}}}))
    census.write_text(json.dumps({"biome_order": [], "biomes": {}}))
    class Cls:
        of = staticmethod(lambda d: "DONOR" if "Dessicated" in d or "Log/" in d or "Kept/" in d else "REGEN")
        kept = staticmethod(lambda d: "Kept/" in d)
    with swap(DJ, REPO=root, ART=new_art()), swap(DJ.BA, REPO=root, SRC=root / "src", Cls=Cls):
        with contextlib.redirect_stdout(io.StringIO()):
            DJ.build(audit, census, None, out)
    built = json.loads(out.read_text()) if out.exists() else {}
    made = built.get("rows", [])
    logs = [r["prompt"].rsplit("shows ", 1)[-1][:12] for r in sorted(made, key=lambda r: r["id"]) if r["target_def"] == "RM_Log"]
    check(logs == ["a single one", "a small loos", "a full heap "], "the pictures of a stack are one, a few and a heap", logs)
    beasts = [r for r in made if r["target_def"] == "RM_Beast"]
    vats = [r for r in made if r["target_def"] == "RM_Vat"]
    kept_rows = [r for r in made if r["target_def"] == "RM_Kept"]
    dead, vat = (beasts[0] if len(beasts) == 1 else {}), (vats[0] if len(vats) == 1 else {})
    check(len(beasts) == 1 and [Path(p).name for p in dead.get("canon_reference", [])] == ["RM_Beast_east.png"]
          and "sun-dried remains" in dead["prompt"] and dead["drawsize"] == 2 and "canon" not in dead,
          "a corpse is drawn from its living adult, at the adult's size, once", beasts)
    check(len(vats) == 1 and vat.get("facings") == ["east", "south", "north"] and vat["canvas_w"] == 256,
          "a borrowed machine that turns is asked for in three views on the floor canvas", vats)
    check(not kept_rows and any("RM_Kept:Kept/K" in v for v in built.get("skipped", {}).values()),
          "a borrowed picture that the user kept is skipped, never queued for redraw",
          (kept_rows, built.get("skipped", {})))


def case_a_plant_that_draws_another_plants_picture():
    """Four Leaning Scrub plants drew the aaklac's folder. Its files are ours, so the build called the plants finished."""
    root = Path(tempfile.mkdtemp(prefix="repo_"))
    (root / "src/T/M/Textures/Aaklac").mkdir(parents=True)
    (root / "src/T/M/Textures/Aaklac/A.png").write_bytes(b"a")
    (root / "src/T/M/Defs").mkdir(parents=True)
    (root / "src/T/M/Defs/a.xml").write_text(
        "<Defs><ThingDef><defName>RM_Vine</defName><label>vine</label><graphicData><texPath>Aaklac</texPath>"
        "<graphicClass>Graphic_Random</graphicClass></graphicData><plant/></ThingDef></Defs>")
    audit, census, out = (root / n for n in ("audit.json", "census.json", "out.json"))
    audit.write_text(json.dumps({"defs": {}, "roster": {"RM_B": [{"defName": "RM_Vine", "class": "PLACEHOLDER",
        "placeholder_reasons": ["Aaklac: BORROWED: RM_Vine shares Aaklac with 3 other subject(s)"]}]}}))
    census.write_text(json.dumps({"biome_order": ["RM_B"], "biomes": {"RM_B": {"rows": [{"key": "RM_Vine"}]}}}))
    class Cls:
        of = staticmethod(lambda d: "REGEN")
        kept = staticmethod(lambda d: False)
    with swap(DJ, REPO=root, ART=new_art()), swap(DJ.BA, REPO=root, SRC=root / "src", Cls=Cls):
        with contextlib.redirect_stdout(io.StringIO()):
            DJ.build(audit, census, None, out)
    made = json.loads(out.read_text())
    check([v for v in made["gaps"].values()] == [["RM_Vine:Aaklac"]] and not made["skipped"],
          "a plant that draws another subject's picture is named as owed, never as finished", (made["gaps"], made["skipped"]))


def case_a_creature_of_ours_with_a_game_animals_corpse():
    """58 biome creatures had their own body and a game animal's corpse. The body made the class REGEN, so the build
    skipped the creature and nobody asked for the corpse."""
    root = Path(tempfile.mkdtemp(prefix="repo_"))
    (root / "src/T/M/Textures/A").mkdir(parents=True)
    (root / "src/T/M/Textures/A/RM_Beast_east.png").write_bytes(b"a")
    (root / "src/T/M/Defs").mkdir(parents=True)
    (root / "src/T/M/Defs/a.xml").write_text(
        "<Defs><PawnKindDef><defName>RM_Beast</defName><label>beast</label><race>RM_Beast</race><lifeStages><li>"
        "<bodyGraphicData><texPath>A/RM_Beast</texPath><drawSize>2</drawSize></bodyGraphicData>"
        "<dessicatedBodyGraphicData><texPath>Things/Pawn/Animal/Warg/Dessicated_Warg</texPath><drawSize>2</drawSize>"
        "</dessicatedBodyGraphicData></li></lifeStages></PawnKindDef></Defs>")
    audit, census, out = (root / n for n in ("audit.json", "census.json", "out.json"))
    row = {"def": "RM_Beast", "class": "REGEN", "ext_texpaths": 1,
           "texPaths": ["A/RM_Beast", "Things/Pawn/Animal/Warg/Dessicated_Warg"]}
    census.write_text(json.dumps({"biome_order": [], "biomes": {}}))
    class Cls:
        of = staticmethod(lambda d: "REGEN")
        kept = staticmethod(lambda d: False)
    def asked(row):
        audit.write_text(json.dumps({"roster": {}, "defs": {"M": {"group": "x", "rows": [row]}}}))
        out.unlink(missing_ok=True)
        with swap(DJ, REPO=root, ART=new_art()), swap(DJ.BA, REPO=root, SRC=root / "src", Cls=Cls):
            with contextlib.redirect_stdout(io.StringIO()):
                DJ.build(audit, census, None, out)
        return [r["id"] for r in (json.loads(out.read_text())["rows"] if out.exists() else [])]
    got = asked(row)
    check(got == ["dregen_RM_Beast_DessicatedWarg_v1"], "a creature of ours with a game animal's corpse gets its own", got)
    got = asked(dict(row, ext_texpaths=0))
    check(got == [], "a creature whose corpse is a file of ours is finished", got)


def case_journal():
    def fake(load_state, journal_out):
        def run(cmd, **k):
            if cmd[0] == "systemctl":
                return subprocess.CompletedProcess(cmd, 0, load_state + "\n", "")
            return subprocess.CompletedProcess(cmd, 0, journal_out, "")
        return run
    with swap(DJ.subprocess, run=fake("not-found", "")):
        try:
            n = DJ.recent_429s()
            check(False, "1 an unknown unit's empty journal is blind, not 429-free (raises)", f"returned {n}")
        except OSError:
            check(True, "1 an unknown unit's empty journal is blind, not 429-free (raises)")
    with swap(DJ.subprocess, run=fake("loaded", "a HTTP 429\nb ok\n"
            "x  sphead_Trandoshan_Head_v2_south    edit/codex    70s  FAIL  rate_limited  23:45\n"
            "artreg: WARNING registry.jsonl:74429: a torn line of 10 bytes is skipped\nWORKING 5/5  +429 pending  wk 20%\n")):
        try:
            n = DJ.recent_429s()
        except OSError as e:
            n = e
        check(n == 2, "1b a loaded unit's journal is counted", n)
    with swap(DJ.subprocess, run=fake("loaded", "")):
        try:
            n = DJ.recent_429s()
        except OSError as e:
            n = e
        check(n == 0, "1d a loaded unit's empty journal is 429-free (0)", n)
    art = new_art()
    failjob(art, "dregen_RM_X_a_v1")
    with swap(DJ.subprocess, run=fake("not-found", "")):
        with contextlib.redirect_stdout(io.StringIO()):
            DJ.requeue(art, 40, 10, False)
    check(not list((art / "pending").iterdir()), "1c requeue backs off when the unit is unknown",
          [p.name for p in (art / "pending").iterdir()])


def case_manifest_rename():
    art = new_art()
    jid = "dregen_RM_X_b_v1"
    failjob(art, jid)
    park = art / "_requeued_manifests"
    park.mkdir()
    real = os.rename

    def rename(a, b):
        if str(a).endswith(".manifest.json"):
            raise PermissionError(13, "denied", str(a))
        return real(a, b)
    err = None
    with swap(DJ.os, rename=rename):
        try:
            r = DJ.requeue_one(art, jid, park)
        except OSError as e:
            r, err = None, e
    hidden = [p.name for p in (art / "failed").iterdir() if p.name.startswith(".")]
    check(err is None and (art / "failed" / f"{jid}.json").is_file() and not hidden
          and not (art / "pending" / f"{jid}.json").exists(),
          "2 a manifest that cannot be archived leaves the job in failed/, never under a hidden name",
          (r, err, hidden))


def case_build_refuses():
    art = new_art()
    (art / "pending" / "someone_elses_job.json").write_text('{"id": "x", "target_def": "RM_')   # torn
    audit, census, out = art / "audit.json", art / "census.json", art / "jobs.json"
    audit.write_text(json.dumps({"roster": {}, "defs": {}}))
    census.write_text(json.dumps({"biome_order": [], "biomes": {}}))

    class Scanned(Exception):
        pass

    def boom(*a, **k):
        raise Scanned()
    rc = None
    with swap(DJ, ART=art, load_xml_defs=boom), swap(DJ.BA, Repo=boom, Cls=boom):
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            try:
                rc = DJ.build(audit, census, None, out)
            except Scanned:
                rc = "scanned on"
    check(rc == 2 and not out.exists(), "3 an unparseable queued job refuses the build (its def is unknown)", rc)
    un = []
    with swap(DJ, ART=art):
        DJ.queue_view(un)
    check(len(un) == 1 and "someone_elses_job" in un[0], "3b queue_view reports the unreadable job", un)
    # a job the daemon claimed between listing and reading moved on: not unreadable (else build refuses for nothing)
    art2 = new_art()
    os.symlink(art2 / "active" / "claimed_meanwhile.json", art2 / "pending" / "claimed_meanwhile.json")
    un = []
    with swap(DJ, ART=art2):
        DJ.queue_view(un)
    check(un == [], "3c a job that vanished mid-scan is not reported unreadable", un)
    # the refusal reaches the shell: a cron chain `build && submit` must stop
    argv = sys.argv
    sys.argv = ["donor_regen_jobs.py", "build", "--audit", str(audit), "--census", str(census), "--out", str(out)]
    code = None
    try:
        with swap(DJ, build=lambda *a, **k: 2):
            DJ.main()
    except SystemExit as e:
        code = e.code
    finally:
        sys.argv = argv
    check(code == 2, "3d `build` exits with the refusal's code", code)


def case_dry_parity():
    art = new_art()
    failjob(art, "dregen_RM_X_c_v1")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        DJ.requeue(art, 40, 10, True, journal=lambda: 0)
    check("would requeue dregen_RM_X_c_v1" in buf.getvalue() and (art / "failed" / "dregen_RM_X_c_v1.json").is_file(),
          "4 the dry run lists a rate-limited job and moves nothing", buf.getvalue())
    with contextlib.redirect_stdout(io.StringIO()):
        DJ.requeue(art, 40, 10, False, journal=lambda: 0)
    check((art / "pending" / "dregen_RM_X_c_v1.json").is_file() and not (art / "failed" / "dregen_RM_X_c_v1.json").exists(),
          "4b the real run moves the listed job from failed/ to pending/",
          [str(p.relative_to(art)) for p in art.rglob("*.json")])


def case_submit_partial_facings():
    art = new_art()
    jid = "dregen_RM_X_body_v1"
    row = {"id": jid, "rimflow_item_id": "SELFTEST", "no_subject": "fixture", "biome_neutral": True,
           "prompt": "One painted creature.", "canvas_w": 256, "canvas_h": 256,
           "facings": ["east", "north", "south"]}
    jobs = art / "jobs.json"
    jobs.write_text(json.dumps({"rows": [row]}))
    for facing in ("east", "north"):
        (art / "pending" / f"{jid}_{facing}.json").write_text(json.dumps({"id": f"{jid}_{facing}"}))

    run = subprocess.run

    def isolated_fill(cmd, **kwargs):
        dirs = [arg for state in ("pending", "active", "done", "failed")
                for arg in (f"--{state}-dir", str(art / state))]
        return run(cmd + dirs, timeout=30, **kwargs)

    south = art / "pending" / f"{jid}_south.json"
    with swap(DJ, ART=art), swap(DJ.subprocess, run=isolated_fill):
        with contextlib.redirect_stdout(io.StringIO()):
            rc_full = DJ.submit_one(jobs, cap=2, dry=False)
        blocked = not south.exists()
        with contextlib.redirect_stdout(io.StringIO()):
            rc = DJ.submit_one(jobs, cap=3, dry=False)
    untouched = all(json.loads((art / "pending" / f"{jid}_{f}.json").read_text()) == {"id": f"{jid}_{f}"}
                    for f in ("east", "north"))
    check(rc_full == 0 and blocked and rc == 0 and south.is_file()
          and json.loads(south.read_text()).get("derive_from") == f"{jid}_east"
          and untouched and len(list((art / "pending").glob("*.json"))) == 3,
          "5 submit fills only the missing facing within the cap and retains its east master",
          (rc_full, blocked, rc, untouched))


def main() -> int:
    for c in (case_our_deployed_copy_is_no_donor, case_what_a_row_asks_for,
              case_a_plant_that_draws_another_plants_picture, case_a_creature_of_ours_with_a_game_animals_corpse, case_journal, case_manifest_rename, case_build_refuses, case_dry_parity, case_submit_partial_facings):
        try:
            c()
        except Exception as e:                             # noqa: BLE001
            check(False, f"{c.__name__} crashed", repr(e))
    print("ALL PASS" if not FAILS else f"{len(FAILS)} FAIL")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
