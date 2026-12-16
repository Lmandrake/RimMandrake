#!/usr/bin/env python3
"""selftest_art_store_heal.py — the tests of design/specs/2026-12-03-swap-sheet-on-any-machine/boundary.md, on a
disposable fixture (item RIMMANDRAKE_SHOW_MURRINCATCH_SWAP_SHEET_ON_ARCHMAGI).

Each machine has its own art store. A picture installed on SteveDesktop reaches Archmagi only as its Textures file in
git, so on 2026-12-03 Archmagi's store lacked 217 live pictures that were on disk with the ledger's sha (the murrin
catch redraw among them). Every sheet row of such a picture lost its true-scale panel (gate req 2), so the swap sheet
of art-eval run murrincatch_redraw_20261202 could not build on Archmagi. Once it built, its row had no OLD panel: the
kept picture's bytes were also a render column, so art_sheet dropped the OLD panel as a duplicate reference, and the
one reference left was the judged candidate file, deleted from scratch ("missing: …/RM_MurrinCatch_r1.png").
"""
from __future__ import annotations

import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_art_store_heal_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "art_eval"))
FAILS = []
WRITER = "script:src/RimMandrake/Utils/art/selftest_art_store_heal.py"
MOD = "src/RimMandrake/FlowWorks"


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def picture(seed: int) -> bytes:
    """A structured picture (a flat colour reads as a placeholder and install refuses it)."""
    from PIL import Image
    im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    for x in range(64):
        for y in range(64):
            if (x - 32) ** 2 + (y - 32) ** 2 < 600:
                im.putpixel((x, y), ((x * 4 + seed * 37) % 256, (y * 4 + seed * 11) % 256, (seed * 53) % 256, 255))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def fixture() -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="art-store-heal-"))
    os.environ["ARTSTORE"] = str(tmp / "store")
    os.environ["ART_LEDGER_DIR"] = str(tmp / "ledger")
    os.environ["ART_SRC_ROOT"] = str(tmp / "src")
    os.environ["ART_SEAT"] = "BUILD"
    (tmp / "ledger" / "events").mkdir(parents=True)
    (tmp / "ledger" / "mod_aliases.json").write_text(json.dumps({"aliases": {}}))
    (tmp / MOD / "Textures").mkdir(parents=True)
    (tmp / "store").mkdir()
    return tmp


def installed(L, rel: str, seed: int) -> str:
    """A live picture whose bytes this store then lacks (installed on another machine)."""
    sha = L.store_put_bytes(picture(seed))
    L.install(MOD, rel, sha, reason=WRITER)
    L.store_path(sha).unlink()
    return sha


def run_art(argv):
    import art
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        rc = art.main(argv)
    return rc, out.getvalue()


def t_live_picture_bytes_come_from_its_textures_file(tmp, L):
    sha = installed(L, "Things/Item/Heal_A.png", 1)
    check(not L.store_has(sha), "setup: this store lacks the live picture's bytes")
    check(L.ensure_stored(sha) is True, "ensure_stored puts a live picture's bytes in from its Textures file")
    check(L.store_has(sha) and hashlib.sha256(L.store_get(sha)).hexdigest() == sha, "the store's bytes hash to the sha")
    check(L.ensure_stored(sha) is True, "ensure_stored is True for a sha the store holds")


def t_no_other_bytes_under_a_sha(tmp, L):
    sha = installed(L, "Things/Item/Heal_B.png", 2)
    (tmp / MOD / "Textures" / "Things/Item/Heal_B.png").write_bytes(picture(3))
    check(L.ensure_stored(sha) is False and not L.store_has(sha), "a file on disk that is not the sha is never stored under it")
    check(L.ensure_stored("ab" * 32) is False and not L.store_has("ab" * 32), "a sha that no live slot names is not put in")
    return sha


def t_purged_or_banned_never_put_in(tmp, L):
    sha = installed(L, "Things/Item/Heal_P.png", 4)
    idx = L.cached_index()
    idx.purged[sha] = {"type": "purge", "sha": sha, "id": "fixture"}
    check(L.ensure_stored(sha, idx) is False and not L.store_has(sha), "a purged sha is never put in")
    del idx.purged[sha]
    real = L.is_banned
    L.is_banned = lambda _i, s: s == sha
    try:
        check(L.ensure_stored(sha, idx) is False and not L.store_has(sha), "a banned sha is never put in")
    finally:
        L.is_banned = real
    return sha


def t_heal_live_store_dry_run_writes_nothing(tmp, L, sha_b, sha_p):
    sha_c = installed(L, "Things/Item/Heal_C.png", 5)
    sha_purged = installed(L, "Things/Item/Heal_Purged.png", 7)
    sha_banned = installed(L, "Things/Item/Heal_Banned.png", 8)
    expected = {
        sha_b: "disk differs",
        sha_p: "would heal",
        sha_c: "would heal",
        sha_purged: "purged",
        sha_banned: "banned",
    }
    idx = L.cached_index()
    real_is_banned = L.is_banned
    idx.purged[sha_purged] = {"type": "purge", "sha": sha_purged, "id": "fixture"}
    L.is_banned = lambda _i, sha: sha == sha_banned
    try:
        by = {r["sha"]: r["status"] for r in L.heal_live_store(apply=False, idx=idx)}
    finally:
        L.is_banned = real_is_banned
        del idx.purged[sha_purged]
    check(by == expected, f"the dry run reports all missing pictures with their statuses ({by})")
    written = [sha for sha in expected if L.store_has(sha)]
    check(not written, f"the dry run leaves every missing sha absent ({written})")
    rows = {r["sha"]: r for r in L.heal_live_store(apply=True)}
    check(L.store_has(sha_c) and rows[sha_c]["status"] == "healed", "apply puts the bytes in")


def t_doctor_heal_store(tmp, L):
    sha = installed(L, "Things/Item/Heal_D.png", 6)
    cwd = os.getcwd()
    os.chdir(tmp)
    try:
        rc, out = run_art(["doctor"])
        check("live picture(s) have no bytes in the store" in out and not L.store_has(sha),
              f"plain doctor reports the missing bytes and writes nothing ({out.strip()[-160:]!r})")
        rc, out = run_art(["doctor", "--heal-store"])
        check(L.store_has(sha) and "healed 1" in out, f"doctor --heal-store puts them in ({out.strip()[-160:]!r})")
    finally:
        os.chdir(cwd)


def t_old_panel_kept_beside_its_column(tmp, L):
    import art_sheet as A
    tdir = L.REPO_ROOT / "Transient"
    tdir.mkdir(exist_ok=True)
    d = Path(tempfile.mkdtemp(dir=tdir, prefix="st_shadow_old_"))
    _st_atexit.register(_st_shutil.rmtree, d, True)
    b = b"\x89PNG\r\n\x1a\nfixture-bytes"
    sha = hashlib.sha256(b).hexdigest()
    kept, plain = d / f"kept_RM_X_{sha[:12]}.png", d / "canon_twin.png"
    kept.write_bytes(b)
    plain.write_bytes(b)
    rel = lambda p: str(p.relative_to(L.REPO_ROOT))   # noqa: E731
    dup = A._reference_dupes({"key": "RM_X", "reference_textures": [rel(kept), rel(plain)]}, [{"single": sha}])
    check(rel(kept) not in dup, "an OLD (kept_*) reference whose bytes are a column stays on the row")
    check(rel(plain) in dup, "a plain reference whose bytes are a column is still dropped as a duplicate")
    return d, rel(kept)


def t_named_sized_facing_keeps_its_scale_panel():
    import art_sheet as A
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        picture=root/'north.png';picture.write_bytes(b'visible facing bytes')
        kept=root/'kept_original.png';kept.write_bytes(picture.read_bytes())
        sha=hashlib.sha256(picture.read_bytes()).hexdigest()
        named={'path':'north.png','label':'NEW ACCEPTED swimming north','size':{'drawSize':[1,1],'source':'exact XML slot'}}
        unnamed={'path':'north.png','size':named['size']}
        unsized={'path':'north.png','label':named['label']}
        refs=[named,unnamed,unsized,'north.png','kept_original.png']
        previous=A.L.REPO_ROOT
        try:
            A.L.REPO_ROOT=root
            dropped=A._reference_dupes({'reference_textures':refs},[{'north':sha}])
        finally:
            A.L.REPO_ROOT=previous
        assert named not in dropped, 'an installed north still needs its explicitly named true-scale comparison'
        assert unnamed in dropped and unsized in dropped and 'north.png' in dropped, 'ordinary duplicate references still drop'
        assert 'kept_original.png' not in dropped, 'an old kept comparison remains visible'
    print('PASS named_sized_facing_keeps_its_scale_panel')



def t_deleted_candidate_file_not_shown(tmp, d, kept_rel):
    import subprocess
    from unittest.mock import patch

    import shadow as SH

    run_id = "fixture"
    state = tmp / "shadow"
    qdir = state / "runs" / run_id
    qdir.mkdir(parents=True)
    gone = str(d / "deleted_candidate.png")
    recs = [{"subject": subject, "decision": "ACCEPT", "image_sha256": {},
             "source_files": {"single": gone}} for subject in ("RM_X", "RM_Y")]
    (qdir / "decisions.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
    sheet = qdir / "sheet.html"
    sent = {}

    def fake_sheet(cmd, **kwargs):
        if "--references" in cmd:
            sent.update(json.loads(Path(cmd[cmd.index("--references") + 1]).read_text()))
        sheet.touch()
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps({"html": str(sheet)}), stderr="")

    err = io.StringIO()
    with (patch.object(SH, "STATE", state),
          patch.object(SH, "kept_references", return_value={"RM_X": [kept_rel]}),
          patch.object(SH.subprocess, "run", side_effect=fake_sheet),
          patch.object(SH, "write_prereview"),
          contextlib.redirect_stderr(err)):
        SH.build(run_id)
    check(sent == {"RM_X": [kept_rel]},
          f"the sheet receives the OLD reference and no deleted candidate ({sent})")
    check("deleted_candidate.png" in err.getvalue(), "the dropped file is named on stderr")


def t_ground_texture_comes_from_the_vanilla_tex_folder(tmp):
    import art_sheet as A
    import scale_panel
    real = scale_panel.VANILLA_TEX
    van = tmp / "vanilla_tex"
    van.mkdir(exist_ok=True)
    (van / "RM_TestOnlySoil.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    scale_panel.VANILLA_TEX = van
    try:
        got = A._find_terrain_png("Terrain/Surfaces/RM_TestOnlySoil")
    finally:
        scale_panel.VANILLA_TEX = real
    check(got == van / "RM_TestOnlySoil.png",
          f"a vanilla ground texture is found in scale_panel.VANILLA_TEX (RM_VANILLA_TEX) ({got})")


def main() -> int:
    tmp = fixture()
    import artledger as L
    t_live_picture_bytes_come_from_its_textures_file(tmp, L)
    sha_b = t_no_other_bytes_under_a_sha(tmp, L)
    sha_p = t_purged_or_banned_never_put_in(tmp, L)
    t_heal_live_store_dry_run_writes_nothing(tmp, L, sha_b, sha_p)
    t_doctor_heal_store(tmp, L)
    d, kept_rel = t_old_panel_kept_beside_its_column(tmp, L)
    t_named_sized_facing_keeps_its_scale_panel()
    t_deleted_candidate_file_not_shown(tmp, d, kept_rel)
    t_ground_texture_comes_from_the_vanilla_tex_folder(tmp)
    print("\nOK" if not FAILS else f"\n{len(FAILS)} FAILED")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
