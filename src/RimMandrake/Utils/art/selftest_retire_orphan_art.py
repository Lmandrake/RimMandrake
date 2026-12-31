#!/usr/bin/env python3
"""selftest_retire_orphan_art.py — retire_orphan_art.py removes art from a mod, so it must:
  * refuse an owner-KEPT picture (dry run and --apply), leaving it untouched and uncopied;
  * refuse any file a def, patch or C# file still names — including XML in a LoadFolders/version folder
    (`1.6/Defs`), a `Staged/` mod tree, a facing set (`X_north.png` named as `X`), its masks (`X_northm.png`, `X_m.png`), a Graphic_Random folder, and a
    C# literal that builds the path from a folder prefix (`"Things/A/" + name`);
  * RETIRE a true orphan: its bytes in the art store BEFORE the repo file goes, plus a `live` event with sha None —
    never a bare delete, and never a copy parked in agent storage (retired-trees);
  * refuse a picture shown on a review-sheet snapshot (SHEET), and refuse everything (UNMEASURED) when no
    snapshot sha can be read at all;
  * NOT refuse as SHEET a shadowed stand-in (Textures/StandIn/<rel> whose twin Textures/<rel> holds our render):
    nothing draws it, and the sheet shows its bytes from the art store, so it retires like any orphan; a stand-in
    with no twin on a sheet is still SHEET;
  * with --covers, retire ONLY a picture that covers a kept or a newer picture of the same path in another mod: the
    two share a texPath, so a def always names both, and the game draws the one of the mod that loads last. A file
    with no twin, a twin that is neither kept nor newer, a twin with the same bytes and a file that he kept itself
    are all refused;
  * change nothing on a dry run.
Runs entirely in a temp tree (ART_SRC_ROOT / ART_LEDGER_DIR / ARTSTORE)."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

FAILS = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def w(p: Path, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    (p.write_bytes if isinstance(data, bytes) else p.write_text)(data)
    return p


def png(tag: str) -> bytes:
    return b"\x89PNG\r\n\x1a\n" + tag.encode() * 8


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="selftest_retire_orphan_"))
    env_keys = ("ART_SRC_ROOT", "ART_LEDGER_DIR", "ARTSTORE", "RIMFLOW_SEAT", "ART_SHEETS_DIR")
    saved_env = {k: os.environ.get(k) for k in env_keys}
    try:
        os.environ.update(ART_SRC_ROOT=str(tmp / "src"), ART_LEDGER_DIR=str(tmp / "ledger"),
                          ARTSTORE=str(tmp / "store"), RIMFLOW_SEAT="SELFTEST",
                          ART_SHEETS_DIR=str(tmp / "sheets"))
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import artledger as A  # noqa: E402
        import retire_orphan_art as R  # noqa: E402

        mod = tmp / "src" / "RimX" / "ModA"
        tex = mod / "Textures" / "Things" / "A"
        files = {k: w(tex / f"{k}.png", png(k)) for k in
                 ("orphan", "kept", "named", "staged", "version", "onsheet", "collision", "archive_failure")}
        files["face_north"] = w(tex / "Face" / "Face_north.png", png("face"))
        files["face_northm"] = w(tex / "Face" / "Face_northm.png", png("facem"))
        files["face_m"] = w(tex / "Face" / "Face_m.png", png("facem1"))
        files["rand_a"] = w(tex / "Rand" / "Rand_a.png", png("rand"))
        files["dryrun"] = w(tex / "dryrun.png", png("dryrun"))
        sin = mod / "Textures" / "StandIn" / "Things" / "A"
        files["shadowed"] = w(sin / "Shadow" / "ShadowA.png", png("shadowed-donor"))
        files["shadowed_twin"] = w(tex / "Shadow" / "ShadowA.png", png("our-render"))
        files["lonely_si"] = w(sin / "Lonely.png", png("lonely-donor"))
        w(mod / "Defs" / "d.xml", "<Defs><ThingDef><graphicData><texPath>Things/A/named</texPath></graphicData>"
                                  "<x><texPath>Things/A/Face/Face</texPath></x><y><texPath>Things/A/Rand</texPath></y>"
                                  "</ThingDef></Defs>")
        w(mod / "1.6" / "Defs" / "v.xml", "<Defs><texPath>Things/A/version</texPath></Defs>")
        w(tmp / "src" / "RimX" / "ModB" / "Staged" / "Sub" / "Defs" / "s.xml", "<Defs><texPath>Things/A/staged</texPath></Defs>")
        (tex / "Dyn").mkdir()
        files["dyn"] = w(tex / "Dyn" / "Beam.png", png("dyn"))
        w(mod / "Source" / "G.cs", 'class G { string P(string n) => "Things/A/Dyn/" + n; }')
        # the owner keep on the 'kept' picture
        kept_sha = hashlib.sha256(files["kept"].read_bytes()).hexdigest()
        w(tmp / "ledger" / "events" / "OWNER.jsonl",
          json.dumps({**A.owner_keep_ruling(kept_sha, owner_said="keep this one"), "ts": "2026-10-26T00:00:00"}) + "\n")

        sheet_sha = hashlib.sha256(files["onsheet"].read_bytes()).hexdigest()
        shadow_sha = hashlib.sha256(files["shadowed"].read_bytes()).hexdigest()
        lonely_sha = hashlib.sha256(files["lonely_si"].read_bytes()).hexdigest()

        def run(*args):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = R.main(["--item", "SELFTEST_ITEM", *args])
            return rc, buf.getvalue()

        # no readable sheet snapshot: the sheet check is blind, so nothing is cleared
        rc, out = run("--apply", str(files["dryrun"]))
        check(rc != 0 and "UNMEASURED" in out and files["dryrun"].is_file(),
              "no review-sheet snapshot readable: UNMEASURED, nothing retired")
        w(tmp / "sheets" / "s_2026-10-01.snapshot.json",
          json.dumps({"rows": {"R": {"columns": {"A": {"south": sheet_sha}, "B": {"single": shadow_sha},
                                                 "C": {"single": lonely_sha}}}}}))

        # a picture shown on a review sheet leaves by his ruling there, not as an orphan
        rc, out = run("--apply", str(files["onsheet"]))
        check(rc != 0 and "SHEET" in out and files["onsheet"].is_file(),
              "--apply: a picture on a review-sheet snapshot is refused and stays in the mod")

        def events():
            return [json.loads(x) for f in sorted((tmp / "ledger" / "events").glob("*.jsonl"))
                    for x in f.read_text().splitlines() if x]

        # dry run touches nothing
        before = events()
        dry_sha = A.sha256_file(files["dryrun"])
        rc, out = run(str(files["dryrun"]))
        check(rc == 0 and "WOULD" in out and files["dryrun"].is_file() and not (tmp / "retired").exists(),
              "dry run reports WOULD and moves nothing")
        check(not A.store_has(dry_sha) and events() == before,
              "dry run neither archives the picture nor appends a ledger event")

        # a shadowed stand-in on a sheet: nothing draws it and the store keeps the sheet's bytes, so it retires
        rc, out = run("--apply", str(files["shadowed"]))
        check(rc == 0 and "SHEET" not in out and not files["shadowed"].exists() and A.store_has(shadow_sha)
              and files["shadowed_twin"].read_bytes() == png("our-render"),
              "--apply: a shadowed stand-in on a sheet retires (bytes in the store, our render untouched)")
        rc, out = run("--apply", str(files["lonely_si"]))
        check(rc != 0 and "SHEET" in out and files["lonely_si"].is_file(),
              "--apply: a stand-in with no twin on a sheet is still refused as SHEET")

        # owner-kept: refused both ways, file untouched, no copy anywhere
        rc, out = run(str(files["kept"]))
        check(rc != 0 and "KEPT" in out, "dry run: an owner-kept picture is refused (non-zero exit)")
        rc, out = run("--apply", str(files["kept"]))
        check(rc != 0 and files["kept"].is_file() and files["kept"].read_bytes() == png("kept"),
              "--apply: an owner-kept picture is refused and stays byte-identical in the mod")

        # still-named files are refused
        for k, why in (("named", "Defs texPath"), ("version", "1.6/Defs (LoadFolders) texPath"),
                       ("staged", "Staged/ mod tree texPath"), ("face_north", "facing set named by its base path"),
                       ("face_northm", "facing mask (_northm) of a drawn base path"),
                       ("face_m", "mask (_m) of a drawn base path"),
                       ("rand_a", "Graphic_Random folder"), ("dyn", "C# folder-prefix literal")):
            rc, out = run("--apply", str(files[k]))
            check(rc != 0 and files[k].is_file() and "READ" in out, f"refused, still named by a {why}")

        # --covers: the old picture of a second mod that hides the picture he kept
        def twin(name, base, cover):
            rel = Path("Textures") / "Things" / "A" / f"{name}.png"
            return w(mod / rel, base), w(tmp / "src" / "RimU" / "Patches" / rel, cover)

        kept_base, old_cover = twin("named", png("kept"), png("old-cover"))
        rc, out = run("--apply", str(old_cover))
        check(rc != 0 and "READ" in out and old_cover.is_file(), "without --covers a covering twin is refused as READ")
        rc, out = run("--covers", str(old_cover))
        check(rc == 0 and "WOULD" in out and old_cover.is_file(), "--covers dry run reports WOULD and moves nothing")
        rc, out = run("--covers", "--apply", str(old_cover))
        check(rc == 0 and not old_cover.exists() and A.store_has(hashlib.sha256(png("old-cover")).hexdigest())
              and kept_base.read_bytes() == png("kept"),
              "--covers --apply: the covering picture goes to the store, the picture he kept stays")
        _, lone = twin("lone", png("x"), png("y"))
        (mod / "Textures" / "Things" / "A" / "lone.png").unlink()
        unkept_base, over_unkept = twin("unkept", png("unkept-base"), png("y2"))
        _, same = twin("same", png("kept"), png("kept"))
        kept_cover = twin("keptcover", png("kept"), png("kept-cover"))[1]
        w(tmp / "ledger" / "events" / "OWNER2.jsonl", json.dumps({**A.owner_keep_ruling(
            hashlib.sha256(png("kept-cover")).hexdigest(), owner_said="keep this one"), "ts": "2026-10-26T00:00:00"}) + "\n")
        def live(m, name, data, ts, prev=None):
            return json.dumps({"type": "live", "id": f"{m}{name}{ts}", "mod": f"src/{m}", "rel": f"Things/A/{name}.png",
                               "sha": hashlib.sha256(data).hexdigest(), "prev": prev, "reason": "artpipe-collect",
                               "ts": ts}) + "\n"

        newer_base, older_cover = twin("newer", png("newer-base"), png("older-cover"))
        w(tmp / "ledger" / "events" / "LIVE.jsonl",
          live("RimU/Patches", "newer", png("older-cover"), "2026-10-04T00:00:00-07:00")
          + live("RimX/ModA", "newer", png("newer-base"), "2026-10-19T00:00:00-07:00")
          + live("RimX/ModA", "unkept", png("unkept-base"), "2026-10-04T00:00:00-07:00")
          + live("RimU/Patches", "unkept", png("y2"), "2026-10-19T00:00:00-07:00"))
        rc, out = run("--covers", "--apply", str(older_cover))
        check(rc == 0 and not older_cover.exists() and newer_base.is_file(),
              "--covers --apply: a cover older than the base mod's picture goes, the newer picture stays")
        for f, why in ((lone, "no twin in another mod"), (over_unkept, "a twin that is older and that he did not keep"),
                       (same, "a twin with the same bytes"), (kept_cover, "a cover that he kept itself")):
            rc, out = run("--covers", "--apply", str(f))
            check(rc != 0 and f.is_file(), f"--covers refuses {why}")

        # --copy-of: a second copy goes when the named mod holds the same bytes at the same path, and only then
        base_of = "src/RimX/ModA"
        rc, out = run("--copy-of", base_of, "--apply", str(over_unkept))
        check(rc != 0 and "other bytes" in out and over_unkept.is_file(), "--copy-of refuses a picture with other bytes")
        rc, out = run("--copy-of", base_of, "--apply", str(lone))
        check(rc != 0 and "no picture" in out and lone.is_file(), "--copy-of refuses a picture that the named mod lacks")
        rc, out = run("--copy-of", "src/RimU/Patches", "--apply", str(same))
        check(rc != 0 and "itself" in out and same.is_file(), "--copy-of refuses the picture as its own copy")
        rc, out = run("--copy-of", base_of, "--apply", str(same))
        check(rc != 0 and same.is_file(), "--copy-of refuses a picture he kept while the ledger knows no other live slot of it")
        base2, same2 = twin("same2", png("two of one"), png("two of one"))
        rc, out = run("--copy-of", base_of, "--apply", str(same2))
        check(rc == 0 and not same2.exists() and base2.is_file(), "--copy-of retires the second copy and leaves the first")

        # A manual replacement cannot inherit an older picture's ledger timestamp.
        _, replaced = twin("manual", png("manual-base"), png("replacement"))
        w(tmp / "ledger" / "events" / "MANUAL.jsonl",
          live("RimU/Patches", "manual", png("original-cover"), "2026-10-04T00:00:00-07:00")
          + live("RimX/ModA", "manual", png("manual-base"), "2026-10-19T00:00:00-07:00"))
        rc, out = run("--covers", "--apply", str(replaced))
        check(rc != 0 and "NO TWIN" in out and replaced.is_file(),
              "--covers refuses a replacement whose bytes do not match the older ledger entry")

        # A failed archive must leave the original and ledger intact.

        before = events()
        archive_failure = files["archive_failure"]
        with patch.object(A, "store_put_file", side_effect=A.Refused("planted archive failure")) as put:
            rc, out = run("--apply", str(archive_failure))
        check(put.call_count == 1 and rc != 0 and "planted archive failure" in out
              and archive_failure.is_file() and archive_failure.read_bytes() == png("archive_failure")
              and events() == before,
              "failed archive leaves the original bytes and ledger intact")

        # the true orphan is retired through the art store, never just deleted
        data = files["orphan"].read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        rc, out = run("--apply", str(files["orphan"]))
        check(rc == 0 and not files["orphan"].exists(), "an orphan is removed from the mod")
        check(not (tmp / "retired").exists() and not list(tmp.rglob("retired-trees")),
              "no copy is parked in a retired-trees folder")
        check(A.store_has(sha), "the bytes are archived in the art store")
        check(any(e.get("type") == "live" and e.get("sha") is None and e.get("prev") == sha for e in events()),
              "a live event with sha None records the retire")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    print("ALL PASS" if not FAILS else f"{len(FAILS)} FAIL")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
