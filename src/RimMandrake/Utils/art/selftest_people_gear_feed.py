#!/usr/bin/env python3
"""Selftest of people_gear_feed.py, worn_gear_redraw.py and carried_gear_redraw.py: which donor art is owed, their order, the
rows, and the fit of one drawing to a body outline. Offline, no queue, no model. Exit 0 all pass, 1 a failure."""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import carried_gear_redraw as C  # noqa: E402
import item_icon_redraw as I  # noqa: E402
import people_art_rounds as R  # noqa: E402
import people_gear_feed as F  # noqa: E402
import species_heads_redraw as D  # noqa: E402
import worn_gear_redraw as W  # noqa: E402

FAILS = []


def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  {info}"))
    if not ok:
        FAILS.append(name)


def disc(n, cx, cy, rx, ry, v=0.7):
    y, x = np.mgrid[0:n, 0:n]
    im = np.zeros((n, n, 4), np.float32)
    im[..., :3] = v
    im[..., 3] = (((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1).astype(np.float32)
    return im


def main() -> int:
    heads = [s for s in D.sets() if s["module"] == "head"]
    gear = W.slots()
    donor_heads, donor_gear, arms = heads[:3], gear[:3], C.slots()
    with (patch.object(F, "donor_heads", lambda: donor_heads), patch.object(F, "donor_gear", lambda: donor_gear),
          patch.object(F, "donor_weapons", lambda: arms[:2]), patch.object(F.R, "owed", lambda: []), patch.object(F, "undescribed", lambda: []), patch.object(F, "donor_items", lambda: [])):
        owed = F.owed(set())
        check("every donor head, worn set and weapon is owed", len(owed) == 8, len(owed))
        check("a tick files whole sets, never more drawings than it has room for",
              [F.jobs(F.within(owed, n)) for n in (0, 2, 3, 8, 19, 20, 99)] == [0, 0, 3, 6, 19, 20, 20],
              [F.jobs(F.within(owed, n)) for n in (0, 2, 3, 8, 19, 20, 99)])
        first = donor_gear[0]
        filed = {f"{W.job_base(first, 4)}_south", f"{D.job_base(donor_heads[0], 1)}_east"}
        ids = [r["id"] for r in F.owed(filed)]
        check("a set with a job of any round is not filed again (the judge refiles its own)", len(ids) == 6
              and not any(i.startswith((f"wgear_{first['slot']}_v", D.job_base(donor_heads[0], 1))) for i in ids), ids)
    longer = [s for s in gear if any(o["slot"].startswith(s["slot"] + "_") for o in gear)]
    check("a slot name that starts another's is not taken for it", all(
        not F.is_filed(W.job_base(s, 1), {f"{W.job_base(o, 1)}_south" for o in gear if o is not s}) for s in longer), longer)

    # what the real mod owes right now: every row is one the queue takes
    rows = F.owed(set())
    words = [r["id"] for r in rows if any(w in (r["prompt"] + r["style_notes"]).lower()
                                          for w in ("black outline", "keyline", "three facings"))]
    check("no row carries words the queue refuses", not words, words)
    check("rows have unique ids and a target", len({r["id"] for r in rows}) == len(rows)
          and all((r.get("target_def") or r.get("no_subject")) and r["install_to"].endswith(".png") for r in rows))
    check("no Tusken slot and none of our own sets is ever owed",
          not [r["id"] for r in rows if "usken" in r["install_to"] or "DesertWraps" in r["install_to"]])
    check("priority falls with reach", [r["priority"] for r in rows if r["id"].startswith("wgear_")]
          == sorted(r["priority"] for r in rows if r["id"].startswith("wgear_")))

    other = F.uncovered()
    check("donor people art that no driver draws is counted, so the feeder never calls it nothing", sum(other.values()) > 100
          and any(k.startswith("Droidworks/OuterRim/Building") for k in other) and "Droidworks/OuterRim/Droid/B1/Body" not in other and not any("Bestiary" in k for k in other), other)

    # items: one drawing per item, and the piles are laid from copies of it
    items = I.slots()
    named = {s["slot"]: s for s in items}
    check("every item of ours that the driver owes has words, no beast's and no weapon's picture is among them",
          len(items) > 150 and not I.undescribed() and not any("Bestiary" in s["mod"] for s in items)
          and not {(s["mod"], s["tex"]) for s in items} & {(s["mod"], s["tex"]) for s in arms}, (len(items), I.undescribed()))
    said = {t: k for k, t in I.TEXT.items()}
    lost = set(said.values()) - {said[I.text_for(s["key"])] for s in items if I.text_for(s["key"])}
    check("every item text is used by an item: a general text never hides a named one", not lost, lost)
    with patch.object(F, "donor_items", lambda: items[:3]):
        fed = [r for r in F.owed(set()) if r["id"].startswith(I.PREFIX)]
    check("the feed files one drawing for a whole pile", len(fed) == 3 and F.jobs(fed) == 3 and len(items[0]["pics"]) == 3, [r["id"] for r in fed])
    with tempfile.TemporaryDirectory() as td:
        q = Path(td)
        for st in F.STATES:
            (q / st).mkdir()
        (q / "pending" / f"{I.job_base(items[0], 1)}.json").write_text("{}")
        (q / "done" / f"{I.job_base(items[1], 2)}.json").write_text("{}")
        (q / "failed" / f"{I.job_base(items[2], 1)}.manifest.json").write_text("{}")
        qids = F.queue_ids(q)
        with patch.object(F, "donor_items", lambda: items[:3]):
            left = [r["id"] for r in F.owed(qids) if r["id"].startswith(I.PREFIX)]
        check("queue_ids reads queued item jobs across queue states and omits them from owed",
              {I.job_base(items[0], 1), I.job_base(items[1], 2)} <= qids and left == [I.job_base(items[2], 1)], (qids, left))
    covered = {k: n for k, n in other.items() if "Consumables" in k or "droidtech" in k or "droidarmor" in k}
    check("what the item driver draws is no longer called uncovered", not covered, covered)
    crystal, medpac = named["Lightsaber_crystal_1"], named["Medpacs_medpac"]
    check("a tinted item is asked for in neutral grey, another in its own colours",
          "neutral greys" in I.prompt_for(crystal) and "natural colour" not in I.prompt_for(crystal) and "natural colour" in I.prompt_for(medpac))
    unit = disc(512, 256, 256, 120, 90)
    whole = [I.pile(unit, n) for n in range(1, 7)]
    area = [float((p[..., 3] > 0.5).sum()) for p in whole]
    check("a pile of more units covers more ground and is never cut off", area[0] < area[1] < area[2] and all(
        p.shape == unit.shape and not p[[0, -1], :, 3].any() and not p[:, [0, -1], 3].any() for p in whole), area)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        for d in ("renders", "fit", "specs"):
            (root / d).mkdir()
        col = disc(512, 256, 256, 120, 90)
        col[..., :3] = (0.9, 0.25, 0.3)
        im_u8 = (col * 255 + 0.5).astype(np.uint8)
        for s in (crystal, medpac):
            Image.fromarray(im_u8).save(root / "renders" / f"{I.job_base(s, 1)}.png")
        with (patch.object(I, "data", return_value=root),
              patch.object(W, "vanilla", lambda _rel, size=512: np.zeros((size, size, 4), np.float32)),
              contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
            spec_rc = I.main(["spec", "--round", "1", crystal["slot"], medpac["slot"]])
        c_sp = json.loads((root / "specs" / f"{I.PREFIX}{crystal['slot']}.spec.json").read_text())
        m_sp = json.loads((root / "specs" / f"{I.PREFIX}{medpac['slot']}.spec.json").read_text())
        c_px = np.asarray(Image.open(c_sp["images"]["single"]).convert("RGBA"))
        c_vis = c_px[c_px[..., 3] > 128, :3]
        c_grey = len(c_vis) > 0 and int((c_vis.max(axis=1).astype(int) - c_vis.min(axis=1).astype(int)).max()) <= 1
        m_px = np.asarray(Image.open(m_sp["images"]["single"]).convert("RGBA"))
        m_vis = m_px[m_px[..., 3] > 128, :3]
        m_col = len(m_vis) > 0 and int((m_vis.max(axis=1).astype(int) - m_vis.min(axis=1).astype(int)).max()) > 50
        m_dir = Path(m_sp["images"]["single"]).parent
        now = {t: D.sha(I.picture(medpac, t)) for t in medpac["pics"]}
        with patch.object(W, "donor_shas", lambda: set(now.values())):
            m_plan = I.install_plan(medpac, m_sp)
        check("item spec fits tinted single and multi-pile items, writes scale sheets, and round-trips install_plan",
              spec_rc == 0 and c_sp["template"] == "item" and c_sp["module"] == "single" and c_sp["tinted"] is True
              and set(c_sp["images"]) == {"single", "scale"} and all(Path(p).is_file() for p in c_sp["images"].values())
              and set(c_sp["pictures"]) == {"p0.png"} and c_grey
              and m_sp["template"] == "item" and m_sp["module"] == "pile" and m_sp["tinted"] is False
              and set(m_sp["images"]) == {"single", "scale"} and all(Path(p).is_file() for p in m_sp["images"].values())
              and set(m_sp["pictures"]) == {f"p{i}.png" for i in range(len(medpac["pics"]))} and m_col
              and m_plan == [(f"{t}.png", m_dir / f"p{i}.png") for i, t in enumerate(medpac["pics"])],
              (spec_rc, c_sp, m_sp, c_grey, m_col, m_plan))
    with tempfile.TemporaryDirectory() as td:
        names = ["south"] + [f"p{i}" for i in range(3)]
        for n in names:
            (Path(td) / f"{n}.png").write_bytes(n.encode())
        sp = dict(images=dict(single=str(Path(td) / "p0.png")), pictures={f"p{i}.png": D.sha(Path(td) / f"p{i}.png") for i in range(3)})
        now = {t: D.sha(I.picture(medpac, t)) for t in medpac["pics"]}
        with patch.object(W, "donor_shas", lambda: {now[t] for t in medpac["pics"][1:]}), patch.object(I, "data", lambda: Path(td)):
            plan = I.install_plan(medpac, sp)
        check("each donor picture gets the pile of its count; a picture that is no donor's stays",
              plan == [(f"{t}.png", Path(td) / f"p{i + 1}.png") for i, t in enumerate(medpac["pics"][1:])], plan)
        old = Path(td) / "fit" / medpac["slot"] / "v1"
        old.mkdir(parents=True)
        (old / "p0.png").write_bytes(I.picture(medpac, medpac["pics"][0]).read_bytes())
        with patch.object(W, "donor_shas", lambda: set()), patch.object(I, "data", lambda: Path(td)):
            plan = I.install_plan(medpac, sp)
        check("a later round replaces the picture that an earlier round of ours put there", plan == [(f"{medpac['pics'][0]}.png", Path(td) / "p0.png")], plan)
        (Path(td) / "p2.png").write_bytes(b"changed")
        try:
            I.install_plan(medpac, sp)
            check("an item picture changed after its verdict is refused", False)
        except ValueError:
            check("an item picture changed after its verdict is refused", True)

    # the rounds: what is drawn is judged once, what is sent back is refiled once, an accepted set is left alone
    ids = {x: {n: [f"{x}_v{n}"] for n in (1, 2, 3)} for x in "abcdefg"}
    row = lambda d, run="run1": dict(decision=d, run=run, at="t")  # noqa: E731
    said = {("b", 1): row("REGEN"), ("c", 1): row("REGEN"), ("d", 1): row("ACCEPT"), ("e", 1): row("REGEN"),
            ("f", 3): row("ESCALATE"), ("g", 3): row("REGEN")}
    drawn = {"a_v1", "b_v1", "c_v1", "d_v1", "d_v2", "e_v1", "e_v2", "f_v3", "g_v3"}
    check("a ruling names a drawn round or keeps the old picture; anything else is no ruling",
          [R.pick_of(x, [1, 3]) for x in ('{"pick": "r3", "why": "x"}', 'So: {"pick": "keep", "why": "x"}', '{"pick": "r2"}',
                                          "r3 is best", "")] == [3, 0, None, None, None])
    spent = {("s", 3): dict(decision="REGEN", run="x", at="1")}
    check("a set sent back after its last round is listed for a ruling, not dropped",
          R.plan({"s": {1: ["a"], 2: ["b"], 3: ["c"]}}, spent, {"a", "b", "c"}, {"a", "b", "c"})[2] == ["s"])
    with tempfile.TemporaryDirectory() as td:
        q = Path(td)
        for d in ("pending", "failed", "_requeued_manifests"):
            (q / d).mkdir()
        for j, why in (("cut", "worker_error"), ("again", "worker_error"), ("ban", "banned_output")):
            (q / "failed" / f"{j}.json").write_text("{}")
            (q / "failed" / f"{j}.manifest.json").write_text(json.dumps({"worker_status": why}))
        (q / "failed" / "no.json").write_text("{}")
        (q / "failed" / "no.manifest.json").write_text(json.dumps({"worker_status": "worker_error", "worker_self_report": {
            "note": "Your request was rejected by the safety system."}}))
        for j in ("again", "no"):       # both had their second try; the refusal is still named
            (q / "_requeued_manifests" / f"{j}.manifest.json").write_text("{}")
        out = subprocess.run([sys.executable, "-c", R.REQUEUE, td, "cut", "again", "ban", "no", "gone"], capture_output=True, text=True)
        check("a drawing that failed without a picture is asked for once more, never twice, never over a ban or a refusal",
              out.stdout.split() == ["cut", "REFUSED:no"] and [x.name for x in (q / "pending").iterdir()] == ["cut.json"]
              and (q / "_requeued_manifests" / "cut.manifest.json").is_file()
              and (q / "failed" / "again.json").is_file() and (q / "failed" / "ban.json").is_file(), out)
    # the image service refused a round: the set never waits for it, it goes to a ruling over what is drawn
    two = {"d": {1: ["d1"], 2: ["d2"], 3: ["d3"]}, "e": {1: ["e1"], 2: ["e2"], 3: ["e3"]}, "f": {1: ["f1"], 2: ["f2"], 3: ["f3"]}}
    back = {("d", 1): dict(decision="REGEN", at="1", run="r")}
    got = R.plan(two, back, {"d1", "f1"}, {"d1", "d2", "e1", "f1", "f2"}, denied={"d2", "e1", "f2"})
    check("a set whose next round the image service refused goes to a ruling", got[2] == ["d", "e"] and not got[1], got)
    check("and a round that is drawn is judged first", got[0] == [("f", 1)], got)
    got = R.plan(ids, said, drawn, drawn | {"c_v2"})
    check("rounds: judge the new drawings, refile the refused once, list the escalated",
          got[:3] == ([("a", 1), ("e", 2)], [("b", 2, "run1")], ["f", "g"]), got)
    check("rounds: a set that an earlier run accepted and nobody installed is installed", got[3] == [("d", "run1")], got)

    # rounds: HOLD_ERROR never strands a set; refused rounds do not re-enter judge; worn refusal never sends a head fix;
    # non-zero install exit codes are caught even without 'NOT INSTALLED' in stdout
    with tempfile.TemporaryDirectory() as td:
        runs = Path(td) / "runs"
        (runs / "weap_r1").mkdir(parents=True)
        (runs / "weap_r1" / "decisions.jsonl").write_text("\n".join([
            json.dumps(dict(subject="weap_a", candidate="r1", decision="HOLD_ERROR", at="2026-12-20T00:00:00+00:00")),
            json.dumps(dict(subject="weap_b", candidate="r1", decision="REGEN", at="2026-12-20T00:00:00+00:00")),
        ]) + "\n")
        v = R.verdicts(runs)
        check("rounds: HOLD_ERROR does not mark a round decided in verdicts()",
              ("weap_a", 1) not in v and ("weap_b", 1) in v, v)
        hold_ids = {"weap_a": {n: [f"weap_a_v{n}"] for n in (1, 2, 3)}}
        check("rounds: a set whose last run ended HOLD_ERROR is re-queued to judge",
              R.plan(hold_ids, v, {"weap_a_v1"}, {"weap_a_v1"})[0] == [("weap_a", 1)],
              R.plan(hold_ids, v, {"weap_a_v1"}, {"weap_a_v1"}))
        ref_ids = {x: {n: [f"{x}_v{n}"] for n in (1, 2, 3)} for x in ("h", "z")}
        got_ref = R.plan(ref_ids, {}, {"h_v1", "z_v3"}, {"h_v1", "h_v2", "z_v3"}, refused={("z", 3)})
        check("rounds: a set with a newer round filed is not re-judged, and a round-3 refusal escalates",
              got_ref[0] == [] and got_ref[2] == ["z"], got_ref)
        worn_dir = Path(td) / "worn_data"
        (worn_dir / "specs").mkdir(parents=True)
        worn_kind = R.Kind("worn", "worn_gear_redraw.py", lambda: [], lambda s: s, lambda s, n: [], lambda: worn_dir)
        filed_calls = []
        def fake_subproc(argv, **_kw):
            filed_calls.append(argv)
            return subprocess.CompletedProcess(argv, 0, "", "")
        with (patch.object(R, "KINDS", (worn_kind,)),
              patch.object(R, "ready", lambda k: ([("wgear_cloak", 1), ("wgear_vest", 3)], [], [], [])),
              patch.object(R, "spec", lambda k, todo: ([], list(todo))),
              patch.object(R, "verdicts", lambda _runs: {}),
              patch.object(R.subprocess, "run", side_effect=fake_subproc)):
            R.cmd_run(argparse.Namespace(sets=4, at_once=1, only=None))
        file_cmds = [c for c in filed_calls if "file" in c]
        file_cmd = file_cmds[0] if file_cmds else []
        fix_text = file_cmd[file_cmd.index("--fix") + 1] if "--fix" in file_cmd else ""
        check("rounds: a refused worn garment is refiled with a garment fix, never a head/skull fix",
              len(file_cmds) == 1 and any("cloak" in str(a) for a in file_cmd)
              and not any("vest" in str(a) for c in file_cmds for a in c)
              and bool(fix_text) and "head" not in fix_text.lower() and "skull" not in fix_text.lower()
              and "garment" in fix_text.lower(), (file_cmds, fix_text))
        check("rounds: a round-3 spec refusal is marked so later runs escalate instead of looping",
              (worn_dir / "specs" / "wgear_vest.r3.refused").is_file()
              and not any("vest" in str(a) for c in file_cmds for a in c),
              (list((worn_dir / "specs").iterdir()), file_cmds))
        (worn_dir / "renders").mkdir()
        for n in (1, 2, 3):
            (worn_dir / "renders" / f"wgear_vest_v{n}.png").write_bytes(b"")
        ready_kind = R.Kind("worn", "worn_gear_redraw.py", lambda: ["wgear_vest"], lambda s: s,
                            lambda s, n: [f"{s}_v{n}"], lambda: worn_dir)
        with (patch.object(R.D, "queue_states", lambda qids: {j: "done" for j in qids}),
              patch.object(R.D, "RUNS", runs)):
            got_ready = R.ready(ready_kind)
        check("rounds: ready() reads the .r3.refused marker and escalates instead of re-judging",
              got_ready[0] == [] and got_ready[2] == ["wgear_vest"], got_ready)
        fail_out = "wgear_cloak 0 of 15 pictures installed\n0 set(s) installed, 1 not\n"
        with patch.object(R.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, fail_out, "")):
            bad_n = R.install(worn_kind, ["wgear_run1"])
        check("rounds: install counts a non-zero exit code even without 'NOT INSTALLED' in stdout",
              bad_n >= 1, bad_n)

    # a weapon: scaled into the shipped box at the shipped angle
    def bar(n, deg, length, width):
        y, x = np.mgrid[0:n, 0:n] - n / 2
        t = np.radians(deg)
        u, v = x * np.cos(t) - y * np.sin(t), x * np.sin(t) + y * np.cos(t)
        im = np.full((n, n, 4), 0.5, np.float32)
        im[..., 3] = (abs(u) < length / 2) & (abs(v) < width / 2)
        return im
    want = bar(256, 45, 200, 16)
    got = C.fit_picture(bar(512, 33, 300, 24), want)
    check("a long weapon drawn a little off its line is turned onto the shipped one", abs(C.axis(got[..., 3])[0] - 45) < 1.5,
          C.axis(got[..., 3]))
    b0, b1 = np.array(C.box(want[..., 3])) * 2, np.array(C.box(got[..., 3]))
    check("and fills the shipped box", abs(b0 - b1).max() <= 12, (b0, b1))
    check("a level weapon lies level and a slanted one slants", {s["slot"]: C.slanted(s) for s in arms if s["slot"] in
          ("kotorbowcaster", "kotorpistol", "vibroblade", "vibrosword")} == dict(kotorbowcaster=True, kotorpistol=False,
                                                                                vibroblade=False, vibrosword=True))
    check("no Tusken weapon is ours to draw", not [s["slot"] for s in arms if "usken" in s["tex"] or s["slot"] == "Stick"])
    check("every weapon has words", not C.undescribed(), C.undescribed())

    # the fit: any drawing takes the outline of the shipped picture, row by row
    donor = disc(256, 128, 150, 40, 80)
    drawn = disc(256, 100, 120, 90, 60)
    out = W.lay(drawn, donor[..., 3], True)
    check("a garment covers the outline it is fitted to", W.coverage(out, donor) > 0.99, W.coverage(out, donor))
    t0, b0, _, _ = W.spans(donor[..., 3])
    t1, b1, l1, r1 = W.spans(out[..., 3])
    check("and does not grow past it", abs(t1 - t0) <= 1 and abs(b1 - b0) <= 1 and (r1 - l1).max() <= 80 + 2 * W.EDGE + 3,
          (t0, t1, b0, b1, (r1 - l1).max()))
    crumbs = drawn.copy()
    crumbs[5:7, 5:7] = 1
    clean = W.without_crumbs(crumbs)
    check("detached specks go, the garment stays", clean[5, 5, 3] == 0 and (clean[..., 3] == drawn[..., 3]).all())
    hood = disc(256, 128, 128, 80, 90)
    hole = disc(256, 128, 140, 35, 45)[..., 3] > 0
    hood[hole] = 0
    solid = disc(256, 128, 128, 80, 90)
    check("the face opening of the shipped headgear stays open", W.fit_picture(solid, hood, False, "south")[140, 128, 3] < 0.01)
    notched = disc(256, 128, 130, 70, 90)
    notched[30:80, 118:138, 3] = 0             # a notch in the crown, open at the top: no face shows there
    check("a notch in the top of the shipped hat is not cut into ours", W.fit_picture(solid, notched, False, "south")[60, 128, 3] > 0.9)
    chin = solid.copy()
    chin[190:, 108:148, 3] = 0                 # the shipped helmet is notched at the chin and closed over the eyes
    check("the shipped chin notch is not cut into our closed helmet", W.fit_picture(solid, chin, False, "south")[200, 128, 3] > 0.9)
    check("no face opening is cut into the back of a head", W.fit_picture(solid, hood, False, "north")[140, 128, 3] > 0.9)
    own = solid.copy()
    own[disc(256, 128, 142, 30, 20)[..., 3] > 0] = 0
    check("headgear that shows the eyes through its own opening gets no second cut", W.fit_picture(own, hood, False, "south")[178, 128, 3] > 0.9)
    shell = np.zeros((300, 300, 4), np.float32)
    shell[50:250, 90:210] = 1
    kinked = shell.copy()
    kinked[180:190, 60:240] = 1                 # the shipped belt sticks out where our garment has none
    left = [int(np.argmax(r > 0.5)) for r in W.lay(shell, kinked[..., 3], True)[60:240, :, 3]]
    check("a narrow kink of the shipped outline does not bend our garment", max(abs(np.diff(left))) <= 2 and max(left) - min(left) <= 12,
          (max(abs(np.diff(left))), max(left) - min(left)))
    def middles(im):        # the middle line of what was fitted, per row
        _, _, le, ri = W.spans(im[..., 3])
        return (le + ri) / 2
    hilt = shell.copy()
    hilt[250:262, 195:215] = hilt[262:290, 205:225] = 1        # a hilt that hangs from one side of the shipped jacket
    for y, name in ((True, "front"), (False, "side")):
        got = W.fit_picture(shell, hilt, True, "", level=y)
        check(f"a hilt that hangs from the shipped jacket does not draw ours into a tail ({name} view)",
              np.ptp(middles(got)) <= 12 and W.spans(got[..., 3])[1] <= 255, (np.ptp(middles(got)), W.spans(got[..., 3])[1]))
    bent = np.zeros((300, 300, 4), np.float32)
    bent[50:120, 90:210] = bent[120:220, 160:210] = bent[220:250, 60:210] = 1      # a plate, a strap at its back, a loose belt
    got = W.fit_picture(shell, bent, True, "")
    wide = np.subtract(*W.spans(got[..., 3])[:1:-1])
    mid = middles(got)
    off = float(np.abs(mid - np.polyval(np.polyfit(np.arange(len(mid)), mid, 1), np.arange(len(mid)))).max())
    check("a shipped side view in loose parts does not bend ours into an S", off <= 12, off)
    check("nor squeeze its waist to a stalk", wide.min() > 0.6 * wide.max(), (wide.min(), wide.max()))
    wearer = disc(300, 150, 170, 70, 90)
    plates = np.zeros((300, 300, 4), np.float32)
    plates[90:160, 80:220] = 1                  # the shipped plates stop at the ribs
    got = W.fit_picture(shell, plates, True, "", True, wearer[..., 3])
    below = np.zeros_like(wearer)
    below[90:] = wearer[90:]
    check("a closed garment covers its wearer from the collar down", W.coverage(got, below) > 0.99, W.coverage(got, below))
    check("and starts where the shipped collar starts", abs(W.spans(got[..., 3])[0] - 90) <= 1, W.spans(got[..., 3])[0])
    check("Sith lords are drawn in colour, cloth that the game tints is not",
          W.coloured(next(s for s in gear if "Immortalus" in s["worn"])) and not W.coloured(gear[0]))

    # an install takes only the bytes the verdict judged
    with tempfile.TemporaryDirectory() as td:
        s = next(x for x in gear if x["kind"] == "head")
        d = Path(td)
        for f in D.FACINGS:
            (d / f"{f}.png").write_bytes(f.encode())
        sp = dict(images=dict(south=str(d / "south.png")), pictures={f"{f}.png": D.sha(d / f"{f}.png") for f in D.FACINGS})
        plan = W.install_plan(s, sp)
        check("a verdict installs every facing", {r for r, _ in plan} >= {f"{s['worn']}_{f}.png" for f in D.FACINGS}, plan)
        (d / "north.png").write_bytes(b"changed")
        try:
            W.install_plan(s, sp)
            check("a picture changed after its verdict is refused", False)
        except ValueError:
            check("a picture changed after its verdict is refused", True)

    # the game shows the copy of the mod that loads last, and a _west picture before a mirrored _east: an old copy hides ours
    from PIL import Image as Img
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        for m in ("Tier/Own", "Tier/Twin", "Tier/Kept"):
            (root / "src" / m / "Textures" / "gear").mkdir(parents=True)
        old, mine = Img.new("RGBA", (4, 4), (9, 9, 9, 255)), Img.new("RGBA", (4, 4), (0, 0, 0, 0))
        mine.putpixel((0, 1), (200, 0, 0, 255))
        for m, f in (("Own", "h_south"), ("Own", "h_east"), ("Own", "h_west"), ("Twin", "h_south")):
            old.save(root / "src/Tier" / m / f"Textures/gear/{f}.png")
        mine.save(root / "src/Tier/Kept/Textures/gear/h_south.png")
        for f in ("south", "east"):
            mine.save(root / f"{f}.png")
        (root / "v.json").write_text("{}")
        donor = {D.sha(root / "src/Tier/Own/Textures/gear/h_south.png")}
        done = {}

        def put(argv):
            done[(argv[1], argv[2])] = Img.open(argv[4]).convert("RGBA").copy()
            return 0
        import art
        with patch.object(W, "REPO", root), patch.object(W, "donor_shas", lambda: donor), patch.object(art, "main", put):
            ok = W.install_set("x", dict(mod="src/Tier/Own"), {}, root / "v.json",
                               lambda s, sp: [(f"gear/h_{f}.png", root / f"{f}.png") for f in ("south", "east")], False)
        check("an install also replaces the old copy that another mod holds of the same picture, and no picture that is not old",
              ok and {k for k in done if k[1].endswith("south.png")} == {("Own", "gear/h_south.png"), ("Twin", "gear/h_south.png")}, list(done))
        west = done.get(("Own", "gear/h_west.png"))
        check("and an old _west picture gets our _east picture mirrored", west is not None and west.getpixel((3, 1))[0] == 200, list(done))
    check("no old picture in the mods hides one of ours", not W.hiding(), W.hiding())

    # a pack ships as one picture for all bodies, as headgear does, but it is worn on the back
    packs = [x for x in gear if "backpack" in x["worn"] or "Jetpacks" in x["worn"]]
    check("a backpack is described, previewed and judged as a pack, never as headgear", len(packs) == 8 and all(
        x["slot"].startswith("pack_") and "headgear" not in W.prompt_for(x) and "no straps" in W.prompt_for(x)
        and W.module_of(x) == "partial" for x in packs), [(x["slot"], W.module_of(x)) for x in packs])

    # headgear covers the wearer's head to its edge: slivers of forehead and skull showed beside hats and helmets
    yy, xx = np.mgrid[0:W.CANVAS, 0:W.CANVAS]

    def oval(w, h, cx=256):
        a = np.zeros((W.CANVAS, W.CANVAS, 4), np.float32)
        a[((xx - cx) / w) ** 2 + ((yy - 256) / h) ** 2 <= 1] = 1
        return a
    skull, donor = oval(100, 100)[..., 3], oval(110, 110)
    bare = lambda im: int(((skull > 0.5) & (im[..., 3] < 0.5)).sum())
    fitted = W.onto_head({"south": oval(90, 104), "east": oval(96, 104, 246)}, {f: donor for f in D.FACINGS}, {f: skull for f in D.FACINGS})
    check("a helmet a little too narrow or too far back is made to cover the head", bare(oval(90, 104)) > 2000 and all(bare(x) < 120 for x in fitted.values()), {f: bare(x) for f, x in fitted.items()})
    snug = {"south": oval(108, 108)}
    check("headgear that covers the head stays as it is", (W.onto_head(snug, {"south": donor}, {"south": skull})["south"] == snug["south"]).all())
    cap = oval(112, 112)
    cap[:168, 226:286] = 0                     # a crown that dips in the middle: the skull looked out of it
    fitted = W.onto_head({"south": cap}, {"south": donor}, {"south": skull})["south"]
    check("the skull does not show above a dipping crown", bare(fitted) < 0.2 * bare(cap), (bare(cap), bare(fitted)))
    openface = oval(110, 110)
    openface[:, 250:] = 0
    check("an open face is no sliver: a hood is not pushed over it", (W.onto_head({"east": openface}, {"east": donor}, {"east": skull})["east"] == openface).all())

    # the game moves a pack back and scales it (wornGraphicData); a preview without that shows a good pack inside the chest
    named = {x["slot"]: x for x in packs}
    check("a pack's place comes from its def, inherited or its own",
          W.pack_place(named["pack_backpack_big"], "east") == ((-0.35, -0.05), (0.75, 0.75))
          and W.pack_place(named["pack_backpack"], "east") == ((-0.3, -0.05), (0.75, 0.75))
          and W.pack_place(named["pack_jetpack_heavy"], "east") == ((-0.35, -0.05), (0.65, 0.65))
          and W.pack_place(named["pack_backpack_big"], "south") == ((0.0, 0.0), (0.75, 0.75)),
          {n: W.pack_place(x, "east") for n, x in named.items()})
    with tempfile.TemporaryDirectory() as td:
        full = np.zeros((W.CANVAS, W.CANVAS, 4), np.uint8)
        full[156:356, 206:306] = 255
        for f in D.FACINGS:
            Image.fromarray(full).save(Path(td) / f"{f}.png")

        def person(rel, size=W.CANVAS):          # a blue body and no head
            a = np.zeros((size, size, 4), np.float32)
            if rel.startswith("Bodies"):
                a[156:356, 176:336] = (0, 0, 1, 1)
            return a
        d = Path(td) / "fit" / "pack_backpack_small" / "v1"
        d.mkdir(parents=True)
        (d / "coverage.json").write_text('{"south": 1.0}')
        with patch.object(W, "data", return_value=Path(td)):
            check("the judge is told that a pack has no straps by design", "no straps" in W.spec_for(named["pack_backpack_small"], 1)["description"])
        with patch.object(W, "vanilla", person):
            sheet = np.asarray(Image.open(W.worn_preview(named["pack_backpack_big"], {("", f): Path(td) / f"{f}.png" for f in D.FACINGS}, Path(td))).convert("RGB")).astype(int)
        cell = sheet.shape[1] // 3
        blue = lambda im: (im[..., 2] > 200) & (im[..., 0] < 60)
        south, east, north = (sheet[:, i * cell:(i + 1) * cell] for i in range(3))
        cloth = np.abs(east - (np.array(W.CLOTH) * 255)).sum(-1) < 9
        cols, body = np.where(cloth.any(0))[0], np.where(blue(east).any(0))[0]
        check("from the side the pack is on the wearer's back, over the body", len(cols) and cols[0] < body[0] - 5 and cols[-1] < cell / 2, (cols[:1], cols[-1:], body[:1]))
        check("from the front the pack is behind the wearer, from behind in front", blue(south).sum() > 1.2 * blue(north).sum(), (blue(south).sum(), blue(north).sum()))

    with tempfile.TemporaryDirectory() as td:
        for f in D.FACINGS:
            (Path(td) / f"{f}.png").write_bytes(f.encode())
        plan = W.install_plan(packs[0], dict(images=dict(south=str(Path(td) / "south.png")), pictures={f"{f}.png": D.sha(Path(td) / f"{f}.png") for f in D.FACINGS}))
        check("a pack's icon shows its outer side", dict(plan).get(packs[0]["icons"][0] + ".png") == Path(td) / "north.png", plan)

    # one set that cannot be fitted stops nobody else, and is no refusal: its drawing is not made again
    with tempfile.TemporaryDirectory() as td:
        (Path(td) / "renders").mkdir()
        bodies = [x for x in gear if x["kind"] == "body"][:3]
        for x in bodies:
            for f in D.FACINGS:
                (Path(td) / "renders" / f"{W.job_base(x, 1)}_{f}.png").write_bytes(b"x")

        def crash(slot, rnd):
            if slot is bodies[0]:
                raise ValueError("a 512 x 511 picture")
            d = Path(td) / "fit" / slot["slot"] / f"v{rnd}"
            d.mkdir(parents=True, exist_ok=True)
            (d / "coverage.json").write_text(json.dumps({"Male_south": 0.5 if slot is bodies[1] else 1.0}))
        said = io.StringIO()
        with (patch.object(W, "data", return_value=Path(td)), patch.object(W, "by_name", lambda names: bodies), patch.object(W, "fit_slot", crash),
              patch.object(W, "spec_for", lambda s, r: dict(subject=f"wgear_{s['slot']}", candidate=f"r{r}")),
              patch.object(W, "module_of", lambda s: "garment"), contextlib.redirect_stdout(said)):
            rc = W.main(["spec", "--round", "1"])
        names = [f"wgear_{x['slot']}" for x in bodies]
        check("a set that crashes the fit leaves the others their specs", rc == 1 and (Path(td) / "specs" / f"{names[2]}.spec.json").is_file(), said.getvalue())
        kind = R.Kind("worn", "x.py", None, None, None, lambda: Path(td))
        with patch.object(R, "_run_tool", return_value=(1, said.getvalue())), contextlib.redirect_stdout(io.StringIO()) as out:
            got = R.spec(kind, [(n, 1) for n in names])
        check("only the set that the size gate refused counts as refused; the crash is named", got == ([(names[2], 1)], [(names[1], 1)])
              and names[0] in out.getvalue(), (got, out.getvalue()))
        # one head that the size gate refused kept three good ones waiting, called a fault of the tool (2026-12-25)
        kind = R.Kind("heads", "x.py", None, None, None, lambda: Path(td))
        gate = "RSW_A__Head GATE FLAG (not judged; refile): HEAD_ENVELOPE north skull height vs south: 0.805 (limit 0.900)\n"
        with patch.object(R, "_run_tool", return_value=(1, gate)), contextlib.redirect_stdout(io.StringIO()):
            got = R.spec(kind, [("RSW_A__Head", 2), ("RSW_B__Head", 2)])
        check("a head that the envelope gate refused is refused, not a fault of the tool", got == ([], [("RSW_A__Head", 2)]), got)
    # the ruling sheet shows the views of a head at the size the game shows them: one stray speck made a front view half as big
    with tempfile.TemporaryDirectory() as td:
        from PIL import Image as Im, ImageDraw as Dr
        ps = []
        for f in D.FACINGS:
            im = Im.new("RGBA", (512, 512))
            Dr.Draw(im).ellipse((156, 156, 356, 356), fill=(255, 0, 0, 255))
            if f == "south":
                im.putpixel((0, 0), (255, 0, 0, 3))
            ps.append(Path(td) / f"{f}.png")
            im.save(ps[-1])
        kind = R.Kind("heads", "x.py", None, None, lambda s, n: [], lambda: Path(td))
        sheet = Im.open(R.ruling_sheet(kind, dict(tex="none"), [1], Path(td) / "o.png", {1: ps})).convert("RGB")
        red = [sum(px[0] > 200 and px[1] < 60 for px in sheet.crop((60 + x * 360, 360, 60 + x * 360 + 360, 720)).getdata()) for x in range(3)]
        check("the ruling sheet keeps the three views of a head at one scale", min(red) > 0 and max(red) - min(red) < 0.02 * max(red), red)
    odd = W.squared(np.ones((511, 512, 4), np.float32))
    check("a shipped picture that is a pixel off square is made square", odd.shape == (512, 512, 4), odd.shape)

    # the storage folder is looked up once per run: a lookup starts a program, and the feeder asked 324 times
    D.data.cache_clear()
    with patch.object(D.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "/tmp/storage\n", "")) as runner:
        both = D.data(), D.data()
    D.data.cache_clear()
    check("the storage folder is looked up once per run", runner.call_count == 1 and both[0] == both[1], runner.call_count)

    # worn_gear_redraw spec: a coverage-gate NOT SENT removes any stale prior-round spec so judge cannot submit it
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "specs").mkdir()
        (root / "renders").mkdir()
        s = next(x for x in gear if x["kind"] == "body")
        stale = root / "specs" / f"wgear_{s['slot']}.spec.json"
        stale.write_text(json.dumps(dict(subject=f"wgear_{s['slot']}", candidate="r1")))
        for f in D.FACINGS:
            (root / "renders" / f"{W.job_base(s, 2)}_{f}.png").write_bytes(b"r2")

        def fake_fit(slot, rnd):
            out = root / "fit" / slot["slot"] / f"v{rnd}"
            out.mkdir(parents=True, exist_ok=True)
            (out / "coverage.json").write_text(json.dumps({"Male_south": 0.5}))
            return {}

        with (patch.object(W, "data", return_value=root),
              patch.object(W, "by_name", lambda names: [s]),
              patch.object(W, "fit_slot", fake_fit),
              patch.object(W, "spec_for", lambda slot, rnd: dict(subject=f"wgear_{slot['slot']}", candidate=f"r{rnd}")),
              patch.object(W, "module_of", lambda slot: "garment")):
            W.main(["spec", "--round", "2", s["slot"]])
            with patch.object(W.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")) as runner:
                judge_rc = W.main(["judge", "--run-id", "wgear_r2", s["slot"]])
        check("worn_gear spec NOT SENT removes any stale prior-round spec before judge",
              not stale.exists() and judge_rc == 2 and not runner.called,
              (stale.exists(), judge_rc, runner.call_count))
    sizes = {n: [len(c) for c in R.spread(list(range(n)), 4)] for n in (0, 1, 3, 4, 6, 16, 17, 48)}
    check("a judge batch uses every judge before one takes a second set",
          [sizes[n] for n in (0, 1, 3, 4, 6)] == [[], [1], [1] * 3, [1] * 4, [2, 2, 1, 1]], sizes)
    check("no judge process holds more than PER_RUN sets, and no set is lost or judged twice",
          all(max(v, default=0) <= R.PER_RUN and sum(v) == n for n, v in sizes.items())
          and sorted(sum(R.spread(list(range(17)), 4), [])) == list(range(17)), sizes)
    print(f"selftest_people_gear_feed: {len(FAILS)} failed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
