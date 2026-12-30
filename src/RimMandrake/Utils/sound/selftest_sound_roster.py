#!/usr/bin/env python3
"""selftest_sound_roster.py — one test per promise of design/specs/2026-12-19-sound-roster/boundary.md.

Each test builds a throwaway git repo with two mods and a byte store under a temp dir and drives the CLI
(`roster.main`) the way an agent does. No network, no game, no real store.
"""
import contextlib
import io
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import roster  # noqa: E402

HAND_XML = """<?xml version="1.0" encoding="utf-8"?>
<Defs>
  <!-- the hand call -->
  <SoundDef>
    <defName>RT_Hand_Call</defName>
    <context>MapOnly</context>
    <subSounds><li><grains><li Class="AudioGrain_clip"><clipPath>Hand/CALL_A</clipPath></li></grains>
      <volumeRange><min>25</min><max>30</max></volumeRange></li></subSounds>
  </SoundDef>
  <SoundDef>
    <defName>RT_Vanilla</defName>
    <subSounds><li><grains><li Class="AudioGrain_Clip"><clipPath>Pawn/Thing</clipPath></li></grains></li></subSounds>
  </SoundDef>
  <SoundDef>
    <defName>RT_Folder</defName>
    <subSounds><li><grains><li Class="AudioGrain_Folder"><clipFolderPath>Hand/Many</clipFolderPath></li></grains>
    </li></subSounds>
  </SoundDef>
  <SoundDef>
    <defName>RT_Layered</defName>
    <subSounds><li><grains><li Class="AudioGrain_Clip"><clipPath>Hand/call_a</clipPath></li></grains></li>
      <li><grains><li Class="AudioGrain_Clip"><clipPath>Pawn/Tail</clipPath></li></grains></li></subSounds>
  </SoundDef>
  <SoundDef Abstract="True"><defName>RT_Base</defName></SoundDef>
  <!-- <SoundDef><defName>RT_Commented</defName></SoundDef> -->
</Defs>
"""


def mkwav(path: Path, freq: float, n=800):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000)
        w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * freq * i / 8000)))
                               for i in range(n)))
    return path


class Fx:
    """A fixture repo: src/RimTest/ModA (hand-written defs and clips), src/RimTest/ModB (empty), a store, files."""

    def __init__(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="soundroster_"))
        self.repo = self.tmp / "repo"
        a = self.repo / "src/RimTest/ModA"
        (a / "Defs/SoundDefs").mkdir(parents=True)
        (a / "Defs/SoundDefs/Hand.xml").write_text(HAND_XML, encoding="utf-8")
        mkwav(a / "Sounds/Hand/call_a.wav", 440)
        mkwav(a / "Sounds/Hand/Many/m1.wav", 300)
        mkwav(a / "Sounds/Hand/Many/m2.wav", 310)
        (self.repo / "src/RimTest/ModB/About").mkdir(parents=True)
        (self.repo / "src/RimTest/ModB/About/About.xml").write_text("<ModMetaData/>", encoding="utf-8")
        self.files = self.tmp / "in"
        self.f1 = mkwav(self.files / "one.wav", 500)
        self.f2 = mkwav(self.files / "two.wav", 600)
        self.f1copy = self.files / "one_copy.wav"
        shutil.copyfile(self.f1, self.f1copy)
        git = ["git", "-C", str(self.repo)]
        subprocess.run(git + ["init", "-q"], check=True)
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "fx"], check=True)
        os.environ.update(SOUND_REPO=str(self.repo), SOUND_DB=str(self.repo / "infrastructure/sound"),
                          SOUNDSTORE=str(self.tmp / "store"), SOUND_NOW="2026-12-19T00:00:00-0800",
                          SOUND_GAME=str(self.tmp / "no_game"))   # never the real install

    @property
    def db(self):
        return self.repo / "infrastructure/sound"

    def need(self, nid):
        return json.loads((self.db / "needs" / f"{nid}.json").read_text(encoding="utf-8"))

    def sha(self, p):
        return roster.sha_file(Path(p))

    def tree(self, root=None):
        root = Path(root or self.repo)
        return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.glob("**/*"))
                if p.is_file() and ".git" not in p.parts}

    def done(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


def cli(*args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = roster.main([str(a) for a in args])
    return rc, buf.getvalue().splitlines()


def basic(fx):
    """A roster need in ModB with two candidates, one locked."""
    assert cli("need", "add", "RT_New", "--family", "droid", "--mod", "src/RimTest/ModB")[0] == 0
    assert cli("add", "RT_New", fx.f1, fx.f2, "--origin", "generated", "--source", "fx")[0] == 0
    assert cli("lock", "RT_New", fx.sha(fx.f1)[:8], "--why", "test")[0] == 0


# ---- one test per promise ------------------------------------------------------------------------------------------
def t_deterministic_record():
    outs = []
    for _ in range(2):
        fx = Fx()
        try:
            basic(fx)
            cli("scan-defs", fx.repo / "src/RimTest/ModA")
            outs.append(fx.tree(fx.db))
        finally:
            fx.done()
    assert outs[0] == outs[1], "same commands gave different record files"
    n = json.loads(outs[0]["needs/RT_New.json"])
    assert list(n) == sorted(n) and n["cands"] == sorted(n["cands"])
    lines = outs[0]["samples.jsonl"].decode().splitlines()
    assert [json.loads(x)["id"] for x in lines] == sorted(json.loads(x)["id"] for x in lines)


def t_content_addressed():
    fx = Fx()
    try:
        cli("need", "add", "RT_New")
        rc, out = cli("add", "RT_New", fx.f1, fx.f1copy, "--origin", "owned")
        assert rc == 0
        sid = fx.sha(fx.f1)
        assert fx.need("RT_New")["cands"] == [sid]
        assert len((fx.db / "samples.jsonl").read_text().splitlines()) == 1
        assert (fx.tmp / "store" / sid[:2] / f"{sid}.wav").is_file()
    finally:
        fx.done()


def t_new_file_names_origin():
    fx = Fx()
    try:
        cli("need", "add", "RT_New")
        before = fx.tree(fx.tmp)
        rc, out = cli("add", "RT_New", fx.f1)
        assert rc == 2 and len(out) == 1 and out[0].startswith("REFUSED ORIGIN?") and "--origin" in out[0], out
        assert fx.tree(fx.tmp) == before, "a refused add wrote something"
    finally:
        fx.done()


def t_lock_adds_candidate():
    fx = Fx()
    try:
        cli("need", "add", "RT_New")
        rc, out = cli("lock", "RT_New", fx.f2, "--origin", "generated")
        n = fx.need("RT_New")
        assert rc == 0 and n["cands"] == [fx.sha(fx.f2)] and n["lock"] == [fx.sha(fx.f2)], (out, n)
        cli("need", "add", "RT_New2")
        rc, out = cli("lock", "RT_New2", fx.sha(fx.f2)[:8])
        n2 = fx.need("RT_New2")
        assert rc == 0 and n2["cands"] == [fx.sha(fx.f2)] and n2["lock"] == [fx.sha(fx.f2)], (out, n2)
    finally:
        fx.done()


def t_lock_records_authority():
    fx = Fx()
    try:
        basic(fx)
        cli("lock", "RT_New", fx.sha(fx.f2)[:8], "--per-ruling", "RULE_X", "--why", "fits")
        lb = fx.need("RT_New")["lock_by"]
        assert lb == {"per_ruling": "RULE_X", "why": "fits", "at": "2026-12-19T00:00:00-0800"}, lb
        rc, _ = cli("lock", "RT_New", fx.sha(fx.f1)[:8])
        assert rc == 0 and fx.need("RT_New")["lock_by"] == {"why": "none given", "at": "2026-12-19T00:00:00-0800"}
    finally:
        fx.done()


def t_rm_keeps_sample():
    fx = Fx()
    try:
        basic(fx)
        cli("need", "add", "RT_Other")
        cli("add", "RT_Other", fx.sha(fx.f1)[:8])
        sid = fx.sha(fx.f1)
        rc, out = cli("rm", "RT_New", sid[:8])
        n = fx.need("RT_New")
        assert rc == 0 and sid not in n["cands"] and n["lock"] == [] and "lock changed" in out[0], (out, n)
        assert sid in (fx.db / "samples.jsonl").read_text()
        assert (fx.tmp / "store" / sid[:2] / f"{sid}.wav").is_file()
        assert fx.need("RT_Other")["cands"] == [sid]
    finally:
        fx.done()


def t_mv_keeps_history():
    fx = Fx()
    try:
        basic(fx)
        rc, out = cli("need", "mv", "RT_New", "RT_Renamed")
        assert rc == 0 and not (fx.db / "needs/RT_New.json").exists()
        assert fx.need("RT_Renamed")["was"] == ["RT_New"]
        rc, out = cli("show", "RT_New")
        assert rc == 0 and "RT_Renamed" in out[0], out
    finally:
        fx.done()


def t_case_clash_refused():
    fx = Fx()
    try:
        cli("need", "add", "RT_New")
        rc, out = cli("need", "add", "rt_new")
        assert rc == 2 and "CASE CLASH" in out[0], out
        assert not (fx.db / "needs/rt_new.json").exists()
    finally:
        fx.done()


def t_status_derived():
    fx = Fx()
    try:
        cli("need", "add", "RT_Empty")
        cli("need", "add", "RT_Open"); cli("add", "RT_Open", fx.f2, "--origin", "generated")
        basic(fx)
        cli("need", "add", "RT_Stand", "--mod", "src/RimTest/ModB")
        cli("lock", "RT_Stand", "vanilla:clip:Pawn/Thing")
        st = lambda: {ln.split()[1]: ln.split()[0] for ln in cli("ls")[1][:-1]}  # noqa: E731
        assert st() == {"RT_Empty": "EMPTY", "RT_Open": "OPEN", "RT_New": "UNPUBLISHED", "RT_Stand": "UNPUBLISHED"}
        cli("publish", "--apply")
        assert st() == {"RT_Empty": "EMPTY", "RT_Open": "OPEN", "RT_New": "LOCKED", "RT_Stand": "STANDIN"}
        assert all("status" not in fx.need(n) for n in ("RT_Empty", "RT_New"))
    finally:
        fx.done()


def t_terse_output():
    fx = Fx()
    try:
        basic(fx)
        cli("need", "add", "RT_Two")
        rc, out = cli("ls")
        assert len(out) == 3 and out[-1].startswith("needs 2:"), out
        rc, out = cli("show", "RT_New")
        assert len(out) == 3 and out[1].startswith("* "), out
        rc, out = cli("lock", "RT_New", fx.sha(fx.f2)[:8])
        assert len(out) == 1, out
    finally:
        fx.done()


def t_publish_writes_the_lock():
    fx = Fx()
    try:
        basic(fx)
        rc, out = cli("need", "add", "RT_Slash", "--mod", "src/RimTest/ModB/", "--desc", "blaster -- heavy")
        assert rc == 0 and fx.need("RT_Slash")["mod"] == "src/RimTest/ModB", (rc, out)
        rc, out = cli("lock", "RT_Slash", fx.sha(fx.f2)[:8], "--why", "test")
        assert rc == 0, out
        rc, out = cli("publish", "--apply")
        sid = fx.sha(fx.f1)
        m = fx.repo / "src/RimTest/ModB"
        clip = m / f"Sounds/SoundRoster/RT_New/RT_New_{sid[:8]}.wav"
        doc = m / "Defs/SoundDefs/SoundRoster/RT_New.xml"
        doc_slash = m / "Defs/SoundDefs/SoundRoster/RT_Slash.xml"
        assert rc == 0 and clip.is_file() and fx.sha(clip) == sid and doc.is_file() and doc_slash.is_file(), out
        assert ET.parse(doc).findtext("SoundDef/defName") == "RT_New"
        assert ET.parse(doc_slash).findtext("SoundDef/defName") == "RT_Slash"
        t = doc.read_text()
        assert "<defName>RT_New</defName>" in t and f"<clipPath>SoundRoster/RT_New/RT_New_{sid[:8]}</clipPath>" in t
        rc, out = cli("publish", "--apply")
        assert rc == 0 and out[-1].startswith("publish: 0 file(s)") and doc_slash.is_file(), out
        rc, out = cli("need", "set", "RT_Slash", "mod=/tmp")
        assert rc == 2 and "NO MOD" in out[0], out
    finally:
        fx.done()


def t_publish_patches_hand():
    fx = Fx()
    try:
        cli("scan-defs", fx.repo / "src/RimTest/ModA")
        hand = fx.repo / "src/RimTest/ModA/Defs/SoundDefs/Hand.xml"
        before = hand.read_bytes()
        old = fx.need("RT_Hand_Call")["lock"]
        assert cli("publish", "--apply")[1][-1].startswith("publish: 0 file(s)")
        cli("lock", "RT_Hand_Call", fx.f2, "--origin", "generated")
        rc, out = cli("publish", "--apply")
        patch = fx.repo / "src/RimTest/ModA/Patches/SoundRoster/RT_Hand_Call.xml"
        assert rc == 0 and patch.is_file(), out
        assert 'Defs/SoundDef[defName="RT_Hand_Call"]/subSounds/li/grains' in patch.read_text()
        assert (fx.repo / f"src/RimTest/ModA/Sounds/SoundRoster/RT_Hand_Call/RT_Hand_Call_{fx.sha(fx.f2)[:8]}.wav").is_file()
        assert hand.read_bytes() == before
        cli("lock", "RT_Hand_Call", *old)
        rc, out = cli("publish", "--apply")
        assert rc == 0 and not patch.exists() and not (fx.repo / "src/RimTest/ModA/Sounds/SoundRoster").exists(), out
        assert hand.read_bytes() == before
    finally:
        fx.done()


def t_publish_deletes_unowned():
    fx = Fx()
    try:
        basic(fx)
        cli("publish", "--apply")
        b = fx.repo / "src/RimTest/ModB"
        stray = b / "Sounds/SoundRoster/RT_Gone/x.wav"
        mkwav(stray, 100)
        keep = b / "Sounds/Other/keep.wav"
        mkwav(keep, 120)
        rc, out = cli("publish", "--apply")
        assert not stray.exists() and keep.exists(), out
        cli("need", "mv", "RT_New", "RT_Moved")
        cli("need", "set", "RT_Moved", "mod=src/RimTest/ModA")
        rc, out = cli("publish", "--apply")
        assert rc == 0 and not (b / "Sounds/SoundRoster").exists() and not (b / "Defs/SoundDefs/SoundRoster").exists()
        assert (fx.repo / "src/RimTest/ModA/Defs/SoundDefs/SoundRoster/RT_Moved.xml").is_file()
        cli("need", "rm", "RT_Moved")
        cli("publish", "--apply")
        assert not (fx.repo / "src/RimTest/ModA/Defs/SoundDefs/SoundRoster").exists() and keep.exists()
    finally:
        fx.done()


def t_publish_dry_run_writes_nothing():
    fx = Fx()
    try:
        basic(fx)
        before = fx.tree()
        rc, out = cli("publish")
        assert fx.tree() == before and any(x.startswith("WOULD WRITE") for x in out), out
    finally:
        fx.done()


def t_publish_refuses_clash():
    fx = Fx()
    try:
        basic(fx)
        cli("need", "add", "RT_Hand_Call", "--mod", "src/RimTest/ModB")
        cli("lock", "RT_Hand_Call", fx.f2, "--origin", "generated")
        for ok_id in ("RT_Base", "RT_Commented"):
            cli("need", "add", ok_id, "--mod", "src/RimTest/ModB")
            cli("lock", ok_id, fx.sha(fx.f2)[:8])
        rc, out = cli("publish", "--apply")
        assert rc == 1 and any(x.startswith("CLASH RT_Hand_Call src/RimTest/ModA/Defs/SoundDefs/Hand.xml") for x in out)
        assert not any("CLASH RT_Base" in x or "CLASH RT_Commented" in x for x in out), out
        b = fx.repo / "src/RimTest/ModB"
        assert not (b / "Defs/SoundDefs/SoundRoster/RT_Hand_Call.xml").exists()
        assert (b / "Defs/SoundDefs/SoundRoster/RT_New.xml").is_file()
        assert (b / "Defs/SoundDefs/SoundRoster/RT_Base.xml").is_file()
        assert (b / "Defs/SoundDefs/SoundRoster/RT_Commented.xml").is_file()
    finally:
        fx.done()


def t_no_bytes_named():
    fx = Fx()
    try:
        basic(fx)
        sid1, sid2 = fx.sha(fx.f1), fx.sha(fx.f2)
        assert cli("publish", "--apply")[0] == 0
        # Bytes missing from store, still in the mod's published file -> publish succeeds
        (fx.tmp / "store" / sid1[:2] / f"{sid1}.wav").unlink()
        rc, out = cli("publish", "--apply")
        assert rc == 0 and not any(x.startswith("NOBYTES") for x in out), out
        # Lock to another sample whose bytes are missing -> NOBYTES, existing published files stay intact
        m = fx.repo / "src/RimTest/ModB"
        old_clip = m / f"Sounds/SoundRoster/RT_New/RT_New_{sid1[:8]}.wav"
        old_doc = m / "Defs/SoundDefs/SoundRoster/RT_New.xml"
        old_doc_bytes = old_doc.read_bytes()
        cli("lock", "RT_New", sid2[:8])
        (fx.tmp / "store" / sid2[:2] / f"{sid2}.wav").unlink()
        rc, out = cli("publish", "--apply")
        assert rc == 1 and f"NOBYTES RT_New {sid2[:8]}" in out, out
        assert old_clip.is_file() and old_doc.is_file(), "NOBYTES removed existing published files"
        assert old_doc.read_bytes() == old_doc_bytes, "NOBYTES overwrote existing published def"
        # Unpublished need with missing bytes -> NOBYTES, nothing written for it
        cli("need", "add", "RT_Unpub", "--mod", "src/RimTest/ModB")
        cli("lock", "RT_Unpub", sid2[:8])
        rc, out = cli("publish", "--apply")
        assert rc == 1 and f"NOBYTES RT_Unpub {sid2[:8]}" in out, out
        assert not (m / "Defs/SoundDefs/SoundRoster/RT_Unpub.xml").exists()
    finally:
        fx.done()


def t_no_media_named():
    fx = Fx()
    try:
        cli("scan-defs", fx.repo / "src/RimTest/ModA")
        cli("lock", "RT_Hand_Call", fx.f2, "--origin", "generated")
        assert cli("publish", "--apply")[0] == 0
        patch = fx.repo / "src/RimTest/ModA/Patches/SoundRoster/RT_Hand_Call.xml"
        clip = fx.repo / f"src/RimTest/ModA/Sounds/SoundRoster/RT_Hand_Call/RT_Hand_Call_{fx.sha(fx.f2)[:8]}.wav"
        patch_bytes, clip_bytes = patch.read_bytes(), clip.read_bytes()
        cli("lock", "RT_Vanilla", fx.sha(fx.f2)[:8])
        m1 = "src/RimTest/ModA/Sounds/Hand/Many/m1.wav"
        subprocess.run(["git", "-C", str(fx.repo), "update-index", "--skip-worktree", m1], check=True)
        (fx.repo / m1).unlink()   # tracked by git, left off disk by sparse checkout
        rc, out = cli("publish", "--apply")
        assert rc == 1 and [x for x in out if x.startswith("NOMEDIA")] == [x for x in out if x.startswith(
            "NOMEDIA src/RimTest/ModA: 1 audio files")] and len([x for x in out if x.startswith("NOMEDIA")]) == 1, out
        assert patch.read_bytes() == patch_bytes and clip.read_bytes() == clip_bytes, "NOMEDIA altered existing hand files"
        assert sorted(p.name for p in patch.parent.iterdir()) == ["RT_Hand_Call.xml"]
    finally:
        fx.done()


def t_left_out_media_is_published():
    fx = Fx()
    try:
        basic(fx)
        assert cli("publish", "--apply")[0] == 0
        sid1 = fx.sha(fx.f1)
        clip = f"src/RimTest/ModB/Sounds/SoundRoster/RT_New/RT_New_{sid1[:8]}.wav"
        git = ["git", "-C", str(fx.repo)]
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["update-index", "--skip-worktree", clip], check=True)   # what a slim clone does
        (fx.repo / clip).unlink()
        rc, out = cli("check")
        assert rc == 0 and out[-1].startswith("check: 0 fault(s)"), out
        assert cli("show", "RT_New")[1][0].startswith("LOCKED"), cli("show", "RT_New")[1]
        before = fx.tree()
        rc, out = cli("publish", "--apply")
        assert rc == 0 and fx.tree() == before and not any(x.startswith(("WROTE", "DELETED")) for x in out), out
        # slim clone with no local store bytes for the locked clip: git's skip-worktree copy still counts as published
        store1 = fx.tmp / "store" / sid1[:2] / f"{sid1}.wav"
        store1.unlink()
        rc, out = cli("check")
        assert rc == 0 and out[-1].startswith("check: 0 fault(s)"), out
        rc, out = cli("publish", "--apply")
        assert rc == 0 and not any(x.startswith(("NOBYTES", "WROTE", "DELETED")) for x in out), out
        shutil.copyfile(fx.f1, store1)
        # a tracked clip missing from disk without --skip-worktree (normal full-clone deletion) is unpublished
        subprocess.run(git + ["update-index", "--no-skip-worktree", clip], check=True)
        rc, out = cli("check")
        assert rc == 1 and f"UNPUBLISHED {clip}" in out, out
        subprocess.run(git + ["update-index", "--skip-worktree", clip], check=True)
        # the clip is no longer wanted, but it is not on the disk: named, never passed over
        cli("lock", "RT_New", fx.sha(fx.f2)[:8])
        rc, out = cli("check")
        assert rc == 1 and f"STRAY {clip}" in out, out
        rc, out = cli("publish", "--apply")
        assert rc == 1 and any(x.startswith(f"NOT DELETED {clip}") for x in out) and f"DELETED {clip}" not in out, out
        # git keeps other bytes under the name of the locked sample
        cli("lock", "RT_New", sid1[:8])
        shutil.copyfile(fx.f2, fx.repo / clip)
        subprocess.run(git + ["update-index", "--no-skip-worktree", clip], check=True)
        subprocess.run(git + ["add", clip], check=True)
        subprocess.run(git + ["update-index", "--skip-worktree", clip], check=True)
        (fx.repo / clip).unlink()
        rc, out = cli("check")
        assert rc == 1 and f"UNPUBLISHED {clip}" in out, out
    finally:
        fx.done()


def t_check_finds_faults():
    fx = Fx()
    try:
        basic(fx)
        rc, out = cli("check")
        assert rc == 1 and any(x.startswith("UNPUBLISHED src/RimTest/ModB/") for x in out), out
        cli("publish", "--apply")
        # Unlocked sample without store bytes is counted, not listed as a fault
        sid2 = fx.sha(fx.f2)
        (fx.tmp / "store" / sid2[:2] / f"{sid2}.wav").unlink()
        rc, out = cli("check")
        assert rc == 0 and out[-1].startswith("check: 0 fault(s)") and "1 without bytes" in out[-1], out
        # Publish faults (such as CLASH) are reported by check and fail it
        cli("need", "add", "RT_Hand_Call", "--mod", "src/RimTest/ModB")
        cli("lock", "RT_Hand_Call", fx.sha(fx.f1)[:8])
        rc, out = cli("check")
        assert rc == 1 and any(x.startswith("CLASH RT_Hand_Call src/RimTest/ModA/Defs/SoundDefs/Hand.xml")
                               for x in out), out
        stray = fx.repo / "src/RimTest/ModB/Patches/SoundRoster/RT_X.xml"
        stray.parent.mkdir(parents=True)
        stray.write_text("<Patch/>")
        p = fx.db / "needs/RT_New.json"
        n = json.loads(p.read_text())
        n["cands"].append("1" * 64)
        n["lock"] = ["0" * 64]
        p.write_text(json.dumps(n))
        p.rename(fx.db / "needs/RT_WrongName.json")
        rc, out = cli("check")
        assert rc == 1 and any(x.startswith("LOCK NOT CAND RT_New 00000000") for x in out), out
        assert any(x.startswith("NO SAMPLE RT_New 11111111") for x in out), out
        assert any(x.startswith("FILE NAME RT_WrongName.json holds id RT_New") for x in out), out
        assert any(x.startswith("STRAY src/RimTest/ModB/Patches/SoundRoster/RT_X.xml") for x in out), out
    finally:
        fx.done()


def t_union_duplicate_folds():
    fx = Fx()
    try:
        basic(fx)
        sp = fx.db / "samples.jsonl"
        lines = sp.read_text().splitlines()
        dup = json.loads(lines[0])
        dup["source"] = ""
        dup["note"] = "from the other clone"
        sp.write_text("\n".join(lines + [json.dumps(dup)]) + "\n")
        r = roster.Roster()
        rec = r.samples[dup["id"]]
        assert len(r.samples) == len(lines) and rec["note"] == "from the other clone" and rec["source"] == "fx", rec
        cli("need", "add", "RT_Touch")
        cli("add", "RT_Touch", dup["id"][:8])
        assert len(sp.read_text().splitlines()) == len(lines)
    finally:
        fx.done()


def t_samples_rewrite_keeps_its_mode():
    fx = Fx()
    try:
        basic(fx)
        sp = fx.db / "samples.jsonl"
        for mode in (0o755, 0o644):
            sp.chmod(mode)
            before = sp.read_bytes()
            f = mkwav(fx.files / f"mode{mode}.wav", 100 + mode)
            assert cli("add", "RT_New", f, "--origin", "owned")[0] == 0
            assert sp.read_bytes() != before and sp.stat().st_mode & 0o777 == mode, oct(sp.stat().st_mode)
    finally:
        fx.done()


def t_scan_defs_imports():
    fx = Fx()
    try:
        rc, out = cli("scan-defs", fx.repo / "src/RimTest/ModA")
        assert rc == 0 and "4 defs, 4 new needs" in out[-1], out
        a = fx.repo / "src/RimTest/ModA/Sounds/Hand"
        n = fx.need("RT_Hand_Call")
        assert n["home"] == "hand" and n["lock"] == [fx.sha(a / "call_a.wav")], n   # CALL_A matched without case
        assert fx.need("RT_Vanilla")["lock"] == ["vanilla:clip:Pawn/Thing"]
        assert fx.need("RT_Folder")["lock"] == sorted([fx.sha(a / "Many/m1.wav"), fx.sha(a / "Many/m2.wav")])
        assert not (fx.db / "needs/RT_Base.json").exists()
        before = fx.tree(fx.db)
        rc, out = cli("scan-defs", fx.repo / "src/RimTest/ModA")
        assert fx.tree(fx.db) == before and "0 new needs, 0 new candidates, 0 locks" in out[-1], out
        # Re-scanning a hand need that already has a lock keeps its lock
        cli("lock", "RT_Hand_Call", fx.f2, "--origin", "generated", "--why", "custom")
        rc, out = cli("scan-defs", fx.repo / "src/RimTest/ModA")
        assert rc == 0 and fx.need("RT_Hand_Call")["lock"] == [fx.sha(fx.f2)] and "0 locks" in out[-1], out
    finally:
        fx.done()


def fake_decoder(bad=()):
    """Stands in for the browser: every clip decodes except the sample ids in `bad`."""
    def dec(store, rels):
        return {rel: ({"ok": False, "err": "code 4 DEMUXER_ERROR"} if any(b in rel for b in bad)
                      else {"ok": True, "dur": 0.1}) for rel in rels}
    return dec


def page_files(fx, name="roster"):
    store = (fx.tmp / "store").resolve()
    return store, store / f"{name}.html", store / f"{name}.decisions.json", store / f"{name}.prereview.json"


def items_of(page):
    m = re.search(r'<script id="ITEMS" type="application/json">(.*?)</script>', page.read_text(), re.S)
    return json.loads(m.group(1).replace("<\\/", "</"))


def t_page_plays_from_a_file():
    fx = Fx()
    old = roster.decode_in_browser
    try:
        roster.decode_in_browser = fake_decoder()
        basic(fx)
        cli("scan-defs", fx.repo / "src/RimTest/ModA")
        rc, out = cli("page", "--by", "seat:TEST")
        store, page, dec, rec = page_files(fx)
        assert rc == 0 and page.is_file() and dec.is_file() and rec.is_file(), out
        items = items_of(page)
        srcs = [it["snd"]["src"] for it in items if it["snd"]["src"]]
        assert len(srcs) == 6, srcs   # RT_New 2 + call_a + m1 + m2 + the layered def's call_a; vanilla has no player
        for s in srcs:
            assert not s.startswith(("/", "file:", "..")) and ":" not in s, s
            f = page.parent / s
            assert not f.is_symlink() and f.is_file() and store in f.resolve().parents, s
        new = [it for it in items if it["id"].startswith("RT_New|")]
        assert [it["prefill"] for it in new] == ["lock", "pass"] and new[0]["snd"]["locked"], new
        sys.path.insert(0, str(roster.HERE.parent / "art"))
        import nonart_sheet
        import prereview
        ok, msg = nonart_sheet.verify(page, dec)
        assert ok, msg
        ok, msg = prereview.verify(page)
        assert ok, msg
        assert any("serve_gated.py" in ln for ln in out), out
    finally:
        roster.decode_in_browser = old
        fx.done()


def _page_drops_what_does_not_play():
    fx = Fx()
    old = roster.decode_in_browser
    try:
        basic(fx)
        bad = fx.sha(fx.f2)
        roster.decode_in_browser = fake_decoder(bad=(bad,))
        rc, out = cli("page", "--by", "seat:TEST")
        store, page, dec, rec = page_files(fx)
        ids = [it["id"] for it in items_of(page)]
        assert f"RT_New|{bad}" not in ids and f"RT_New|{fx.sha(fx.f1)}" in ids, ids
        r = json.loads(rec.read_text())
        assert [d["row"] for d in r["dropped"]] == [f"RT_New|{bad}"] and "DEMUXER" in r["dropped"][0]["why"], r
        assert "1 dropped" in r["caught"], r["caught"]

        def blind(store, rels):
            raise RuntimeError("chromium would not start")
        roster.decode_in_browser = blind
        (store / "decoded.json").unlink()
        rec.unlink()
        rc, out = cli("page", "--by", "seat:TEST")
        assert rc == 1 and not rec.exists() and any("COULD NOT LOOK" in ln for ln in out), out
    finally:
        roster.decode_in_browser = old
        fx.done()


def t_page_is_servable():
    fx = Fx()
    old = roster.decode_in_browser
    try:
        roster.decode_in_browser = fake_decoder()
        basic(fx)
        cli("page", "--by", "seat:TEST")
        store, page, dec, rec = page_files(fx)
        doc = json.loads(dec.read_text())
        a, b = f"RT_New|{fx.sha(fx.f1)}", f"RT_New|{fx.sha(fx.f2)}"
        doc["decisions"][b]["decision"] = "lock"
        doc["decisions"][b]["note"] = "the brighter one"
        doc["decisions"]["RT_Gone|abc"] = {"decision": "lock", "prefill": "pass", "note": ""}
        dec.write_text(json.dumps(doc))
        rc, out = cli("page", "--by", "seat:TEST")
        assert rc == 0 and any(ln.startswith("GONE ") and "RT_Gone|abc" in ln for ln in out), out
        d = json.loads(dec.read_text())["decisions"]
        assert d[b]["decision"] == "lock" and d[b]["note"] == "the brighter one", d
        assert d[a]["decision"] == "lock" and "RT_Gone|abc" not in d, d
        cli("lock", "RT_New", fx.sha(fx.f2)[:8], "--why", "t")      # his pick enacted another way: a's pre-fill moves
        cli("page", "--by", "seat:TEST")
        d2 = json.loads(dec.read_text())["decisions"]
        assert d2[a]["decision"] == "pass" and d2[b]["decision"] == "lock", d2
        sys.path.insert(0, str(roster.HERE.parent / "art"))
        import nonart_sheet
        ok, msg = nonart_sheet.verify(page, dec)
        assert ok, msg
    finally:
        roster.decode_in_browser = old
        fx.done()


IMA_STEPS = roster.IMA_STEPS
IMA_INDEX = [-1, -1, -1, -1, 2, 4, 6, 8]


def ima_wav(path: Path, pcm, rate=8000, block=256, ch=1):
    """An IMA ADPCM (format 0x11) mono or stereo WAV of interleaved `pcm`, by a plain reference encoder."""
    nframes = len(pcm) // ch
    tracks = [pcm[c::ch] for c in range(ch)]
    spb = (block - 4 * ch) * 2 // ch + 1
    data, recon = b"", []
    for k in range(0, nframes, spb):
        hdr, ch_bytes, ch_recon = b"", [], []
        for c in range(ch):
            chunk = tracks[c][k:k + spb]
            pred, idx = chunk[0], 0
            hdr += struct.pack("<hBB", pred, idx, 0)
            rec = [pred]
            nibs = []
            for x in chunk[1:] + [chunk[-1]] * (spb - len(chunk)):
                step = IMA_STEPS[idx]
                d, n = x - pred, 0
                if d < 0:
                    n, d = 8, -d
                diff = step >> 3
                if d >= step:
                    n |= 4; d -= step; diff += step
                if d >= step >> 1:
                    n |= 2; d -= step >> 1; diff += step >> 1
                if d >= step >> 2:
                    n |= 1; diff += step >> 2
                pred = max(-32768, min(32767, pred - diff if n & 8 else pred + diff))
                idx = max(0, min(88, idx + IMA_INDEX[n & 7]))
                nibs.append(n)
                rec.append(pred)
            ch_bytes.append(bytes(nibs[i] | (nibs[i + 1] << 4) for i in range(0, len(nibs), 2)))
            ch_recon.append(rec)
        out = hdr
        for pos in range(0, len(ch_bytes[0]), 4):
            for c in range(ch):
                out += ch_bytes[c][pos:pos + 4]
        data += out
        recon += [s for frame in zip(*ch_recon) for s in frame]
    fmt = struct.pack("<HHIIHHHH", 0x11, ch, rate, rate * block // spb, block, 4, 2, spb)
    _riff(path, fmt, data, nframes)
    return recon[:nframes * ch]


MS_COEF = [(256, 0), (512, -256), (0, 0), (192, 64), (240, 0), (460, -208), (392, -232)]
MS_ADAPT = [230, 230, 230, 230, 307, 409, 512, 614, 768, 614, 512, 409, 307, 230, 230, 230]


def ms_wav(path: Path, pcm, rate=8000, block=256, ch=1):
    """An MS ADPCM (format 2) mono or stereo WAV of interleaved `pcm`, by a plain reference encoder."""
    nframes = len(pcm) // ch
    tracks = [pcm[c::ch] for c in range(ch)]
    spb = (block - 7 * ch) * 2 // ch + 2
    preds = [1, 3][:ch]
    data, recon = b"", []
    for k in range(0, nframes, spb):
        chunks = [t[k:k + spb] for t in tracks]
        chunks = [c + [c[-1]] * (spb - len(c)) for c in chunks]
        s2 = [c[0] for c in chunks]
        s1 = [c[1] for c in chunks]
        delta = [16] * ch
        out = bytes(preds) + struct.pack(f"<{ch}h", *delta) + struct.pack(f"<{ch}h", *s1) + struct.pack(f"<{ch}h", *s2)
        recon += s2 + s1
        nibs = []
        for i in range(2, spb):
            for c in range(ch):
                c1, c2 = MS_COEF[preds[c]]
                pred = (s1[c] * c1 + s2[c] * c2) >> 8
                n = max(-8, min(7, round((chunks[c][i] - pred) / delta[c])))
                new = max(-32768, min(32767, pred + n * delta[c]))
                s2[c], s1[c] = s1[c], new
                delta[c] = max(16, (MS_ADAPT[n & 15] * delta[c]) >> 8)
                nibs.append(n & 15)
                recon.append(new)
        out += bytes((nibs[i] << 4) | nibs[i + 1] for i in range(0, len(nibs), 2))
        data += out
    ext = struct.pack("<HH", spb, len(MS_COEF)) + b"".join(struct.pack("<hh", a, b) for a, b in MS_COEF)
    fmt = struct.pack("<HHIIHHH", 2, ch, rate, rate * block // spb, block, 4, len(ext)) + ext
    _riff(path, fmt, data, nframes)
    return recon[:nframes * ch]


def _riff(path, fmt, data, nsamples):
    path.parent.mkdir(parents=True, exist_ok=True)
    fact = struct.pack("<I", nsamples)
    body = b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt + b"fact" + struct.pack("<I", 4) + fact \
        + b"data" + struct.pack("<I", len(data)) + data + (b"\0" if len(data) % 2 else b"")
    path.write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)


def t_listen_copy_decodes_adpcm():
    tmp = Path(tempfile.mkdtemp(prefix="soundadpcm_"))
    try:
        left = [int(9000 * math.sin(2 * math.pi * 440 * i / 8000) + 3000 * math.sin(2 * math.pi * 97 * i / 8000))
                for i in range(3000)]
        right = [int(8000 * math.sin(2 * math.pi * 660 * i / 8000) - 2500 * math.sin(2 * math.pi * 131 * i / 8000))
                 for i in range(3000)]
        stereo = [s for pair in zip(left, right) for s in pair]
        for ch, pcm in ((1, left), (2, stereo)):
            for make in (ima_wav, ms_wav):
                tag = f"{make.__name__}_ch{ch}"
                src, dest = tmp / f"{tag}.wav", tmp / f"{tag}_pcm.wav"
                recon = make(src, pcm, ch=ch)
                assert roster.listen_copy(src, dest), tag
                with wave.open(str(dest)) as w:
                    assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (ch, 2, 8000), tag
                    got = list(struct.unpack(f"<{w.getnframes() * ch}h", w.readframes(w.getnframes())))
                assert len(got) == len(pcm), (tag, len(got))
                assert got == recon, (tag, "decoder differs from the encoder's reconstruction",
                                      [i for i, (a, b) in enumerate(zip(got, recon)) if a != b][:5])
                err = math.sqrt(sum((a - b) ** 2 for a, b in zip(got, pcm)) / len(pcm))
                assert err < 2000, (tag, err)    # the signal's rms is ~6000; a wrong mirror is noise
        no = tmp / "no.wav"
        assert not roster.listen_copy(mkwav(tmp / "pcm.wav", 300), no) and not no.exists(), "PCM needs no listen copy"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _page_plays_adpcm_through_a_listen_copy():
    fx = Fx()
    old = roster.decode_in_browser
    try:
        pcm = [int(9000 * math.sin(2 * math.pi * 440 * i / 8000)) for i in range(2000)]
        adp = fx.files / "adpcm.wav"
        ima_wav(adp, pcm)
        sid = fx.sha(adp)

        def dec(store, rels):      # the browser: no ADPCM, every PCM file plays
            return {rel: ({"ok": False, "err": "code 4 "} if rel.startswith(sid[:2] + "/") else {"ok": True, "dur": 0.25})
                    for rel in rels}
        roster.decode_in_browser = dec
        cli("need", "add", "RT_Adpcm", "--mod", "src/RimTest/ModB")
        cli("add", "RT_Adpcm", adp, "--origin", "owned")
        rc, out = cli("page", "--by", "seat:TEST")
        store, page, decp, rec = page_files(fx)
        it = [i for i in items_of(page) if i["id"] == f"RT_Adpcm|{sid}"]
        assert rc == 0 and it and it[0]["snd"]["src"] == f"listen/{sid}.wav", (out, it)
        assert (store / "listen" / f"{sid}.wav").is_file()
        r = json.loads(rec.read_text())
        assert "listen copy" in r["rows"][f"RT_Adpcm|{sid}"]["note"] and not r["dropped"], r
    finally:
        roster.decode_in_browser = old
        fx.done()


def t_page_looks_before_he_does():
    _page_drops_what_does_not_play()
    _page_plays_adpcm_through_a_listen_copy()


def t_page_says_what_plays_it():
    fx = Fx()
    old = roster.decode_in_browser
    try:
        roster.decode_in_browser = fake_decoder()
        basic(fx)
        b = fx.repo / "src/RimTest/ModB"
        (b / "Defs/ThingDefs").mkdir(parents=True)
        (b / "Defs/ThingDefs/Gun.xml").write_text(
            "<Defs><ThingDef><defName>RT_Gun</defName><verbs><li><soundCast>RT_New</soundCast></li></verbs>"
            "</ThingDef></Defs>", encoding="utf-8")
        (b / "Source").mkdir()
        (b / "Source/Bang.cs").write_text('var s = DefDatabase<SoundDef>.GetNamed("RT_Quiet");', encoding="utf-8")
        (b / "Source/DefOf.cs").write_text("public static SoundDef RT_Hush; // RT_Hush2 in a comment is a word too",
                                           encoding="utf-8")
        cli("need", "add", "RT_Hush"); cli("add", "RT_Hush", fx.f2, "--origin", "generated")
        cli("need", "add", "RT_Quiet"); cli("add", "RT_Quiet", fx.f2, "--origin", "generated")
        cli("need", "add", "RT_Lone"); cli("add", "RT_Lone", fx.f1, "--origin", "generated")
        cli("need", "set", "RT_Lone", "desc=its own words")
        cli("need", "add", "RT_Unused", "--mod", "src/RimTest/ModB")
        cli("lock", "RT_Unused", fx.f1, "--origin", "generated")
        cli("need", "set", "RT_New", "param.sustainStartSound=RT_Unused")
        assert cli("publish", "--apply")[0] == 0
        assert cli("scan-defs", fx.repo / "src/RimTest/ModA")[0] == 0
        cli("page", "--by", "seat:TEST")
        store, page, dec, rec = page_files(fx)
        heads = {it["group"]: it["snd"]["need"]["desc"] for it in items_of(page) if "need" in it["snd"]}
        assert heads["RT_New"] == "Played by ThingDef RT_Gun (soundCast)", heads
        assert heads["RT_Quiet"] == "Played from C#: src/RimTest/ModB/Source/Bang.cs", heads
        assert heads["RT_Hush"] == "Played from C#: src/RimTest/ModB/Source/DefOf.cs", heads
        assert heads["RT_Lone"] == "its own words", heads
        assert heads["RT_Unused"].startswith("Nothing under src/ names this sound") and "vanilla" in heads["RT_Unused"], heads
        assert heads["RT_Folder"].startswith("Nothing under src/ names this sound"), heads
        assert fx.need("RT_New")["desc"] == "", "the page wrote its derived line into the record"
    finally:
        roster.decode_in_browser = old
        fx.done()


def t_page_plays_vanilla_from_the_game():
    fx = Fx()
    old = roster.decode_in_browser
    try:
        roster.decode_in_browser = fake_decoder()
        game = fx.tmp / "game"
        (game / "Data/Royalty").mkdir(parents=True)
        one, two = fx.f1.read_bytes(), fx.f2.read_bytes()
        with zipfile.ZipFile(game / "Assets.zip", "w") as z:
            z.writestr("Resources/Sounds/Pawn/Thing.ogg", one)
            z.writestr("Resources/Sounds/Pawn/Tail.ogg", one)
        with zipfile.ZipFile(game / "Data/Royalty/Assets.zip", "w") as z:
            z.writestr("Sounds/Pawn/Tail.ogg", two)                    # a later pack wins, as in the game
            z.writestr("Sounds/Hand/Many/a.ogg", one)
            z.writestr("Sounds/Hand/Many/Deeper/b.ogg", two)
        os.environ["SOUND_GAME"] = str(game)
        cli("scan-defs", fx.repo / "src/RimTest/ModA")
        cli("need", "add", "RT_VFolder"); cli("add", "RT_VFolder", "vanilla:folder:Hand/Many")
        cli("need", "add", "RT_VMissing"); cli("add", "RT_VMissing", "vanilla:clip:Not/There")
        cli("need", "add", "RT_VOne"); cli("add", "RT_VOne", "vanilla:folder:Pawn/Thing")   # 1.7 Core Tick_Tiny
        rc, out = cli("page", "--by", "seat:TEST")
        store, page, dec, rec = page_files(fx)
        it = {i["id"]: i for i in items_of(page)}
        r = json.loads(rec.read_text())
        thing = it["RT_Vanilla|vanilla:clip:Pawn/Thing"]["snd"]
        assert thing["src"].startswith("listen/vanilla/") and (store / thing["src"]).read_bytes() == one, thing
        tail = it["RT_Layered|vanilla:clip:Pawn/Tail"]["snd"]
        assert (store / tail["src"]).read_bytes() == two, "the later pack must win"
        many = it["RT_VFolder|vanilla:folder:Hand/Many"]["snd"]
        assert many["src"] and len(many["alt"]) == 1, many
        assert (store / it["RT_VOne|vanilla:folder:Pawn/Thing"]["snd"]["src"]).read_bytes() == one, \
            "a folder path that names one file is that file, as the game's own Tick_Tiny def plays it"
        assert r["rows"]["RT_Vanilla|vanilla:clip:Pawn/Thing"]["verdict"] == "OK", r["rows"]
        miss = it["RT_VMissing|vanilla:clip:Not/There"]["snd"]
        assert not miss["src"] and r["rows"]["RT_VMissing|vanilla:clip:Not/There"]["verdict"] == "FLAG", miss
        assert rc == 0, out
    finally:
        roster.decode_in_browser = old
        fx.done()


def t_enact_applies_picks():
    fx = Fx()
    try:
        basic(fx)
        cli("need", "add", "RT_Alone"); cli("lock", "RT_Alone", fx.f2, "--origin", "generated", "--why", "keep")
        cli("need", "add", "RT_Omitted"); cli("lock", "RT_Omitted", fx.sha(fx.f1)[:8], "--why", "keep")
        before_alone, before_omitted = fx.need("RT_Alone"), fx.need("RT_Omitted")
        s1, s2 = fx.sha(fx.f1), fx.sha(fx.f2)
        dec = fx.tmp / "roster.decisions.json"
        dec.write_text(json.dumps({"sheetId": "roster", "decisions": {
            f"RT_New|{s1}": {"decision": "pass", "prefill": "lock", "note": ""},
            f"RT_New|{s2}": {"decision": "lock", "prefill": "pass", "note": "brighter"},
            f"RT_Alone|{s2}": {"decision": "lock", "prefill": "lock", "note": ""},
            f"RT_Omitted|{s1}": {"decision": "pass", "prefill": "lock", "note": ""}}}))
        rc, out = cli("enact", dec)
        n = fx.need("RT_New")
        assert rc == 0 and n["lock"] == [s2], out
        assert n["lock_by"]["sheet"].startswith("infrastructure/sound/decisions/")
        assert (fx.repo / n["lock_by"]["sheet"]).read_bytes() == dec.read_bytes()
        assert fx.need("RT_Alone") == before_alone, "an unchanged lock was rewritten"
        assert fx.need("RT_Omitted") == before_omitted, "a need with no Lock row was unlocked"
        assert any(ln.startswith("NOTE RT_New") and "brighter" in ln for ln in out), out
        assert any("LEFT RT_Omitted" in ln for ln in out), out
    finally:
        fx.done()


def main():
    tests = [t_deterministic_record, t_content_addressed, t_new_file_names_origin, t_lock_adds_candidate,
             t_lock_records_authority, t_rm_keeps_sample, t_mv_keeps_history, t_case_clash_refused,
             t_status_derived, t_terse_output, t_publish_writes_the_lock, t_publish_patches_hand,
             t_publish_deletes_unowned, t_publish_dry_run_writes_nothing, t_publish_refuses_clash,
             t_no_bytes_named, t_no_media_named, t_left_out_media_is_published, t_check_finds_faults, t_union_duplicate_folds,
             t_samples_rewrite_keeps_its_mode,
             t_scan_defs_imports, t_page_plays_from_a_file, t_page_is_servable, t_page_looks_before_he_does,
             t_listen_copy_decodes_adpcm, t_page_says_what_plays_it,
             t_page_plays_vanilla_from_the_game, t_enact_applies_picks]
    fails = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except Exception as e:   # noqa: BLE001 - every failure is printed and counted
            fails += 1
            print(f"FAIL {t.__name__}: {type(e).__name__}: {e}")
    print(f"{len(tests) - fails}/{len(tests)} passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
