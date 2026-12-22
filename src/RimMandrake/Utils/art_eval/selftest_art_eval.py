#!/usr/bin/env python3
"""Selftest for the art-eval pipeline's pure parts: policy files parse, severity by policy (not model), the Opus
band, GPT strong-accept, routing, regen cap, catch dependency, kept art, incomplete cards, shadow streaks, and a
runner dry run with mocked reviewers. Reviewers are mocked and runtime state goes in temporary directories.

    python3 src/RimMandrake/Utils/art_eval/selftest_art_eval.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import policy as P  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    if not cond:
        FAILS.append(f"{name}: {detail}")
        print("FAIL", name, detail)


def opus_reply(items, fail=(), unreadable=(), findings=(), overall="good"):
    cl = {}
    for it in items:
        st = "fail" if it["id"] in fail else "unreadable" if it["id"] in unreadable else "ok"
        cl[it["id"]] = {"status": st, "seen": "x"}
    return {"schema": "rm-art-eval/opus@v1", "subject": "RM_Test", "observed": {}, "checklist": cl,
            "findings": list(findings), "overall": overall}


def facing_rescale_checks():
    from types import SimpleNamespace
    from unittest.mock import patch

    import auto_judge as AJ
    import fauna_digest as DG
    import fauna_drive as FD
    from selftest_facing_truth_gate import Good, body

    R, C = FD.R, FD.C
    sys.path.insert(0, str(HERE.parent / "art"))
    import artledger as AL
    import facing_scale_lint as FSL

    with tempfile.TemporaryDirectory() as temp:
        td = Path(temp)
        live = td / "src/Mod/Textures"
        live.mkdir(parents=True)
        raw = {"east": body(td / "east.png", 200, 80, 200),
               "south": body(td / "south.png", 144, 128, 200),
               "north": body(td / "north.png", 90, 80, 150)}
        original = {f: C.sha256_file(p) for f, p in raw.items()}
        spec = {"subject": "RM_Rescale", "candidate": "r1", "template": "creature", "module": "walker",
                "images": dict(raw, scale=raw["east"]), "owner_kept": False}
        flag = {"verdict": "FLAG", "plan": "blob",
                "flags": [{"facing": "south", "key": "d_south", "value": 1.6, "band": [0.64, 1.35]}],
                "fixes": {"south": {"action": "rescale", "scale": 0.625}, "north": {"action": "reseat"}}}
        def judge(s, before, name, rev):
            with patch.object(R, "banned_candidates", return_value=[]), patch.object(
                    R, "facing_truth", side_effect=lambda x: before if x["images"] == s["images"]
                    else FSL.truth(x["images"], "elevation", "blob")):
                return R.evaluate(s, td / name, rev, P.load_policy(), {"max_regen_rounds": 3}, {}, {})

        rev = Good()
        rec = judge(spec, flag, "card", rev)
        kept = judge(dict(spec, owner_kept=True), flag, "kept", Good())
        check("facing rescale: repairable FLAG reaches Opus without a REGEN round",
              rec["decision"] == "ACCEPT" and rev.asked == 1 and rec["regen"] is None and rec["round"] == 0,
              rec["decision"])
        check("facing rescale: owner-kept inputs retain their facing files",
              all(kept["source_files"][f] == p for f, p in raw.items()), kept["source_files"])
        check("facing rescale: source bytes remain intact", {f: C.sha256_file(p) for f, p in raw.items()} == original)

        sources, judged = rec["source_files"], rec["source_sha256"]
        with (td / "card/card.json").open() as fh:
            card = json.load(fh)
        check("facing rescale: card shows the repaired geometry and hashes the repaired source files",
              judged == card["source_sha256"] and all(
                  judged[f] != original[f] and judged[f] == C.sha256_file(sources[f])
                  and FSL.measure_file(td / "card" / f"{f}.png")["bottom"] == FSL.measure_file(raw["east"])["bottom"]
                  for f in ("south", "north"))
              and abs(FSL.measure_file(td / "card/south.png")["h"] - FSL.measure_file(raw["east"])["h"]) < 0.02)

        east = body(td / "tall_east.png", 200, 128, 200)
        east_spec = dict(spec, images=dict(raw, east=east, scale=east,
                                          south=body(td / "short_south.png", 90, 80, 200),
                                          north=body(td / "seated_north.png", 90, 80, 200)))
        east_rec = judge(east_spec, dict(flag, fixes={"east": {"action": "rescale", "scale": 0.625}}), "east_card", Good())
        check("facing rescale: when the scale panel uses east directly it shows the repaired east",
              east_rec["decision"] == "ACCEPT" and east_rec["source_files"]["scale"] == east_rec["source_files"]["east"]
              and east_rec["source_files"]["east"] != east, east_rec["decision"])

        base = {}
        for f, p in raw.items():
            dst = live / f"{f}.png"
            dst.write_bytes(Path(p).read_bytes())
            base[f] = str(dst)
        (td / "RM_Rescale.spec.json").write_text(json.dumps(dict(spec, images=base)))
        cmp_root = td / "fauna_cands/cmp"
        cmp = cmp_root / "RM_Rescale_r1"
        cmp.mkdir(parents=True)
        (cmp / "compare.json").write_text('{"winner": "B", "install_b": true}')
        accepted = dict(rec, decision="ACCEPT")
        cmds = AJ.install_cmds(accepted, "fauna", spec="raw.spec.json", cmp_root=cmp_root)
        compare_spec = Path(cmds[0][cmds[0].index("--cand") + 1]) if len(cmds) == 2 else None
        check("facing rescale: head-to-head compares the repaired candidate instead of reusing a raw verdict",
              compare_spec and json.loads(compare_spec.read_text())["images"]["south"] == sources["south"])
        if compare_spec:
            cmp = Path(cmds[0][-1])
            cmp.mkdir(parents=True, exist_ok=True)
            (cmp / "compare.json").write_text('{"winner": "B", "install_b": true}')

        digest = td / "digest.md"
        first = dict(accepted, _run="fauna_first", candidate=None)
        with patch.object(DG, "ROOT", td), patch.object(R, "storage_root", return_value=td), \
                patch.object(DG, "load_runs", return_value=[first, dict(accepted, _run="fauna_r1")]):
            DG.main(["test", "--roster", spec["subject"], "--out", str(digest)])
        check("facing rescale: digest reports the new candidate and its head-to-head",
              "facing repair accepted as a new candidate" in digest.read_text() and "winner B" in digest.read_text())

        # Feed the installer an ACCEPT with the expected repaired shas even when the runner still returns REGEN.
        expected = C.sha256_file(sources["south"]) if sources["south"] != raw["south"] else "repaired-sha"
        accepted["source_sha256"] = dict(judged, south=expected)
        args = SimpleNamespace(specs=td, defname=spec["subject"], round=1, dry_run=True)
        with patch.object(FD, "ROOT", td), patch.object(R, "storage_root", return_value=td), \
                patch.object(FD, "latest", side_effect=lambda _d, cand: accepted if cand else None), \
                patch.object(FD.RS, "resets", return_value={}), patch.object(FD.RS, "tag", return_value="r1"), \
                patch.object(FD, "job_stem", return_value="render"), patch.object(
                    FD, "shipping_png", side_effect=lambda job, _draw: raw[job.rsplit("_", 1)[1]]), \
                patch.object(AL, "cached_index", return_value=SimpleNamespace(protected=lambda sha: [])), \
                patch.object(FD.subprocess, "run", return_value=SimpleNamespace(returncode=0, stdout="", stderr="")) as install:
            rc = FD.cmd_install(args)
            copies = [td / c.args[0][c.args[0].index("--file") + 1] for c in install.call_args_list]
            copied = {p.stem.removeprefix("r1_"): C.sha256_file(p) for p in copies}
            check("facing rescale: fauna install accepts exactly the repaired source shas",
                  rc == 0 and copied == {f: judged[f] for f in raw}, rc)
            if rc == 0 and sources["south"] != raw["south"]:
                install.reset_mock()
                Path(sources["south"]).write_bytes(Path(raw["south"]).read_bytes())
                rc = FD.cmd_install(args)
                check("facing rescale: tampered repaired source is refused before any install",
                      rc == 3 and not install.called, rc)


def cap_checks():
    """ARTEVAL_FIX_GPT_IMAGE_CAP_DROPS_FLIGHT: a judge with an attachment cap must see EVERY frame (tiled) or refuse;
    run shirrel_flight_w76 sent GPT 3 of 12 flight frames through a silent [:8]."""
    import re
    import runner
    import cards as C
    from PIL import Image
    src = "".join((HERE / f).read_text() for f in ("runner.py", "race.py"))
    check("cap: no silent slice of image_list() left in runner/race",
          not re.search(r"image_list\([^\n]*\]\s*\[:\s*\d+\s*\]", src), re.findall(r"image_list[^\n]*\[:\d+\]", src))
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)

        def png(name, shade):
            p = td / f"{name}.png"
            im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
            im.paste((shade, 80, 40, 255), (64, 64, 192, 250))
            im.save(p)
            return str(p)
        spec = {"subject": "RM_CapFlyer", "template": "creature", "module": "flyer", "invented": True,
                "description": "a glider", "size": {"drawSize": [1.5, 1.5]}, "owner_kept": False,
                "images": dict({f: png(f, 90 + i) for i, f in enumerate(("south", "east", "north", "scale"))},
                               flight=[png(f"fl{n}", 100 + n) for n in range(12)])}
        card = C.build_card(spec, td / "card")
        att = runner.capped_images(card, td / "card")
        names = [a.name for a in att]
        check("cap: 4 facings/scale + 12 flight frames -> within 8 attachments, flight tiled into one sheet",
              len(att) <= runner.GPT_MAX_IMAGES and "flight_sheet.png" in names
              and not any(n.startswith("flight_") and n != "flight_sheet.png" for n in names), names)
        shp = td / "card" / "flight_sheet.png"
        sh = Image.open(shp).size if shp.is_file() else None
        check("cap: the sheet holds all 12 frames (4 columns x 3 rows of 320 px tiles)",
              sh is not None and sh[0] == 4 * 320 and sh[1] >= 3 * 320, sh)
        # size alone passes a sheet that dropped or reordered a frame (11 frames still need 3 rows): read each tile's
        # fill back. Frame n is filled with red = 100 + n; tile centre (160, 196) at 1.25x, row 0 carries a 34 px title.
        reds = []
        if sh is not None:
            shim = Image.open(shp).convert("RGB")
            for n in range(12):
                y0 = 34 if n < 4 else 384 + 350 * (n // 4 - 1)
                reds.append(shim.getpixel(((n % 4) * 320 + 160, y0 + 196))[0])
        check("cap: the sheet holds every flight frame once, in frame order (left-to-right, then down)",
              reds == [100 + n for n in range(12)], reds)
        import race
        note = race.attached_note(att)
        listed = [ln.split(". ", 1)[1] for ln in note.splitlines() if ln[:1].isdigit() and ". " in ln]
        check("cap: the race GPT first pass names its attachments, in order (the Images list no longer matches once tiled)",
              listed == names, (listed, names))
        want_singles = [f for f in runner.image_list(card) if not f.startswith("flight_")]
        check("cap: every single panel is attached, in image_list order, before the sheet",
              names[:len(want_singles)] == want_singles and names[len(want_singles):] == ["flight_sheet.png"],
              (names, want_singles))
        small = runner.capped_images(dict(card, panels=dict(card["panels"], flight=card["panels"]["flight"][:3])), td / "card")
        check("cap: under the cap nothing is tiled", [a.name for a in small][-3:] == ["flight_1.png", "flight_2.png",
                                                                                     "flight_3.png"], [a.name for a in small])
        many = {"panels": {k: f"{k}.png" for k in ("facings", "south", "east", "north", "west", "single", "scale",
                                                     "wall_context", "living_reference")}}
        try:
            runner.capped_images(many, td / "card")
            check("cap: 9 single panels for an 8-image judge -> refused (ImageCapError), never truncated", False)
        except runner.ImageCapError:
            check("cap: 9 single panels for an 8-image judge -> refused (ImageCapError), never truncated", True)
        # the race GPT first pass: a refusal is an error meta (ask_validated -> HOLD_ERROR), never an exception that
        # kills the shard; on success the prompt sent leads with the attachments, named in order
        import types
        sent = {}

        def fake_gpt(p, imgs, work):
            sent.update(p=p, imgs=[Path(i).name for i in imgs])
            return "{}", {"model_reported": "stub"}
        stub = types.SimpleNamespace(ImageCapError=runner.ImageCapError, call_judge=fake_gpt,
                                     capped_images=lambda c, d: runner.capped_images(many, d))
        try:
            _, meta = race.gpt_first_pass(stub, "TASK", td / "card")
            check("cap: race GPT first pass turns an ImageCapError into an error meta (HOLD_ERROR), not a crash",
                  bool(meta.get("error")) and not sent, meta)
        except runner.ImageCapError as e:
            check("cap: race GPT first pass turns an ImageCapError into an error meta (HOLD_ERROR), not a crash", False, e)
        stub.capped_images = runner.capped_images
        _, meta = race.gpt_first_pass(stub, "TASK", td / "card")
        check("cap: race GPT first pass sends the tiled attachments with the note naming them, then the task",
              sent.get("imgs") == names and sent.get("p", "").startswith(race.attached_note(att))
              and sent["p"].endswith("TASK") and meta.get("models_reported") == ["stub"], (sent.get("imgs"), meta))

        seen = {}

        class CapMock(runner.Reviewers):
            def opus(self, prompt, card_dir):
                items = P.checklist_for(P.load_template("creature"), "flyer",
                                        P.card_facts(json.loads((card_dir / "card.json").read_text())))
                return json.dumps({"schema": "rm-art-eval/opus@v1", "subject": "RM_CapFlyer", "observed": {},
                                   "checklist": {i["id"]: {"status": "ok", "seen": "-"} for i in items},
                                   "findings": [{"code": "STYLE_CARTOON", "confidence": 0.6, "where": "flight_12",
                                                 "seen": "late frame", "fix": "x"}],
                                   "overall": "weak"}), {"models_reported": ["mock-opus"]}

            def gpt(self, prompt, images, work):
                seen["images"] = [Path(i).name for i in images]
                seen["prompt"] = prompt
                return "", {"error": "mock gpt: stop here"}

            def regen(self, prompt, work):
                return "", {"skipped": "x"}
        pol = P.load_policy()
        rec = runner.evaluate(spec, td / "card2", CapMock(), pol, {"max_regen_rounds": 3, "min_refute_evidence_chars": 15},
                              {}, {})
        got = seen.get("images") or []
        check("cap: evaluate's GPT look gets <= 8 attachments that cover all 12 flight frames",
              got and len(got) <= runner.GPT_MAX_IMAGES and "flight_sheet.png" in got
              and "flight_sheet.png" in seen.get("prompt", "") and rec.get("gpt_attached") == got,
              (rec.get("decision"), rec.get("reasons"), got))


def race_replay_checks():
    """race.replay_worker must locate card.json at R.spec_key(rec) (where runner.run writes it for candidate rows
    produced by race.worker) and still fall back to rec['subject'] for historical pre-spec_key runs."""
    import contextlib
    import io
    from types import SimpleNamespace
    from unittest.mock import patch
    from PIL import Image
    import race
    import runner as RN

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        img = td / "plant.png"
        Image.new("RGBA", (64, 64), (90, 120, 60, 255)).save(img)
        spec_path = td / "RM_ReplayPlant.json"
        spec_path.write_text(json.dumps({
            "subject": "RM_ReplayPlant", "candidate": "B", "template": "plant", "module": "bush",
            "invented": True, "owner_kept": False, "images": {"single": str(img), "scale": str(img)},
        }))
        rows_path = td / "rows.jsonl"
        rows_path.write_text(json.dumps({"spec": str(spec_path), "expect": "ACCEPT"}) + "\n")

        items = P.checklist_for(P.load_template("plant"), "bush", P.card_facts({"invented": True}))
        weak_opus = json.dumps(opus_reply(items, findings=[{"code": "STYLE_CARTOON", "confidence": 0.5,
                                                            "where": "single", "seen": "soft", "fix": "matte"}],
                                          overall="weak"))
        regen_gpt = json.dumps({"schema": "rm-art-eval/gpt@v1", "verdict": "regen", "findings": [],
                                "concerns": [{"id": "K1", "answer": "confirmed", "evidence": "glossy finish visible"}]})
        accept_gpt = json.dumps({"schema": "rm-art-eval/gpt@v1", "verdict": "strong_accept", "findings": [],
                                 "concerns": [{"id": "K1", "answer": "refuted",
                                               "evidence": "matte natural-history brushwork with no glossy highlights"}]})

        class WeakMock(RN.Reviewers):
            def opus(self, prompt, card_dir):
                return weak_opus, {"models_reported": ["mock-opus"]}

            def gpt(self, prompt, images, work):
                return regen_gpt, {"model_reported": "mock-gpt"}

            def regen(self, prompt, work):
                return "", {"skipped": "race"}

        # Produce a real race worker output using race.spec_of + worker's subject naming + RN.run
        s = race.spec_of({"spec": str(spec_path), "expect": "ACCEPT"})
        s["subject"] = s["subject"] + ("__" + s["candidate"] if s.get("candidate") else "")
        state_dir = td / "state"
        work_root = td / "work"
        gpt_calls = []

        def fake_call_gpt(prompt, images, work):
            gpt_calls.append(work)
            return accept_gpt, {"model_reported": "mock-gpt-replay"}

        with patch.object(race, "STATE", state_dir), patch.object(RN, "STATE", state_dir), \
                patch.object(RN, "storage_root", return_value=work_root), \
                patch.object(RN, "call_judge", side_effect=fake_call_gpt):
            RN.run([s], race.run_id("src", "incumbent", "opus", 0), rev=WeakMock(), test=True,
                   work_root=work_root / "runs", state_root=state_dir / "runs")
            with contextlib.redirect_stderr(io.StringIO()):
                race.replay_worker("src", "incumbent", "dst", "v2", 0, 1, [str(rows_path)])
            out_dec = state_dir / "runs" / race.run_id("dst", "v2", "opus", 0) / "decisions.jsonl"
            rec = json.loads([l for l in out_dec.read_text().splitlines() if l.strip()][0])
            check("race replay_worker finds spec_key card_dir for candidate rows and replays GPT",
                  rec["decision"] == "ACCEPT" and len(gpt_calls) == 1 and rec.get("replay_of") == "src/incumbent",
                  (rec.get("decision"), rec.get("reasons"), len(gpt_calls)))

            # Legacy pre-spec_key card_dir layout (runs/<run>/<rec['subject']>/card.json) still works
            legacy_src = work_root / "runs" / race.run_id("src", "incumbent", "opus", 0)
            (legacy_src / RN.spec_key(rec)).rename(legacy_src / rec["subject"])
            # Also verify _decisions_one and replay_worker tolerate trailing blank lines
            src_dec = state_dir / "runs" / race.run_id("src", "incumbent", "opus", 0) / "decisions.jsonl"
            src_dec.write_text(src_dec.read_text() + "\n")
            gpt_calls.clear()
            with contextlib.redirect_stderr(io.StringIO()):
                race.replay_worker("src", "incumbent", "dstlegacy", "v2", 0, 1, [str(rows_path)])
            out_leg = state_dir / "runs" / race.run_id("dstlegacy", "v2", "opus", 0) / "decisions.jsonl"
            rec_leg = json.loads([l for l in out_leg.read_text().splitlines() if l.strip()][0])
            check("race replay_worker falls back to legacy subject card_dir",
                  rec_leg["decision"] == "ACCEPT" and len(gpt_calls) == 1,
                  (rec_leg.get("decision"), rec_leg.get("reasons")))

            # Plain subject + candidate records can coexist with an already-replayed legacy encoded subject.
            new_spec = td / "RM_ReplayPlant_C.json"
            new_spec.write_text(json.dumps(dict(json.loads(spec_path.read_text()), candidate="C")))
            rows_path.write_text(rows_path.read_text() + json.dumps({"spec": str(new_spec), "expect": "ACCEPT"}) + "\n")
            src_rec = json.loads(src_dec.read_text().splitlines()[0])
            plain_b = dict(src_rec, subject="RM_ReplayPlant", candidate="B")
            plain_c = dict(src_rec, subject="RM_ReplayPlant", candidate="C", opus={"band": "GOOD"})
            src_dec.write_text("\n".join(map(json.dumps, (plain_b, plain_c))) + "\n\n")
            records = race.decisions("src")[("incumbent", "opus")]
            check("race decisions preserve plain-subject candidate identities",
                  set(records) == {"RM_ReplayPlant:B", "RM_ReplayPlant:C"}, list(records))
            out_dec.write_text(out_dec.read_text() + "\n")
            gpt_calls.clear()
            with contextlib.redirect_stderr(io.StringIO()):
                race.replay_worker("src", "incumbent", "dst", "v2", 0, 1, [str(rows_path)])
            kept = [json.loads(line).get("candidate") for line in out_dec.read_text().splitlines() if line.strip()]
            check("race resume keeps B and copies C without re-asking for B",
                  kept == ["B", "C"] and not gpt_calls, (kept, gpt_calls))

            # A malformed later variant must fail before any earlier variant launches.
            child = SimpleNamespace(poll=lambda: 0)
            with patch.object(race.subprocess, "Popen", return_value=child) as spawn:
                try:
                    race.cmd_replay(SimpleNamespace(race="dstbad", src_races="src", src_variant="incumbent",
                                                     variant=["incumbent", "missingdir"], shards=1, budget=0,
                                                     rows=[str(rows_path)]))
                except SystemExit as ex:
                    check("race refuses a missing variant overlay before launching any shard",
                          "name=" in str(ex) and not spawn.called, (str(ex), spawn.call_count))
                else:
                    check("race refuses a missing variant overlay before launching any shard", False)

            with patch.object(race, "merged_refs", return_value=Path("relative-fixture-refs")), patch.object(
                race.subprocess, "Popen", return_value=child
            ) as spawn:
                race.cmd_replay(SimpleNamespace(race="dstvalid", src_races="src", src_variant="incumbent",
                                                 variant=["tested=overlay"], shards=1, budget=0,
                                                 rows=[str(rows_path)]))
            ref_dir = spawn.call_args.kwargs["env"]["ART_EVAL_REFS"]
            check("replay passes an absolute references path into the child cwd", Path(ref_dir).is_absolute(), ref_dir)


def tuning_checks():
    """Pipeline tuning 2026-10-24 (owner: "Remember to update the pipeline tuning, and fully enact."): his column
    picks as shadow data, the canvas gate, stopped series, one round per picture, and the measured-policy hooks
    (present but OFF in severity_policy.md: the replay on his picks showed they pass art he purged)."""
    import copy
    import shadow as SH
    import runner
    import round_series as RS
    from PIL import Image

    # --- (e) his picks -> labels -> implied shadow answers; qPrefill never counts
    snap_row = {"columns": {"A": {"south": "a1", "east": "a2"}, "B": {"south": "b1", "east": "b2"},
                            "C": {"south": "c1", "east": "c2"}, "D": {"south": "d1", "east": "d2"},
                            "E": {"south": "e1", "east": "e2"}}}
    row = {"decision": "B", "pool": {"x": {"add": ["C", "D"], "remove": ["D"]}}, "purge": ["e1"],
           "retire": {"x": ["A"]}, "qPrefill": {"pipeline_check": "keep"}}
    lab = SH.pick_labels(row, snap_row)
    check("picks: picked / pooled (minus removed) / purged / retired / not picked",
          lab == {"A": SH.RETIRED, "B": SH.PICKED, "C": SH.POOLED, "D": SH.NOT_PICKED, "E": SH.PURGED}, lab)
    check("picks: an empty row labels nothing positive", set(SH.pick_labels({}, snap_row).values()) == {SH.NOT_PICKED})
    want = {(SH.PICKED, "ACCEPT"): "keep", (SH.PICKED, "REGEN"): "should_accept", (SH.POOLED, "ESCALATE"): "should_accept",
            (SH.PURGED, "REGEN"): "keep", (SH.RETIRED, "ACCEPT"): "should_regen", (SH.NOT_PICKED, "REGEN"): None,
            (SH.NOT_PICKED, "ACCEPT"): None, (SH.PICKED, "HOLD_ERROR"): None}
    got = {k: SH.answer_from_pick(*k) for k in want}
    check("picks: implied answers both directions, no evidence -> None", got == want, got)
    rec = {"subject": "RM_P", "decision": "REGEN", "source_sha256": {"south": "b1", "east": "b2", "scale": "zz"}}
    check("picks: column matched on facing shas, scale ignored", SH.match_column(rec, snap_row) == "B")
    check("picks: one shared sha is not a match",
          SH.match_column(dict(rec, source_sha256={"south": "b1", "east": "q"}), snap_row) is None)
    with tempfile.TemporaryDirectory() as td:
        sp = Path(td) / "snap.json"
        sp.write_text(json.dumps({"rows": {"RM_P": snap_row}}))
        purged_only = {"subject": "RM_P", "decision": "ACCEPT", "source_sha256": {"south": "e1", "east": "zz"}}
        got = [(c, l, a) for _, c, l, a in SH.picks_for({"snapshot": str(sp), "decisions": {"RM_P": row}}, [rec, purged_only])]
        check("picks_for: picked render the pipeline REGENed -> should_accept; purged off-sheet file ACCEPTed -> should_regen",
              got == [("B", SH.PICKED, "should_accept"), ("-", SH.PURGED, "should_regen")], got)
        import io, contextlib
        eb = io.StringIO()
        with contextlib.redirect_stderr(eb):
            gone = SH.picks_for({"snapshot": str(Path(td) / "culled.json"), "decisions": {"RM_P": row}}, [rec])
        check("picks_for: a culled snapshot is UNMEASURED, not a crash", gone == [] and "picks UNMEASURED" in eb.getvalue(), eb.getvalue())
        # harvest: one picture judged in two runs is one row (latest run); a --test run adds none
        old_state = SH.STATE
        SH.STATE = Path(td) / "st"
        try:
            for rid, test, dec in (("run_a", False, "REGEN"), ("run_b", False, "ACCEPT"), ("run_t", True, "REGEN")):
                (SH.STATE / "runs" / rid).mkdir(parents=True)
                (SH.STATE / "runs" / rid / "run.json").write_text(json.dumps({"test": test}))
                (SH.STATE / "runs" / rid / "decisions.jsonl").write_text(json.dumps(dict(rec, decision=dec)) + "\n")
            dpath = Path(td) / "d.json"
            dpath.write_text(json.dumps({"sheetId": "S", "snapshot": str(sp), "decisions": {"RM_P": row}}))
            hv = SH.harvest([dpath])
            check("harvest: a picture judged in two runs is one row (the latest), a test run adds none",
                  [(h["run"], h["column"]) for h in hv] == [("run_b", "B")], [(h["run"], h["column"]) for h in hv])
        finally:
            SH.STATE = old_state
        # replaced kept art is written beside the row as a reference; a sha the store lacks is skipped, not invented
        kd = Path(td) / "kq"
        krec = {"subject": "RM_K", "template": "creature", "replaces_kept": True,
                "kept_install": [{"mod": "M", "rel": "Things/X/X_south.png", "sha": "ab" * 32},
                                 {"mod": "M", "rel": "Things/X/X_east.png", "sha": "cd" * 32}]}
        def fake_get(sha):
            if sha.startswith("cd"):
                raise FileNotFoundError(sha)
            return b"PNGBYTES"
        eb = io.StringIO()
        with contextlib.redirect_stderr(eb):
            kr = SH.kept_references([krec, dict(krec, subject="RM_N", replaces_kept=False)], kd, get=fake_get)
        kf = [Path(v) for vs in kr.values() for v in vs]
        check("kept_references: replaced kept art written for the row; missing blob skipped loudly; non-replacing rec none",
              len(kr) == 1 and len(kf) == 1 and kf[0].read_bytes() == b"PNGBYTES" and "not in the art store" in eb.getvalue(),
              (kr, eb.getvalue()))
        # the default store getter must import in a fresh `python3 shadow.py build` process, where only art_eval is on
        # sys.path (artledger lives in Utils/art): every build crashed ModuleNotFoundError before this
        import subprocess as _sp
        pr = _sp.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import shadow; "
                      "print(shadow.kept_references([], __import__('pathlib').Path(sys.argv[2])))",
                      str(Path(SH.__file__).resolve().parent), td], capture_output=True, text=True, timeout=120)
        check("kept_references: default artledger getter imports in a fresh shadow.py process",
              pr.returncode == 0 and pr.stdout.strip() == "{}", (pr.returncode, pr.stderr[-400:]))

    # --- (b)/(c) measured hooks: inert without the policy keys; floor fails closed on a missing confidence
    pol = P.load_policy()
    check("tuning keys OFF in severity_policy.md (replay: they pass purged art)",
          "measured" not in pol and "polish_below_confidence" not in pol["codes"]["DEPARTURE_MISSING"], pol.get("measured"))
    inv = P.card_facts({"invented": True, "gates": {"height_spread": 0.01}}, pol)
    check("no measured block -> no size_steady fact", "size_steady" not in inv, inv)
    p2 = copy.deepcopy(pol)
    p2["measured"] = {"size_steady_max_spread": 0.3}
    p2["codes"]["F_SIZE_JUMP"]["polish_when"] = ["size_steady"]
    p2["codes"]["DEPARTURE_MISSING"]["polish_below_confidence"] = 0.5
    f_lo = P.card_facts({"invented": True, "gates": {"height_spread": 0.3}}, p2)
    f_hi = P.card_facts({"invented": True, "gates": {"height_spread": 0.31}}, p2)
    check("size_steady at/below the measured spread only", "size_steady" in f_lo and "size_steady" not in f_hi)
    check("F_SIZE_JUMP polish only when size_steady", P.severity("F_SIZE_JUMP", f_lo, p2) == "polish"
          and P.severity("F_SIZE_JUMP", f_hi, p2) == "blocking")
    check("confidence floor: below -> polish, at/above or missing/garbage -> blocking",
          [P.severity("DEPARTURE_MISSING", f_hi, p2, c) for c in (0.49, 0.5, None, "x")]
          == ["polish", "blocking", "blocking", "blocking"])

    # --- (a) canvas gate: only renders the pipeline ordered, only against the drawSize rule
    check("canvas rule = artpipe common.canvas_for_cells",
          [P.canvas_rule([d, d]) for d in (0.5, 1.0, 2.0, 2.01, 4.0, 9.0)] == [256, 256, 256, 512, 512, 1024]
          and P.canvas_rule(None) is None and P.canvas_rule([0]) is None)
    try:
        sys.path.insert(0, str(HERE.parent / "artpipe"))
        import common as AC
        check("canvas rule agrees with artpipe for 0.3..8", all(P.canvas_rule([x / 10]) == AC.canvas_for_cells(x / 10)
                                                                 for x in range(3, 81)))
    except ImportError as e:
        check("artpipe common importable", False, repr(e))
    card = {"artpipe_job": "arteval_RM_X_r2", "size": {"drawSize": [1.6, 1.6]}, "canvas_px": {"south": [1024, 1024], "east": [256, 256]}}
    check("canvas: wrong-size pipeline render is held, right panel not listed",
          P.canvas_mismatch(card) == [("south", [1024, 1024], 256)], P.canvas_mismatch(card))
    check("canvas: live / owner art never held", P.canvas_mismatch(dict(card, artpipe_job=None)) == []
          and P.canvas_mismatch(dict(card, artpipe_job="artpipe_other")) == [])
    check("canvas: unknown drawSize never held", P.canvas_mismatch(dict(card, size={})) == [])
    check("canvas: right canvas passes", P.canvas_mismatch(dict(card, canvas_px={"south": [256, 256]})) == [])
    view = dict(card, canvas_px={"east": [512, 512], "north": [512, 512]}, installed_facings=["east"])
    check("canvas: view-only redraw on the installed east's canvas passes; installed facing never held",
          P.canvas_mismatch(view) == [] and P.canvas_mismatch(dict(view, installed_facings=[])) != [])
    check("canvas: view-only redraw on neither rule nor installed canvas is held",
          P.canvas_mismatch(dict(view, canvas_px={"east": [512, 512], "north": [1024, 1024]})) == [("north", [1024, 1024], 256)])

    # --- runner: HOLD_CANVAS before any model; regen job canvas from drawSize; stopped series not judged;
    #     one picture judged in two runs keeps its round
    calls = []

    class Mock(runner.Reviewers):
        def opus(self, prompt, card_dir):
            calls.append(card_dir.name)
            subj = json.loads((card_dir / "card.json").read_text())["subject"]
            items = P.checklist_for(P.load_template("creature"), "walker", P.card_facts({"invented": True}))
            return json.dumps({"schema": "rm-art-eval/opus@v1", "subject": subj, "observed": {},
                               "checklist": {i["id"]: {"status": "ok", "seen": "-"} for i in items},
                               "findings": [{"code": "F_NORTH_FACE", "confidence": 0.95, "fix": "rear view"}],
                               "overall": "weak"}), {"models_reported": ["mock-opus"]}

        def regen(self, prompt, work):
            return json.dumps({"schema": "rm-art-eval/regen@v1", "subject": "x", "edits": [], "invariants": [],
                               "reference": "keep", "prompt": "a beast, seen from behind"}), {"models_reported": ["mock"]}

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)

        def imgs(edge, tag):
            out = {}
            for i, f in enumerate(("south", "east", "north", "scale")):
                p = td / f"{tag}_{f}.png"
                im = Image.new("RGBA", (edge, edge), (0, 0, 0, 0))
                im.paste((90 + i, 60 + len(tag), 40, 255), (edge // 4, edge // 4, edge * 3 // 4, edge - 4))
                im.save(p)
                out[f] = str(p)
            return out
        base = {"template": "creature", "module": "walker", "invented": True, "description": "a beast",
                "size": {"drawSize": [1.5, 1.5]}, "owner_kept": False}   # as fauna_spec.py writes it
        big = dict(base, subject="RM_Big", candidate="r2", artpipe_job="arteval_RM_Big_r2", images=imgs(1024, "big"))
        ok = dict(base, subject="RM_Ok", candidate="r2", artpipe_job="arteval_RM_Ok_r2", images=imgs(256, "ok"))
        live = dict(base, subject="RM_Live", candidate="live", images=imgs(1024, "live"))
        stop = dict(base, subject="RM_Stop", images=imgs(256, "stop"))
        old = runner.STATE, RS.RESETS
        runner.STATE, RS.RESETS = td / "state", td / "state" / "round_resets.jsonl"
        try:
            (td / "state").mkdir()
            RS.add_reset("RM_Stop", "x", {"by_card": "q -> a"}, path=RS.RESETS, now="2026-10-24T01:00:00-07:00")
            RS.add_stop("RM_Stop", {"why": "kept"}, path=RS.RESETS, now="2026-10-24T02:00:00-07:00")
            import io, contextlib
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                unk = dict(base, subject="RM_Unk", images=imgs(256, "unk"), owner_kept=False,
                           owner_kept_unmeasured="art ledger unreadable: owner_kept NOT established")
                # a pilot / hand-written spec never looked the art ledger up: no `owner_kept` key at all
                nokey = {k: v for k, v in dict(base, subject="RM_NoKey", images=imgs(256, "nokey")).items()
                         if k != "owner_kept"}
                r1 = runner.run([big, ok, live, stop, unk, nokey], "fauna_t_01", rev=Mock(), test=False, work_root=td / "w",
                                state_root=td / "state" / "runs")
                (td / "state" / "runs" / "fauna_t_01" / "run.json").write_text(json.dumps({"test": False, "subjects": []}))
                r2 = runner.run([dict(ok)], "fauna_t_02", rev=Mock(), test=False, work_root=td / "w",
                                state_root=td / "state" / "runs")
                r3 = runner.run([dict(ok, images=imgs(256, "ok2"))], "fauna_t_03", rev=Mock(), test=False,
                                work_root=td / "w", state_root=td / "state" / "runs")
            d1 = {r["subject"]: r for r in r1}
            check("runner: 1024 render for drawSize 1.5 -> HOLD_CANVAS, no model call",
                  d1["RM_Big"]["decision"] == "HOLD_CANVAS" and "RM_Big" not in " ".join(calls)
                  and "1024x1024 != 256x256" in " ".join(d1["RM_Big"]["reasons"]), (d1["RM_Big"]["decision"], d1["RM_Big"]["reasons"], calls))
            check("runner: right-canvas render and 1024 live art are judged",
                  d1["RM_Ok"]["decision"] == "REGEN" and d1["RM_Live"]["decision"] == "REGEN", {k: v["decision"] for k, v in d1.items()})
            check("runner: stopped series not judged, no decisions line, says series STOPPED",
                  "RM_Stop" not in d1 and "RM_Stop: series STOPPED" in err.getvalue(), err.getvalue()[-300:])
            check("runner: owner_kept UNMEASURED is held before any model, never regenerated",
                  d1["RM_Unk"]["decision"] == "HOLD_INPUT" and "RM_Unk" not in " ".join(calls)
                  and "unmeasured" in " ".join(d1["RM_Unk"]["reasons"]), (d1["RM_Unk"]["decision"], calls))
            jobs = {j["target_def"]: j for j in runner.regen_jobs(r1, "fauna_t_01")}
            check("runner: no regen job for an owner_kept-unmeasured subject", "RM_Unk" not in jobs, list(jobs))
            # ARTEVAL_RUNNER_FIX_FILES_UNSPECED_KEPT: fail closed — kept status never established is not 'not kept'
            check("runner: REGEN for a spec with no owner_kept key -> HOLD_INPUT, no regen job, no round",
                  d1["RM_NoKey"]["decision"] == "HOLD_INPUT" and "RM_NoKey" not in jobs
                  and "owner_kept not established" in " ".join(d1["RM_NoKey"]["reasons"])
                  and "RM_NoKey" not in json.loads((td / "state" / "regen_rounds.json").read_text()),
                  (d1["RM_NoKey"]["decision"], d1["RM_NoKey"]["reasons"][-1:], list(jobs)))
            check("regen job canvas from drawSize (256 for 1.5), drawsize carried",
                  jobs["RM_Ok"]["canvas_w"] == 256 and jobs["RM_Ok"]["canvas_h"] == 256 and jobs["RM_Ok"]["drawsize"] == 1.5, jobs.get("RM_Ok"))
            check("regen job without a drawSize says why it is 1024",
                  runner.regen_jobs([dict(d1["RM_Ok"], canvas_rule=None, drawsize=None)], "x")[0]["canvas_w"] == 1024)
            check("regen job carries the record's module (ARTPIPE_JOBS_WIRE_BODY_PLAN_CLAUSE)",
                  runner.regen_jobs([dict(d1["RM_Ok"], module="swimmer")], "x")[0].get("module") == "swimmer")
            check("same picture judged again keeps its round", r2[0]["decision"] == "REGEN" and r2[0]["round"] == 1
                  and "round not advanced" in " ".join(r2[0]["reasons"]), (r2[0]["round"], r2[0]["reasons"][-1:]))
            check("a different picture advances the round", r3[0]["round"] == 2, r3[0]["round"])
            # a crashed run resumed after its series was STOPPED must not file a regen for the stopped def
            rdir = td / "state" / "runs" / "fauna_t_04"; rdir.mkdir()
            (rdir / "decisions.jsonl").write_text("".join(json.dumps(x) + "\n" for x in (
                dict(d1["RM_Ok"], subject="RM_Stop"), d1["RM_Ok"])))
            with contextlib.redirect_stderr(io.StringIO()):
                runner.run([], "fauna_t_04", rev=Mock(), test=False, work_root=td / "w", state_root=td / "state" / "runs")
            rj = {j["target_def"] for j in json.loads((rdir / "regen_jobs.json").read_text())}
            check("runner: resumed REGEN of a stopped series files no regen job", rj == {"RM_Ok"}, rj)
            rr = json.loads((td / "state" / "regen_rounds.json").read_text())
            check("regen_rounds.json: no double count", rr.get("RM_Ok") == 2 and "RM_Stop" not in rr, rr)

            furnace = dict(base, subject="RM_FurnaceBeast", candidate="s2r1", images=imgs(256, "furnace"),
                           provenance="art-eval regen round s2r1, artpipe jobs x")
            for at in ("2026-10-23T01:00:00-07:00", "2026-10-24T01:00:00-07:00"):
                RS.add_reset(furnace["subject"], "fauna_source", {"by_card": "q -> a"}, path=RS.RESETS, now=at)
            series = RS.resets(RS.RESETS)
            pictures_before = RS.regened_pictures(RS.production_decisions(runner.STATE / "runs"), series)
            preview, = runner.run([furnace], "fauna_preview", rev=Mock(), test=True, work_root=td / "w")
            rounds_after = json.loads((runner.STATE / "regen_rounds.json").read_text())
            pictures_after = RS.regened_pictures(RS.production_decisions(runner.STATE / "runs"), series)
            check("preview preserves production round counters", rounds_after == rr, (rr, rounds_after))
            check("preview preserves production picture history", pictures_after == pictures_before,
                  (pictures_before, pictures_after))
            runner.run([furnace], "fauna_first", rev=Mock(), work_root=td / "w")
            production = td / "state" / "runs" / "fauna_first"
            judgment = json.loads((production / "decisions.jsonl").read_text())
            job_ids = [j["id"] for j in json.loads((production / "regen_jobs.json").read_text())]
            check("test_run_spends_production_round",
                  preview["decision"] == judgment["decision"] == "REGEN" and judgment["round"] == 2
                  and job_ids == ["arteval_RM_FurnaceBeast_s2r2"],
                  f"round={judgment['round']}, jobs={job_ids}")

            # regress in parts: max_new judges N rows, a resume judges only the rest, never one row twice
            rows = []
            for i, sp in enumerate((ok, live, dict(ok, subject="RM_Ok2"))):
                (td / f"spec{i}.json").write_text(json.dumps(sp))
                rows.append({"spec": str(td / f"spec{i}.json"), "expect": "NOT_ACCEPT" if i else "ACCEPT"})
            (td / "state" / "regression.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            calls.clear()
            with contextlib.redirect_stderr(io.StringIO()):
                o1 = runner.regress(rev=Mock(), run_id="regress_t", max_new=2)
                o2 = runner.regress(rev=Mock(), run_id="regress_t", max_new=2)
            check("regress: part 1 incomplete, part 2 finishes, each row judged once",
                  o1.get("incomplete") == 1 and o2.get("total") == 3 and o2.get("passed") == 2 and len(calls) == 3,
                  (o1, {k: o2.get(k) for k in ("passed", "total")}, calls))
            rj = td / "state" / "runs" / "regress_t" / "run.json"
            rj.write_text(json.dumps(dict(json.loads(rj.read_text()), versions_key="other")))
            try:
                runner.regress(rev=Mock(), run_id="regress_t")
                check("regress: resuming on other prompt versions refused", False)
            except SystemExit:
                check("regress: resuming on other prompt versions refused", True)

            scale = Path(ok["images"]["scale"])
            scale_bytes = scale.read_bytes()
            scale.unlink()
            rows[1]["expect"] = "ACCEPT"
            (td / "state" / "regression.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    result = runner.regress(rev=Mock(), run_id="regress_missing", max_new=1)
                held, failed, held_not_accept = result["rows"]
                check("regress: missing pictures are unmeasured, other pictures are judged",
                      result["total"] == 3 and result["unmeasured"] == 2 and result["passed"] == 0
                      and held["got"] == "HOLD_INPUT" and held["unmeasured"] and not held["pass"]
                      and held["missing_images"] == ["scale"]
                      and held_not_accept["unmeasured"] and not held_not_accept["pass"]
                      and failed["got"] == "REGEN" and not failed["pass"] and not failed["unmeasured"],
                      result)
            except FileNotFoundError as e:
                check("regress: missing pictures are unmeasured, other pictures are judged", False, e.filename)
            finally:
                scale.write_bytes(scale_bytes)
            calls.clear()
            with contextlib.redirect_stderr(io.StringIO()):
                result = runner.regress(rev=Mock(), run_id="regress_missing")
            check("regress: restored pictures can be judged on resume",
                  result["unmeasured"] == 0 and len(calls) == 2, (result, calls))
        finally:
            runner.STATE, RS.RESETS = old

    state = P.ROOT / "infrastructure/state/art_eval"
    history = state / "runs/regress_after_tuning_20261024/decisions.jsonl"
    shas = {r["subject"]: r["source_sha256"] for r in map(json.loads, history.read_text().splitlines())}
    for name in ("RM_DecayDrake_C", "RM_Durrok_B", "RM_Gawpsack_A"):
        spec = json.loads((state / f"regression_specs/owner_{name}.json").read_text())
        images = {panel: Path(path).parts[-3:] for panel, path in spec["images"].items()}
        check(f"regress: {name} paths identify the original pictures by SHA",
              images == {p: ("artstore", sha[:2], sha + ".png") for p, sha in shas[spec["subject"]].items()})

    # RIMMANDRAKE_RESTORE_ART_EVAL_REGRESSION_PICTURES_...: every other row's picture is a committed file with the bytes
    # that were judged. He purged the Peeper and Danglemaw facings from the artstore, so those two rows hold the judge's
    # own copy (image_sha256: pixel-identical, encoded again); every other file is the original (source_sha256).
    import cards as C
    recs = {(r["subject"], r["candidate"]): r for r in map(json.loads, history.read_text().splitlines())}
    for row in map(json.loads, (state / "regression.jsonl").read_text().splitlines()):
        spec = C.pilot_spec(row["pilot"]) if row.get("pilot") else C.load_spec(P.ROOT / row["spec"])
        if any("artstore" in str(p) for p in C.source_files(spec).values()):
            continue
        rec, bad = recs.get((spec["subject"], spec["candidate"])), []   # a truth-set row has no judged record: files only
        for panel, f in C.source_files(spec).items():
            f = Path(f) if Path(f).is_absolute() else P.ROOT / f    # a spec may name a repo-relative picture
            if P.ROOT / "infrastructure" not in f.parents or not f.is_file() \
                    or (rec is not None
                        and C.sha256_file(f) not in (rec["source_sha256"][panel], rec["image_sha256"][panel + ".png"])):
                bad.append((panel, str(f)))
        check(f"regress: {spec['subject']} {spec['candidate']} pictures are committed"
              + (" and are the judged ones" if rec is not None else " (no judged record: files only)"), not bad, bad)

    # a known miss is still a failed row; regress names it apart from a row that fails for a new reason
    row = {"expect": "ACCEPT", "known_miss": "CL-900"}
    check("regress: a known miss never passes", runner.regress_row(row, "X", "REGEN")["pass"] is False
          and runner.regress_row(row, "X", "REGEN")["known_miss"] == "CL-900")
    check("regress: a known miss that is now judged right passes and is no miss",
          runner.regress_row(row, "X", "ACCEPT")["pass"] is True and "known_miss" not in runner.regress_row(row, "X", "ACCEPT"))
    check("regress: an unmeasured known miss is unmeasured, not a miss",
          runner.regress_row(row, "X", "HOLD_ERROR")["unmeasured"] and "known_miss" not in runner.regress_row(row, "X", "HOLD_ERROR"))
    check("regress: a wrong row with no known_miss names none", "known_miss" not in runner.regress_row({"expect": "ACCEPT"}, "X", "REGEN"))

def regression_resume_mixes_plant_versions():
    import shutil
    from unittest.mock import patch
    from PIL import Image
    import runner as RN

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        refs = td / "refs"
        shutil.copytree(P.REFS, refs)
        for panel in ("single", "scale"):
            Image.new("RGBA", (64, 64), (90, 120, 60, 255)).save(td / f"{panel}.png")
        imgs = {p: str(td / f"{p}.png") for p in ("single", "scale")}
        rows = []
        for subject in ("RM_Shadefern", "RM_Dewblade"):
            path = td / f"{subject}.json"
            path.write_text(json.dumps({"subject": subject, "candidate": "B", "template": "plant",
                                        "module": "bush", "images": imgs}))
            rows.append({"spec": str(path), "expect": "ACCEPT"})
        (td / "regression.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        calls = []

        class Mock(RN.Reviewers):
            def opus(self, prompt, card_dir):
                card = json.loads((card_dir / "card.json").read_text())
                calls.append(card["subject"])
                items = P.checklist_for(P.load_template("plant"), "bush", P.card_facts(card))
                return json.dumps(opus_reply(items)), {"models_reported": ["mock"]}

        with patch.object(RN, "STATE", td), patch.object(RN, "PROMPTS", refs / "prompts"), \
                patch.object(P, "REFS", refs), patch.object(RN, "storage_root", return_value=td / "work"), \
                patch.dict("os.environ", ART_LEDGER_DIR=str(td / "art-ledger")):
            first = RN.regress(rev=Mock(), run_id="plant_resume", max_new=1)
            assert first.get("incomplete") == 1 and calls == ["RM_Shadefern"], (first, calls)
            template = refs / "templates/plant.md"
            original = template.read_text()
            template.write_text(original + "\nA revised plant review instruction.\n")
            refused = False
            try:
                RN.regress(rev=Mock(), run_id="plant_resume")
            except SystemExit as e:
                refused = "prompt versions" in str(e)
            check("regression_resume_mixes_plant_versions", refused and calls == ["RM_Shadefern"],
                  f"refused={refused}, judged={calls}")
            template.write_text(original)
            manifest = td / "runs/plant_resume/run.json"
            meta = json.loads(manifest.read_text())
            meta["versions_key"] = RN.versions_key(RN.prompt_versions("creature"))
            manifest.write_text(json.dumps(meta))
            for case in ("creature-only fingerprint", "missing manifest"):
                refused = False
                try:
                    RN.regress(rev=Mock(), run_id="plant_resume")
                except SystemExit as e:
                    refused = "prompt versions" in str(e)
                check(f"regression_resume_mixes_plant_versions ({case})",
                      refused and calls == ["RM_Shadefern"], f"refused={refused}, judged={calls}")
                manifest.unlink(missing_ok=True)


def raw_reviews_missing_from_run_record():
    from unittest.mock import patch
    from PIL import Image
    import round_series as RS
    import runner as RN

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        image = td / "plant.png"
        Image.new("RGBA", (64, 64), (90, 120, 60, 255)).save(image)
        spec = {"subject": "RM_TestPlant", "template": "plant", "module": "bush", "owner_kept": False,
                "target_texpath": "Plants/TestPlant", "images": {"single": str(image), "scale": str(image)}}
        items = P.checklist_for(P.load_template("plant"), "bush", P.card_facts(spec))
        opus = "The panel warrants a second look.\n```json\n" + json.dumps(opus_reply(items, overall="weak")) + "\n```\n"
        gpt = "My review follows.\r\n" + json.dumps({"schema": "rm-art-eval/gpt@v1", "verdict": "regen"})
        attempts = iter(["The first reply has no JSON.\n", opus])

        class Mock(RN.Reviewers):
            def opus(self, prompt, card_dir):
                return next(attempts), {}

            def gpt(self, prompt, images, work):
                return gpt, {}

            def regen(self, prompt, work):
                return json.dumps({"prompt": "A bush with pale leaves."}), {}

        with patch.object(RN, "STATE", td), patch.object(RS, "RESETS", td / "round_resets.jsonl"), \
                patch.dict("os.environ", ART_LEDGER_DIR=str(td / "art-ledger")):
            RN.run([spec], "raw_reviews", rev=Mock(), work_root=td / "work")
        rec = json.loads((td / "runs/raw_reviews/decisions.jsonl").read_text())
        assert rec["decision"] == "REGEN" and rec["opus"]["band"] == "WEAK" and rec["gpt"]["outcome"] == "REGEN", rec
        raw = rec.get("reviewer_raw")
        check("raw_reviews_missing_from_run_record",
              raw == {"opus": ["The first reply has no JSON.\n", opus], "gpt": [gpt]},
              f"raw attempts in decisions.jsonl: {raw!r}")


def departures_checks():
    """ARTEVAL_DEPARTURES_TUNE_ALMOST_EVERYTHING: a departure the description does not state never reaches a card."""
    import cards as C
    import fauna_spec as FS
    v = P.prompt_version(P.REFS / "prompts" / "departures_brief.md")
    check("departures prompt is the grounded version", v["tag"] == C.BRIEF_TAG and "quote" in
          (P.REFS / "prompts" / "departures_brief.md").read_text(), v)
    desc = ("A venomous snake of the burning undergrowth. Its fangs are long and hollow, and a ridge of bony spines "
            "runs down its back.")
    reply = {"departures": [
        {"feature": "Scales charred to ash-grey and black, cracked like burnt ground", "quote": "charred ash-grey scales"},
        {"feature": "Oversized fangs that glow ember-hot at the tips", "quote": "glowing fangs"},
        {"feature": "Shown coiled tight, half-buried in ash", "quote": ""},
        {"feature": "Long hollow fangs", "quote": "fangs are  long and HOLLOW"},
        {"feature": "A ridge of bony spines down the back", "quote": "a ridge of bony spines runs down its back."},
        "a bare string departure"]}
    kept, dropped = C.ground_departures(reply["departures"], desc)
    check("grounding keeps only departures the description states",
          [d["feature"] for d in kept] == ["Long hollow fangs", "A ridge of bony spines down the back"]
          and len(dropped) == 4, (kept, dropped))
    old = C.BRIEFS
    with tempfile.TemporaryDirectory() as td:
        C.BRIEFS = Path(td)
        try:
            calls = []
            spec = {"subject": "RM_Flamefang", "description": desc, "module": "serpentine"}
            (Path(td) / "RM_Flamefang.json").write_text(json.dumps({     # the 2026-10-23 v2 brief, verbatim shape
                "departures": ["Scales charred to ash-grey and black, cracked like burnt ground",
                               "Shown coiled tight, half-buried in ash and smouldering roots"],
                "earth_body_named": True, "body_plan": "serpentine",
                "prompt_version": {"tag": "departures_brief@v2", "sha": "9cda888a5233"}}))
            s1 = C.apply_brief(dict(spec, departures=["baked into a saved spec"]))
            check("a pre-v3 brief puts no departures on a card (and overrides a saved spec's)",
                  s1["departures"] == [] and s1.get("departures_stale") == "departures_brief@v2", s1)
            check("audit-briefs flags the stale brief", C.audit_briefs(["RM_Flamefang"], {"RM_Flamefang": desc}) != [])
            wrote = FS.ensure_brief(spec, call=lambda p: (calls.append(p), (json.dumps(reply), {"models_reported": ["m"]}))[1])
            b = json.loads((Path(td) / "RM_Flamefang.json").read_text())
            check("ensure_brief rewrites a stale brief, grounded, with what it dropped",
                  wrote and len(calls) == 1 and desc in calls[0] and b["prompt_version"]["tag"] == C.BRIEF_TAG
                  and len(b["departures"]) == 2 and len(b["dropped"]) == 4, b)
            check("ensure_brief leaves a current brief alone", FS.ensure_brief(spec, call=lambda p: 1 / 0) is False)
            s2 = C.apply_brief(dict(spec))
            check("a v3 brief's grounded departures reach the card",
                  s2["departures"] == ["Long hollow fangs", "A ridge of bony spines down the back"]
                  and "departures_stale" not in s2, s2)
            s3 = C.apply_brief(dict(spec, description="A venomous snake. Its fangs are long and hollow."))
            check("a departure the edited description no longer states is dropped at card time",
                  s3["departures"] == ["Long hollow fangs"], s3)
            check("audit-briefs passes a current grounded brief", C.audit_briefs(["RM_Flamefang"], {"RM_Flamefang": desc}) == [])
            facing = C.apply_brief(dict(spec, subject="RM_Flamefang_n",
                                       artpipe_job="arteval_RM_Flamefang_s1r3_n",
                                       departures=["old invented departure"], earth_body_named=False))
            check("a facing-audit card uses the race brief instead of stale saved departures",
                  facing["departures"] == ["Long hollow fangs", "A ridge of bony spines down the back"], facing)
            variant = C.apply_brief(dict(spec, subject="RM_Flamefang_n__alternate",
                                        artpipe_job="direct_whole_RM_Flamefang_r1_n",
                                        description="A venomous snake. Its fangs are long and hollow.",
                                        departures=["old invented departure"]))
            check("a tagged facing variant re-grounds the race brief against the current description",
                  variant["departures"] == ["Long hollow fangs"], variant)
            (Path(td) / "RM_Flamefang_n.json").write_text(json.dumps({
                "departures": [{"feature": "Long hollow fangs", "quote": "fangs are long and hollow"}],
                "earth_body_named": True, "body_plan": "serpent",
                "prompt_version": {"tag": C.BRIEF_TAG}}))
            literal = C.apply_brief(dict(spec, subject="RM_Flamefang_n", departures=["stale"]))
            check("a literal name ending in n keeps its own brief without audit-tag evidence",
                  literal["departures"] == ["Long hollow fangs"] and literal["earth_body_named"] is True, literal)

        finally:
            C.BRIEFS = old


def load_spec_checks():
    """A relative picture path in a spec is relative to the repo root wherever it sits: a string, a list item or a dict
    value of `images` (owner_RM_FireHawk_birdA_af2991860e.json holds `flight` as a list). Fresh read, 2026-11-28."""
    import os
    import cards as C
    with tempfile.TemporaryDirectory() as td:
        sp = Path(td) / "spec.json"
        sp.write_text(json.dumps({"subject": "RM_T", "images": {"south": "a/s.png", "flight": ["a/f1.png", "a/f2.png"],
                                                                "parts": {"wing": "a/w.png"}, "n": 3}}))
        cwd = os.getcwd()
        os.chdir(td)                      # a working directory that is not the repo root
        try:
            im = C.load_spec(sp)["images"]
        finally:
            os.chdir(cwd)
        root = str(C.ROOT)
        check("load_spec roots a string picture path", im["south"] == str(C.ROOT / "a/s.png"), im["south"])
        check("load_spec roots each picture path of a list", im["flight"] == [str(C.ROOT / "a/f1.png"),
                                                                         str(C.ROOT / "a/f2.png")], im["flight"])
        check("load_spec roots each picture path of a dict", im["parts"] == {"wing": str(C.ROOT / "a/w.png")}, im["parts"])
        check("load_spec leaves a value that is no path", im["n"] == 3 and root, im["n"])


def policy_regression_checks():
    pol = P.load_policy()
    swim = P.card_facts({"invented": True, "module": "swimmer"})
    serpentine_swim = swim | {"body_plan:serpentine"}
    for code, facts in (("F_SOUTH_NOT_FRONT", swim), ("F_TOPDOWN", swim),
                        ("F_TOPDOWN", serpentine_swim)):
        reply = opus_reply([], findings=[{"code": code, "confidence": 0.9}])
        band, _ = P.opus_band(reply, [], facts, pol)
        check(f"swimmer: {code} prevents auto-accept for {sorted(facts)}", band == "REALLY_BAD", band)
    check("a non-swimmer serpentine creature keeps its overhead allowance",
          P.severity("F_TOPDOWN", {"body_plan:serpentine"}, pol) == "polish")

    first = {"code": "F_NORTH_FACE", "confidence": 0.5, "where": "tile 1", "fix": "rear view"}
    second = dict(first, where="tile 2", fix="hide the eyes")
    _, detail = P.opus_band(opus_reply([], findings=[first, second]), [], swim, pol)
    concerns = P.concerns_from(detail)
    for evidence, expected in (("fine", {"rear view", "hide the eyes"}),
                               ("the first tile shows the tail and haunches", {"hide the eyes"})):
        reply = {"verdict": "strong_accept", "concerns": [
            {"id": concerns[0]["id"], "answer": "refuted", "evidence": evidence}]}
        outcome, gpt_detail = P.gpt_outcome(reply, concerns, swim, pol)
        findings = P.regen_findings(detail, gpt_detail, reply)
        fixes = {finding["fix"] for finding in findings}
        check(f"regen keeps each unsettled fix with evidence {evidence!r}",
              outcome == "REGEN" and fixes == expected, (outcome, fixes))


def fauna_digest_checks():
    """fauna_digest must include series>=1 candidates (s1r1, s2r3), pick the latest candidate chronologically
    rather than by alphabetical run name, and locate card images at spec_key(rec) with legacy subject fallback."""
    from unittest.mock import patch

    import fauna_digest as DG
    import runner as RN

    with tempfile.TemporaryDirectory() as temp:
        td = Path(temp)
        runs = td / "infrastructure/state/art_eval/runs"
        # Deliberately name the newer s1r1 run alphabetically BEFORE the older r1 run (like fauna_fin_20261107 vs fauna_pyrelands_r1_03)
        # and include an adopted run with s2r1 whose name sorts AFTER fauna_*.
        for rid, rec in [
            ("fauna_first", {"subject": "RM_Digest", "candidate": "live", "decision": "REGEN",
                             "at": "2026-10-23T09:44:16-07:00", "opus": {"band": "REALLY_BAD"}, "reasons": ["first fail"]}),
            ("fauna_pyrelands_r1_03", {"subject": "RM_Digest", "candidate": "r1", "decision": "REGEN",
                                       "at": "2026-10-23T10:14:46-07:00", "opus": {"band": "REALLY_BAD"}, "reasons": ["r1 fail"]}),
            ("fauna_auto_20261107", {"subject": "RM_Digest", "candidate": "s1r2", "decision": "ACCEPT",
                                     "at": "2026-11-07T17:16:45-08:00", "opus": {"band": "GOOD"}, "reasons": ["s1r2 good"]}),
            ("judgestall_20261106", {"subject": "RM_Digest", "candidate": "s1r1", "decision": "REGEN",
                                     "at": "2026-11-06T12:00:00-08:00", "opus": {"band": "WEAK"}, "reasons": ["adopted fail"]}),
        ]:
            d = runs / rid
            d.mkdir(parents=True, exist_ok=True)
            (d / "decisions.jsonl").write_text(json.dumps(rec) + "\n")
        (td / "infrastructure/state/art_eval/fauna_run_adoptions.jsonl").write_text(
            json.dumps({"at": "2026-11-06T13:00:00-08:00", "run": "judgestall_20261106", "why": "test"}) + "\n"
        )
        # Write modern spec_key cards for live and s1r2, plus a legacy subject-only card for r1.
        for rel in (
            "runs/fauna_first/RM_Digest__live/facings.png",
            "runs/fauna_first/RM_Digest__live/scale.png",
            "runs/fauna_pyrelands_r1_03/RM_Digest/facings.png",
            "runs/fauna_auto_20261107/RM_Digest__s1r2/facings.png",
        ):
            p = td / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"png")
        cmp_s1 = td / "fauna_cands/cmp/RM_Digest_s1r2"
        cmp_s1.mkdir(parents=True, exist_ok=True)
        (cmp_s1 / "compare.json").write_text(json.dumps({"winner": "B", "install_b": True, "reason": "cleaner"}))

        out = td / "digest.md"
        with patch.object(DG, "ROOT", td), patch.object(RN, "storage_root", return_value=td):
            DG.main(["Pyrelands", "--roster", "RM_Digest", "--out", str(out)])
        txt = out.read_text()
        check("fauna_digest: includes series>=1 candidates in round count and detail",
              "| RM_Digest | REGEN (REALLY_BAD) | | 3 |" in txt and "candidate s1r2 `fauna_auto_20261107`: ACCEPT" in txt,
              txt.splitlines()[6:8])
        check("fauna_digest: outcome uses chronologically latest candidate (not alphabetically last run)",
              "candidate s1r2: ACCEPT, not installed" in txt, txt.splitlines()[6:8])
        check("fauna_digest: detail lists candidates in chronological order (r1 -> s1r1 -> s1r2)",
              0 <= txt.find("candidate r1 ") < txt.find("candidate s1r1 ") < txt.find("candidate s1r2 "),
              (txt.find("candidate r1 "), txt.find("candidate s1r1 "), txt.find("candidate s1r2 ")))
        check("fauna_digest: reports head-to-head for series>=1 candidate",
              "head-to-head: winner B, install_b True - cleaner" in txt)
        check("fauna_digest: finds spec_key card images for live and candidate runs, and falls back to legacy subject dir",
              "RM_Digest__live" in txt and "scale.png" in txt and "RM_Digest__s1r2" in txt
              and "fauna_pyrelands_r1_03/RM_Digest/facings.png" in txt.replace("\\", "/"),
              [line for line in txt.splitlines() if "saw `" in line])


def canvas_size_checks():
    """One body drawn on a 256 canvas and on 512 canvases is one size in game (all facings fill one drawSize quad),
    so the judge's facing panel and measured heights must show it as one size."""
    import cards as C
    from PIL import Image, ImageDraw

    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        files = {}
        for face, side in (("south", 512), ("east", 256), ("north", 512)):
            im = Image.new("RGBA", (side, side), (0, 0, 0, 0))
            ImageDraw.Draw(im).rectangle([side // 4, side // 4, side * 3 // 4 - 1, side * 3 // 4 - 1], fill=(200, 0, 0, 255))
            files[face] = td / f"{face}.png"
            im.save(files[face])
        h = C.gates(files)["visible_height_px"]
        check("canvas: a 256 view and 512 views of one body measure one height", len(set(h.values())) == 1, h)
        panel = C.strip([files[f] for f in files], list(files), same_quad=True)
        heights = []
        for n in range(3):
            tile = panel.crop((n * 512, 0, (n + 1) * 512, 512))
            red = tile.point(lambda v: v).convert("RGB")
            ys = [y for y in range(512) for x in range(250, 262) if red.getpixel((x, y)) == (200, 0, 0)]
            heights.append(max(ys) - min(ys) + 1 if ys else 0)
        check("canvas: all facings are visible and drawn at one size",
              min(heights) > 0 and len(set(heights)) == 1, heights)


def main():
    from unittest.mock import patch
    import round_series as RS

    with tempfile.TemporaryDirectory() as td:
        state = Path(td)
        with patch.dict("os.environ", RM_DATA_ROOT=td, ART_EVAL_WORK=str(state / "work"),
                        ARTPIPE_STATE_DIR=str(state / "artpipe"), ART_LEDGER_DIR=str(state / "art-ledger"),
                        ARTSTORE=str(state / "artstore")), \
                patch.object(RS, "RESETS", state / "round_resets.jsonl"), \
                patch.object(RS, "ADOPTIONS", state / "fauna_run_adoptions.jsonl"):
            return run_checks()


def run_checks():
    load_spec_checks()
    policy_regression_checks()
    pol = P.load_policy()
    check("policy version", pol["version"].startswith("severity@"), pol.get("version"))
    for t in P.TEMPLATES:
        tpl = P.load_template(t)
        check(f"template {t} parses", tpl["template"] == t and tpl["checklist"], t)
        for it in tpl["checklist"]:
            check(f"template {t} item {it['id']} code known", it["code"] in pol["codes"], it["code"])
        check(f"template {t} module text sent", "```json" not in tpl["module_text"], t)
    for name in ("preamble", "opus_first_pass", "gpt_targeted_second_look", "regen_prompt_edit"):
        v = P.prompt_version(P.REFS / "prompts" / f"{name}.md")
        check(f"prompt {name} versioned", v["tag"].startswith(name + "@"), v)

    # --- severity is policy's, with the pilot's tolerances
    inv = P.card_facts({"invented": True})
    check("earthly blocks invented", P.severity("STYLE_EARTHLY", inv, pol) == "blocking")
    check("earthly polish when earth body named", P.severity("STYLE_EARTHLY", P.card_facts({"invented": True, "earth_body_named": True}), pol) == "polish")
    check("topdown polish on wall clinger", P.severity("F_TOPDOWN", P.card_facts({"body_plan": "wall_clinger"}), pol) == "polish")
    check("topdown blocks a walker", P.severity("F_TOPDOWN", inv, pol) == "blocking")
    # the owner, 2026-12-02, of the fish front/back redraws: "I don't mind the diagonal nature of the front/back images."
    swim = P.card_facts({"invented": True, "module": "swimmer"})
    walk = P.card_facts({"invented": True, "module": "walker"})
    check("south-not-front blocks a walker", P.severity("F_SOUTH_NOT_FRONT", walk, pol) == "blocking")
    check("topdown blocks a walker card", P.severity("F_TOPDOWN", walk, pol) == "blocking")
    check("a north face still blocks a swimmer", P.severity("F_NORTH_FACE", swim, pol) == "blocking")
    # RIMMANDRAKE_ENACT_DIAGONAL_FRONT_BACK_WHEN_HEAD_ON_SHRINKS_ANIMAL: the owner, 2026-12-02, "If the animal doesn't
    # lend itself to look at head-on, turning it a little diagonal helps." The reviewer reads the allowance in the code
    # table and the checklist question for EVERY module (Vhakk, a long low walker, has the walker module), and the
    # tilted side view stays a fault. The severity stays blocking: the reviewer decides whether the diagonal is right.
    tpl_c = P.load_template("creature")
    for mod in ("walker", "swimmer"):
        items_c = P.checklist_for(tpl_c, mod, P.card_facts({"invented": True, "module": mod}))
        import runner as RN_c
        table = RN_c.codes_table(pol, items_c, "creature")
        for code in ("F_SOUTH_NOT_FRONT", "F_TOPDOWN"):
            row = next((ln for ln in table.splitlines() if f"`{code}`" in ln), "")
            check(f"{mod}: the {code} row allows a diagonal of a long body", "long low walker" in row and "diagonal" in row, row)
        srow = next((ln for ln in table.splitlines() if "`F_SOUTH_NOT_FRONT`" in ln), "")
        check(f"{mod}: the F_SOUTH_NOT_FRONT row keeps the tilted side view a fault", "tilted side view" in srow, srow)
        qs = {i["id"]: i["q"] for i in items_c}
        check(f"{mod}: SOUTH_FRONT asks with the diagonal allowance", "diagonal" in qs.get("SOUTH_FRONT", "")
              and "tilted side view" in qs.get("SOUTH_FRONT", ""), qs.get("SOUTH_FRONT"))
        check(f"{mod}: NO_OVERHEAD does not count a raised diagonal of a long body as overhead",
              "diagonal" in qs.get("NO_OVERHEAD", ""), qs.get("NO_OVERHEAD"))
    check("scale is polish", P.severity("SCALE_WRONG", inv, pol) == "polish")
    check("unknown code fails closed", P.severity("MADE_UP", inv, pol) == "blocking")

    tpl = P.load_template("creature")
    items = P.checklist_for(tpl, "walker", inv)
    ids = {i["id"] for i in items}
    check("walker gets facing items", {"SOUTH_FRONT", "NORTH_REAR", "ALIEN"} <= ids, ids)
    check("walker has no catch items", "CATCH_DEAD" not in ids, ids)
    citems = P.checklist_for(tpl, "catch", inv)
    cids = {i["id"] for i in citems}
    check("catch skips facings, has pose", "NORTH_REAR" not in cids and "CATCH_DEAD" in cids, cids)
    check("departures item only with departures", "DEPARTURES" in {i["id"] for i in P.checklist_for(tpl, "walker", P.card_facts({"invented": True, "departures": ["x"]}))})

    # --- the Opus band
    band, d = P.opus_band(opus_reply(items), items, inv, pol)
    check("clean -> GOOD", band == "GOOD", (band, d))
    band, d = P.opus_band(opus_reply(items, findings=[{"code": "SCALE_WRONG", "confidence": 0.9}]), items, inv, pol)
    check("polish only -> GOOD", band == "GOOD", band)
    # the pilot's Opus failure: sees the Earth animal, calls it minor, says good -> policy blocks
    r = opus_reply(items, findings=[{"code": "STYLE_EARTHLY", "confidence": 0.85, "model_severity": "polish"}])
    band, d = P.opus_band(r, items, inv, pol)
    check("model-minor earthly is REALLY_BAD by policy", band == "REALLY_BAD", band)
    check("severity disagreement recorded", "STYLE_EARTHLY" in d["severity_disagreements"], d)
    band, d = P.opus_band(opus_reply(items, findings=[{"code": "STYLE_EARTHLY", "confidence": 0.5}]), items, inv, pol)
    check("low-confidence blocking -> WEAK", band == "WEAK", band)
    band, d = P.opus_band(opus_reply(items, unreadable=("NORTH_REAR",)), items, inv, pol)
    check("unreadable item -> WEAK, never GOOD", band == "WEAK" and d["incomplete"], (band, d))
    band, d = P.opus_band(opus_reply(items, fail=("NORTH_REAR",)), items, inv, pol)
    check("checklist fail without finding -> synthetic blocking, WEAK", band == "WEAK" and d["blocking"][0]["code"] == "F_NORTH_FACE", (band, d))
    band, d = P.opus_band(opus_reply(items, overall="weak"), items, inv, pol)
    check("model doubt keeps it off GOOD", band == "WEAK", band)
    band, d = P.opus_band(opus_reply(items, findings=[{"code": "X_BLANK", "confidence": 0.2}]), items, inv, pol)
    check("gross at any confidence -> REALLY_BAD", band == "REALLY_BAD", band)

    # --- schema
    try:
        P.validate_opus({"schema": "rm-art-eval/opus@v1", "checklist": {}, "findings": [], "overall": "good"}, items)
        check("missing checklist answers refused", False)
    except P.SchemaError:
        pass
    check("parse fenced reply", P.parse_reply('note\n```json\n{"a": 1}\n```')["a"] == 1)

    # --- GPT targeted second look
    band, d = P.opus_band(opus_reply(items, findings=[{"code": "F_NORTH_FACE", "confidence": 0.5}]), items, inv, pol)
    ks = P.concerns_from(d)
    check("one concern per blocking finding", len(ks) == 1 and ks[0]["code"] == "F_NORTH_FACE", ks)
    good = {"schema": "rm-art-eval/gpt@v1", "verdict": "strong_accept", "findings": [],
            "concerns": [{"id": "K1", "answer": "refuted", "evidence": "north tile shows haunches and tail, no eyes"}]}
    check("strong accept with evidence -> ACCEPT", P.gpt_outcome(good, ks, inv, pol)[0] == "ACCEPT")
    bare = json.loads(json.dumps(good)); bare["concerns"][0]["evidence"] = "fine"
    check("refuted without evidence -> REGEN", P.gpt_outcome(bare, ks, inv, pol)[0] == "REGEN")
    own = json.loads(json.dumps(good)); own["findings"] = [{"code": "ALPHA_HALO", "confidence": 0.6}]
    check("strong accept with own blocking -> REGEN", P.gpt_outcome(own, ks, inv, pol)[0] == "REGEN")
    pol_only = json.loads(json.dumps(good)); pol_only["findings"] = [{"code": "LEGIB_32", "confidence": 0.9}]
    check("strong accept with polish only -> ACCEPT", P.gpt_outcome(pol_only, ks, inv, pol)[0] == "ACCEPT")
    unsure = json.loads(json.dumps(good)); unsure["verdict"] = "unsure"
    check("unsure -> REGEN", P.gpt_outcome(unsure, ks, inv, pol)[0] == "REGEN")
    check("doubt-only weak still asks GPT something", P.concerns_from({"blocking": [], "incomplete": [], "model_overall": "weak"}))

    # --- routing
    check("GOOD -> ACCEPT", P.after_opus("GOOD", {}) == "ACCEPT")
    check("REALLY_BAD -> REGEN", P.after_opus("REALLY_BAD", {}) == "REGEN")
    check("WEAK -> GPT", P.after_opus("WEAK", {}) == "GPT")
    check("kept art without a revert record is held", P.after_opus("REALLY_BAD", {"owner_kept": True}) == "HOLD_KEPT")
    kc = {"owner_kept": True, "kept_install": [{"mod": "SWBestiary", "rel": "a/b_south.png", "sha": "f" * 64}]}
    check("kept art with a revert record is redrawn when really bad", P.after_opus("REALLY_BAD", kc) == "REGEN")
    check("kept art weak goes to GPT", P.after_opus("WEAK", kc) == "GPT")
    rc = P.revert_commands(kc, "x → REVERT")
    check("revert is art.py install of the kept sha with --by-card", rc and rc[0][2] == "install" and "f" * 64 in rc[0] and "--by-card" in rc[0], rc)
    check("replaces_kept on REGEN and on an ACCEPTed redraw, not on holds/escalate/unkept", P.replaces_kept(kc, "REGEN") and P.replaces_kept(kc, "ACCEPT") and not P.replaces_kept(kc, "ESCALATE") and not P.replaces_kept(kc, "HOLD_KEPT") and not P.replaces_kept({}, "ACCEPT"))
    check("regen round 1", P.cap_regen("REGEN", 0, 3) == ("REGEN", 1))
    check("regen round 3 allowed", P.cap_regen("REGEN", 2, 3) == ("REGEN", 3))
    check("4th regen escalates", P.cap_regen("REGEN", 3, 3) == ("ESCALATE", 3))
    check("accept untouched by cap", P.cap_regen("ACCEPT", 5, 3) == ("ACCEPT", 5))
    card = {"module": "catch", "panels": {"single": 1, "scale": 1, "living_reference": 1}}
    check("catch follows living REGEN", P.pre_route(card, tpl, "REGEN") == "REGEN_AFTER_SOURCE")
    check("catch proceeds when living accepted", P.pre_route(card, tpl, "ACCEPT") is None)
    check("catch without living ref held", P.pre_route({"module": "catch", "panels": {"single": 1, "scale": 1}}, tpl, None) == "HOLD_INPUT")
    mtpl = P.load_template("machine")
    check("machine without capture held", P.pre_route({"module": "machine", "panels": {"south": 1, "facings": 1, "scale": 1}}, mtpl, None) == "HOLD_INPUT")
    ids = lambda mod: {it["id"] for it in P.checklist_for(mtpl, mod, set())}
    check("structure module skips BORE/PORTS, part keeps them",
          not ids("structure") & {"BORE", "PORTS"} and {"BORE", "PORTS"} <= ids("part") and "MATERIAL" in ids("structure"))

    check("wall-mounted needs wall context", P.pre_route({"module": "wall_mounted", "panels": {"south": 1, "facings": 1, "scale": 1}}, mtpl, None) == "HOLD_INPUT")
    mids = {i["id"] for i in P.checklist_for(mtpl, "wall_mounted", P.card_facts({"ports": ["east side"]}))}
    check("wall lean + ports checked", {"WALL_LEAN", "PORTS_DRAWN"} <= mids, mids)
    check("ports item absent without ports", "PORTS_DRAWN" not in {i["id"] for i in P.checklist_for(mtpl, "reel", P.card_facts({}))})

    # --- regen findings
    band, d = P.opus_band(opus_reply(items, findings=[{"code": "F_NORTH_FACE", "confidence": 0.5, "fix": "rear view"},
                                                      {"code": "STYLE_CARTOON", "confidence": 0.5, "fix": "realistic"}]), items, inv, pol)
    ks = P.concerns_from(d)
    g = {"schema": "rm-art-eval/gpt@v1", "verdict": "regen", "findings": [{"code": "ALPHA_HALO", "confidence": 0.7, "fix": "clean cut-out"}],
         "concerns": [{"id": ks[0]["id"], "answer": "refuted", "evidence": "the north tile shows the tail end only"},
                      {"id": ks[1]["id"], "answer": "confirmed", "evidence": "glossy eyes"}]}
    out, gd = P.gpt_outcome(g, ks, inv, pol)
    rf = {f["code"] for f in P.regen_findings(d, gd, g)}
    check("regen fixes confirmed + GPT's own, drops refuted", rf == {"STYLE_CARTOON", "ALPHA_HALO"}, rf)
    g_bad = dict(g, concerns=g["concerns"] + ["not a card", None, 7])
    try:
        rf2 = {f["code"] for f in P.regen_findings(d, gd, g_bad)}
    except Exception as e:  # noqa: BLE001 -- the check is that nothing raises
        rf2 = repr(e)
    check("regen_findings skips a non-dict concern", rf2 == {"STYLE_CARTOON", "ALPHA_HALO"}, rf2)
    unread = {f["code"] for f in P.regen_findings(d, None, g)}
    check("raw GPT refutation without a normalized outcome keeps every Opus finding",
          unread == {"F_NORTH_FACE", "STYLE_CARTOON"}, unread)
    # Bare refutation (< min_evidence): gpt_outcome leaves K1 unsettled -> REGEN, so regen_findings must keep it
    band_b, d_b = P.opus_band(opus_reply(items, findings=[{"code": "F_NORTH_FACE", "confidence": 0.5, "fix": "rear view"}]), items, inv, pol)
    ks_b = P.concerns_from(d_b)
    bare_g = {"schema": "rm-art-eval/gpt@v1", "verdict": "strong_accept", "findings": [],
              "concerns": [{"id": ks_b[0]["id"], "answer": "refuted", "evidence": "fine"}]}
    out_b, gd_b = P.gpt_outcome(bare_g, ks_b, inv, pol)
    rf_b = [f["code"] for f in P.regen_findings(d_b, gd_b, bare_g)]
    check("regen_findings keeps a finding whose GPT refutation failed the evidence bar",
          out_b == "REGEN" and rf_b == ["F_NORTH_FACE"], (out_b, gd_b, rf_b))
    # Two findings with the same code: refuting K1 must not drop confirmed K2
    _, d_dup = P.opus_band(opus_reply(items, findings=[
        {"code": "F_TOPDOWN", "where": "south", "confidence": 0.5, "fix": "eye-level south"},
        {"code": "F_TOPDOWN", "where": "north", "confidence": 0.5, "fix": "eye-level north"}]), items, inv, pol)
    ks_dup = P.concerns_from(d_dup)
    g_dup = {"schema": "rm-art-eval/gpt@v1", "verdict": "regen", "findings": [],
             "concerns": [{"id": ks_dup[0]["id"], "answer": "refuted", "evidence": "south view is eye-level from the front"},
                          {"id": ks_dup[1]["id"], "answer": "confirmed", "evidence": "north view looks straight down from above"}]}
    _, gd_dup = P.gpt_outcome(g_dup, ks_dup, inv, pol)
    rf_dup = [f.get("where") for f in P.regen_findings(d_dup, gd_dup, g_dup)]
    check("regen_findings refutes per concern id so a refuted sibling does not drop a confirmed same-code finding",
          rf_dup == ["north"], rf_dup)
    fail_code = next(i["code"] for i in items if i["id"] == "NORTH_REAR")
    pol_hi = json.loads(json.dumps(pol)); pol_hi["codes"][fail_code]["polish_below_confidence"] = 0.95
    band, d2 = P.opus_band(opus_reply(items, fail=("NORTH_REAR",)), items, inv, pol_hi)
    check("synthetic checklist fail stays blocking under a polish floor above 0.7",
          band == "WEAK" and [f["code"] for f in d2["blocking"]] == [fail_code], (band, d2))
    rp = P.deterministic_regen_prompt({"subject": "RM_Test", "description": "a beast", "departures": ["six legs"]},
                                      [{"code": "STYLE_EARTHLY", "fix": "six legs, three per side"}])
    check("anatomy regen drops the reference", rp["reference"] == "none" and "six legs" in rp["prompt"], rp)
    # a facing-truth FLAG faults geometry only: the round's own prompt (the design) is kept, plus the fix
    # (RIMMANDRAKE_FIX_FACING_REGEN_KEEPS_PROMPT_GIANT_WENT_GENERIC: the furnace-beast's giant redraw came back
    # as a description-only prompt and lost its proportions, palette and seams)
    import cards as C
    import runner as R
    saved = (C.build_card, C.source_files, P.load_template, P.card_facts, P.checklist_for, P.pre_route,
             R.banned_candidates, R.facing_truth)
    try:
        C.build_card = lambda spec, d: {"subject": "RM_Test", "label": "test beast", "description": "a beast",
                                        "card_sha": "x", "image_sha256": {}, "gates": {}, "panels": {}}
        C.source_files = lambda spec: {}
        P.load_template = lambda t: {}
        P.card_facts = lambda card: {}
        P.checklist_for = lambda tpl, mod, facts: []
        P.pre_route = lambda card, tpl, living: None
        R.banned_candidates = lambda spec: []
        R.facing_truth = lambda spec: {"verdict": "FLAG", "plan": "quadruped",
                                       "flags": [{"facing": "south", "key": "d_south", "value": 1.6, "band": [0.64, 1.35]}],
                                       "fixes": {"south": {"action": "rescale", "why": "rescale"}}}
        spec = {"subject": "RM_Test", "template": "creature", "previous_prompt": "A COLOSSAL STONE GIANT, four column legs."}
        with tempfile.TemporaryDirectory() as td_ft:
            rec = R.evaluate(spec, Path(td_ft) / "c1", None, {}, {"max_regen_rounds": 3}, {}, {})
            got = ((rec.get("regen") or {}).get("request") or {}).get("prompt", "")
            check("facing-truth regen keeps the round's prompt and adds the fix",
                  rec.get("decision") == "REGEN" and got.startswith("A COLOSSAL STONE GIANT") and "south view" in got
                  and "a beast" not in got, got)
            spec.pop("previous_prompt")
            rec = R.evaluate(spec, Path(td_ft) / "c2", None, {}, {"max_regen_rounds": 3}, {}, {})
            got = ((rec.get("regen") or {}).get("request") or {}).get("prompt", "")
            check("facing-truth regen with no round prompt falls back to the description", "a beast" in got, got)
    finally:
        (C.build_card, C.source_files, P.load_template, P.card_facts, P.checklist_for, P.pre_route,
         R.banned_candidates, R.facing_truth) = saved

    facing_rescale_checks()

    # --- shadow streaks
    s = json.loads(json.dumps(P.DEFAULT_SETTINGS)); s["shadow"]["creature"]["off_after_consecutive_clean"] = 3
    rows = [{"template": "creature", "at": "1", "override": True, "blocking": True}] + \
           [{"template": "creature", "at": str(i), "override": False} for i in range(2, 5)]
    st = P.shadow_status("creature", rows, s)
    check("3 clean after a blocking override -> eligible", st["eligible_to_turn_off"] and not st["shadow_owed"], st)
    rows.append({"template": "creature", "at": "9", "override": True, "blocking": True})
    check("blocking override resets", P.shadow_status("creature", rows, s)["consecutive_clean"] == 0)
    rows.append({"template": "creature", "at": "99", "override": True, "blocking": False})
    check("polish override does not reset", P.shadow_status("creature", rows, s)["consecutive_clean"] == 1)
    # DST: 01:30-08:00 is LATER than 01:45-07:00 but sorts earlier as text; the override is the later row
    dst = [{"template": "creature", "at": "2026-11-01T01:30:00-08:00", "override": True, "blocking": True},
           {"template": "creature", "at": "2026-11-01T01:45:00-07:00", "override": False}]
    check("shadow_status orders by instant across a DST change",
          P.shadow_status("creature", dst, s)["consecutive_clean"] == 0, P.shadow_status("creature", dst, s))

    # --- criteria ledger: add -> fix -> regression row; overrides need his words
    import ledger as LG
    with tempfile.TemporaryDirectory() as td:
        lp, rp = Path(td) / "l.jsonl", Path(td) / "r.jsonl"
        cid = LG.add("RM_T", "plant", "owner_key", "missed x", "REGEN", path=lp)
        check("ledger ids start CL-001", cid == "CL-001", cid)
        check("second id increments", LG.add("RM_U", "plant", "agent_review", "y", "ACCEPT", path=lp) == "CL-002")
        LG.fix(cid, "moved code", ["a.md"], regression="RM_T:B", expect="ACCEPT", path=lp, reg_path=rp)
        e = LG.entries(lp)
        check("fix folds to fixed with versions", e[cid]["status"] == "fixed" and e[cid]["fixes"][0]["versions_after"].get("severity"), e[cid])
        check("regression row written", json.loads(rp.read_text().splitlines()[0])["expect"] == "ACCEPT")
        try:
            LG.add("RM_V", "plant", "owner_override", "z", "ACCEPT", path=lp)
            check("override without his words refused", False)
        except SystemExit:
            pass
        # a refused fix writes nothing: before 2026-10-26 `--regression` without `--expect` appended the
        # fix event (entry reads "fixed") and only THEN refused, so the miss closed with no regression row
        cid2 = "CL-002"
        try:
            LG.fix(cid2, "moved code", ["a.md"], regression="RM_U:B", expect=None, path=lp, reg_path=rp)
            check("fix --regression without --expect refused", False)
        except SystemExit:
            pass
        check("a refused fix leaves the entry open", LG.entries(lp)[cid2]["status"] == "open", LG.entries(lp)[cid2])
        try:
            LG.fix(cid2, "moved code", ["a.md"], regression="RM_U", expect="ACCEPT", path=lp, reg_path=rp)
            check("fix --regression without a candidate letter refused", False)
        except SystemExit:
            pass
        check("a malformed --regression writes no regression row", len(rp.read_text().splitlines()) == 1)

    # --- runner dry run end to end on a synthetic card (mock reviewers, no model)
    try:
        import runner
        with tempfile.TemporaryDirectory() as td:
            res = runner.selftest_dry_run(Path(td))
            check("dry run decides every subject", res and all(r["decision"] in P.DECISIONS for r in res), res)
            dec = {r["subject"]: r["decision"] for r in res}
            check("dry run: good -> ACCEPT", dec.get("RM_DryGood") == "ACCEPT", dec)
            check("dry run: bad -> REGEN", dec.get("RM_DryBad") == "REGEN", dec)
            check("dry run: weak -> GPT -> ACCEPT", dec.get("RM_DryWeak") == "ACCEPT", dec)
            check("dry run: catch of a REGEN living waits", dec.get("RM_DryBadCatch") == "REGEN_AFTER_SOURCE", dec)
            check("dry run: kept without revert record held", dec.get("RM_DryKept") == "HOLD_KEPT", dec)
            kr = next(r for r in res if r["subject"] == "RM_DryKeptRevertible")
            check("dry run: revertible kept art routed to REGEN", kr["decision"] == "REGEN", kr["decision"])
            check("dry run: flagged replaces_kept with revert + card", kr.get("replaces_kept") and kr.get("revert") and kr.get("install_by_card") == P.KEPT_ART_CARD, kr.get("reasons"))
            ka = next(r for r in res if r["subject"] == "RM_DryKeptAccepted")
            check("dry run: kept art, good redraw -> ACCEPT", ka["decision"] == "ACCEPT", ka["decision"])
            check("ACCEPTed redraw of kept art is flagged replaces_kept with revert + card", ka.get("replaces_kept") and ka.get("revert") and ka.get("install_by_card") == P.KEPT_ART_CARD, ka.get("reasons"))
            import shadow as SH
            check("shadow row for ACCEPTed kept swap says REPLACED YOUR KEPT ART", SH.row_line(ka)[0].startswith("REPLACED YOUR KEPT ART"))
            why, _ = SH.row_line(kr)
            check("shadow row says REPLACED YOUR KEPT ART", why.startswith("REPLACED YOUR KEPT ART"), why)
            check("shadow offers revert", any(o[0] == "revert" for o in SH.OPTIONS))
            jobs = runner.regen_jobs(res, "selftest")
            check("regen job carries the install card", any(j.get("replaces_kept") and j.get("install_by_card") == P.KEPT_ART_CARD for j in jobs), jobs)
            check("dry run logs prompt versions + image shas", all(r.get("prompt_versions") and r.get("image_sha256") is not None for r in res), res[0])
    except ImportError as e:
        check("runner importable", False, str(e))

    # --- shadow sheet shows the judged candidate files, not only what is installed (SHADOW_SHEET_FIX_SHOWS_ONLY_THE_INSTALLED)
    try:
        import shadow as SH
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            f1, f2, f3 = td / "south.png", td / "assembled_1.png", td / "scale.png"
            for f, b in ((f1, b"a"), (f2, b"b"), (f3, b"c")):
                f.write_bytes(b)
            rec = {"subject": "RM_X", "source_files": {"south": str(f1), "assembled_1": str(f2), "scale": str(f3)},
                   "source_sha256": {"south": "S" * 64}}
            refs = SH.reference_map([rec])
            check("shadow references the candidate files as columns (not the scale composite)",
                  refs == {"RM_X": [str(f1), str(f2)]}, refs)
            check("shadow: a judged picture shown only as a reference is on the row",
                  SH.judged_on_row(rec, set(), {"S" * 64}) is True)
            check("shadow: a judged picture shown nowhere is still NOT on the row",
                  SH.judged_on_row(rec, set(), set()) is False)
            check("shadow: an installed match still counts", SH.judged_on_row(rec, {"S" * 64}, set()) is True)
            check("shadow: a run without source_files has no references", SH.reference_map([{"subject": "RM_Y"}]) == {})
    except (ImportError, AttributeError) as e:
        check("shadow candidate columns", False, repr(e))

    # --- cards.py (ART_EVAL_PROVE_CARDS_PY_UNTESTED, ART_EVAL_FIX_CARD_SOURCES_OMIT_CONTEXT)
    from PIL import Image, ImageDraw
    import cards as CD
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)

        def spr(name, h, color=(120, 90, 60, 255), opaque=False):
            im = Image.new("RGBA", (200, 200), (0, 0, 0, 0 if not opaque else 255))
            ImageDraw.Draw(im).rectangle([50, 200 - h, 150, 199], fill=color)
            p = td / name
            im.save(p)
            return str(p)

        s_, e_, n_ = spr("s.png", 100), spr("e.png", 150), spr("n.png", 100)
        g = CD.gates({"south": s_, "east": e_, "north": n_})
        check("gates: heights measured at visible alpha", g["visible_height_px"] == {"south": 100, "east": 150, "north": 100}, g)
        check("gates: spread 50% flagged", g["height_spread"] == 0.5 and g["height_spread_flag"] is True, g)
        check("gates: identical pictures reported as duplicates", g["duplicates"] == [["south", "north"]], g)
        check("gates: real alpha seen", g["alpha"]["south"] is True, g)
        g2 = CD.gates({"south": spr("o.png", 100, opaque=True)})
        check("gates: opaque picture has no alpha, one facing has no spread", g2["alpha"]["south"] is False and "height_spread" not in g2, g2)
        halo = Image.new("RGBA", (50, 50), (0, 0, 0, 0))
        halo.putpixel((10, 10), (255, 255, 255, 8))
        check("visible_bbox ignores a sub-visible halo", CD.visible_bbox(halo) is None)
        st = CD.strip([s_, e_], ["a", "b"], tile=128)
        check("strip: one tile per image at one shared scale", st.size == (256, 128 + 30), st.size)
        check("canon_for: non-RSW subject has none", CD.canon_for("RM_Huldu") is None)
        check("canon_for: unknown RSW subject has none", CD.canon_for("RSW_NoSuchCreatureEver") is None)
        cb = CD.canon_for("RSW_Boarwolf")
        check("canon_for: Boarwolf must_show read from its entry", bool(cb and cb["must_show"] and cb["source"].endswith("description.md")), cb)
        wall, liv_a, liv_b, sib = spr("wall.png", 120), spr("la.png", 90), spr("lb.png", 80), spr("sib.png", 70)
        spec = {"subject": "RM_CardProbe", "label": "probe", "template": "creature", "module": "walker", "candidate": "A",
                "description": "a probe", "images": {"south": s_, "east": e_, "north": n_, "scale": spr("sc.png", 60),
                                                     "wall_context": wall, "living_reference": {"south": liv_a, "east": liv_b},
                                                     "siblings": [sib]}}
        sf = CD.source_files(spec)
        check("source_files names the wall context picture", sf.get("wall_context") == wall, sf)
        check("source_files names every living-reference picture", sf.get("living_reference_south") == liv_a and sf.get("living_reference_east") == liv_b, sf)
        check("source_files names the sibling pictures", sf.get("siblings_sib") == sib, sf)
        card = CD.build_card(spec, td / "card")
        for pn in ("south", "east", "north", "scale", "wall_context", "living_reference", "siblings", "facings"):
            check(f"build_card writes panel {pn}", pn in card["panels"] and (td / "card" / f"{pn}.png").is_file(), card["panels"])
        check("build_card: card.md carries the measured gates", "Measured by code" in (td / "card/card.md").read_text())
        check("build_card: every image sha recorded", set(card["image_sha256"]) >= {"south.png", "facings.png", "wall_context.png"})
        check("build_card: source shas cover wall and living pictures",
              {"wall_context", "living_reference_south", "south"} <= set(card["source_sha256"]), card["source_sha256"])
        check("card_sha stable for the same inputs", CD.build_card(spec, td / "card")["card_sha"] == card["card_sha"])
        # canon stands beside every creature picture he judges (owner, 2026-11-28): the judge sees the canon pictures
        canon_pic = spr("canon_1.png", 110)
        cspec = dict(spec, images=dict(spec["images"], canon_pictures=[canon_pic]))
        check("source_files names the canon pictures", CD.source_files(cspec).get("canon_pictures_canon_1") == canon_pic,
              CD.source_files(cspec))
        ccard = CD.build_card(cspec, td / "card_canon")
        check("build_card writes panel canon_pictures", "canon_pictures" in ccard["panels"]
              and (td / "card_canon" / "canon_pictures.png").is_file(), ccard["panels"])
        cmd = (td / "card_canon/card.md").read_text()
        check("build_card: card.md tells the judge that canon_pictures.png is the design target",
              "canon_pictures.png" in cmd and "design target" in cmd, cmd[-600:])
        import runner as RN0
        check("runner sends the canon pictures to the judge", "canon_pictures.png" in RN0.image_list(ccard),
              RN0.image_list(ccard))
        check("a canon picture is a reference panel, never a candidate", not RN0._candidate_panel("canon_pictures_canon_1"))
        try:
            CD.build_card(dict(spec, subject="RM_X", images={"south": s_}), td / "card2")
        except Exception as ex:   # a one-facing creature card must still build (gates skip the spread)
            check("build_card: one-facing card builds", False, repr(ex))

    # --- two candidates of one subject do not collide (ART_EVAL_FIX_SAME_SUBJECT_CANDIDATES_COLLIDE)
    try:
        import runner as RN
        check("spec_key: no candidate -> the subject", RN.spec_key({"subject": "RM_A"}) == "RM_A")
        check("spec_key: candidate joins the subject", RN.spec_key({"subject": "RM_A", "candidate": "C"}) == "RM_A__C")
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
            ImageDraw.Draw(im).ellipse([20, 20, 100, 120], fill=(100, 80, 60, 255))
            ps = {}
            for f in ("south", "east", "north", "scale"):
                ps[f] = str(td / f"{f}.png"); im.save(ps[f])
            tpl_ = P.load_template("creature")

            class Clean(RN.Reviewers):
                def opus(self, prompt, card_dir):
                    its = P.checklist_for(tpl_, "walker", P.card_facts({"invented": True}))
                    return json.dumps({"schema": "rm-art-eval/opus@v1", "subject": "RM_Two", "observed": {},
                                       "checklist": {i["id"]: {"status": "ok", "seen": "-"} for i in its},
                                       "findings": [], "overall": "good"}), {"models_reported": ["mock"]}
            two = [{"subject": "RM_Two", "candidate": c, "template": "creature", "module": "walker", "invented": True,
                    "description": "a beast", "images": ps} for c in ("A", "B")]
            recs = RN.run(two, "two", rev=Clean(), test=True, work_root=td / "w", state_root=td / "s")
            check("two candidates, two records", len(recs) == 2 and {r["candidate"] for r in recs} == {"A", "B"}, recs)
            check("two candidates keep two card dirs", (td / "w/two/RM_Two__A/card.json").is_file() and (td / "w/two/RM_Two__B/card.json").is_file())
            recs2 = RN.run(two, "two", rev=Clean(), test=True, work_root=td / "w", state_root=td / "s")
            lines = (td / "s/two/decisions.jsonl").read_text().splitlines()
            check("resume skips both candidates, not just the first", len(lines) == 2 and len(recs2) == 2, len(lines))
            old_root, RN.ROOT = RN.ROOT, td / "repo"
            try:
                RN.write_delegated(recs)
            finally:
                RN.ROOT = old_root
            names = sorted(p.name for p in (td / "repo/infrastructure/state/delegated").glob("*/*.json"))
            check("delegated verdicts do not overwrite each other", names == ["RM_Two__A.json", "RM_Two__B.json"], names)
            jobs = RN.regen_jobs([dict(r, decision="REGEN", round=1, regen={"request": {"prompt": "p"}, "findings": []}) for r in recs], "two")
            check("regen job ids differ per candidate", len({j["id"] for j in jobs}) == 2, [j["id"] for j in jobs])

        # --- regen prompts pass artpipe's per-facing filing gate (ART_EVAL_REGEN_FIX_FILING_GATE_REFUSES)
        bad = ("A hound with grey fur. Keep the look consistent across all facings. Top-down-friendly silhouette. "
               "Painterly style, transparent background.")
        rr = dict(recs[0], decision="REGEN", round=1, module="creature", regen={"request": {"prompt": bad}, "findings": []})
        rows = RN.regen_jobs([rr], "gate", neutralize=lambda p: (p, "noop"))   # a useless rewrite -> sentence-drop, real gate
        check("regen prompt with 'all facings'/'top-down' passes the real gate", rows[0]["facings"] and not RN._gate_hits(rows[0]["prompt"])
              and "grey fur" in rows[0]["prompt"] and "prompt_gate" in rows[0]["style_notes"], rows[0]["prompt"])
        rows = RN.regen_jobs([rr], "gate", neutralize=lambda p: ("A hound with grey fur, transparent background.", "fake"))
        check("a model rewrite that is gate-clean is used", rows[0]["prompt"].startswith("A hound with grey fur,"), rows[0]["prompt"])
        check("a clean prompt is left alone", RN.gate_clean_prompt("A hound with grey fur.")[1] == "unchanged")
        check("a prompt nothing can clean is flagged", RN.gate_clean_prompt("Top-down.", neutralize=lambda p: ("Top-down", "x"))[1] == "STILL_REFUSED")

        # --- regen job ids carry the round series, never the candidate (ARTEVAL_FILE_REGENS_JOBID_FIX_SERIES_TAG):
        # judging candidate s2r1 of a series-2 def filed arteval_RM_Surrik__s2r1_r2 instead of arteval_RM_Surrik_s2r2
        rs2 = {"RM_Surrik": {"series": 2}}
        clean = dict(rr, regen={"request": {"prompt": "A hound with grey fur, transparent background."}, "findings": []})
        def jid(**kw):
            return RN.regen_jobs([dict(clean, **kw)], "j", rs=rs2)[0]["id"]
        check("series candidate s2r1 judged REGEN round 2 -> arteval_RM_Surrik_s2r2",
              jid(subject="RM_Surrik", candidate="s2r1", round=2) == "arteval_RM_Surrik_s2r2", jid(subject="RM_Surrik", candidate="s2r1", round=2))
        check("first pass of a series-2 def -> arteval_RM_Surrik_s2r1",
              jid(subject="RM_Surrik", candidate=None, round=1) == "arteval_RM_Surrik_s2r1")
        check("round candidate without a series -> arteval_RM_X_r2", jid(subject="RM_X", candidate="r1", round=2) == "arteval_RM_X_r2")
        check("a letter candidate keeps its own id", jid(subject="RM_X", candidate="B", round=1) == "arteval_RM_X__B_r1")
        # a fauna candidate spec (fauna_drive candidates provenance) judged under a run id no counter reads is refused
        with tempfile.TemporaryDirectory() as tg:
            tg = Path(tg)
            try:
                RN.run([{"subject": "RM_Surrik", "candidate": "s2r1", "provenance": "art-eval regen round s2r1, artpipe jobs x"}],
                       "judgestall_selftest", rev=object(), test=False, work_root=tg / "jw", state_root=tg / "js")
                check("fauna candidate under a non-fauna run id refused", False)
            except SystemExit as e:
                check("fauna candidate under a non-fauna run id refused",
                      "fauna_" in str(e) and not (tg / "js" / "judgestall_selftest").exists(), str(e))

        # --- file_regens no longer swallows a failed filing (ART_EVAL_HARDEN_FILE_REGENS_SILENT_FAILURE)
        class Done:
            def __init__(self, rc, err=""):
                self.returncode, self.stdout, self.stderr = rc, "", err
        with tempfile.TemporaryDirectory() as td_f:
            x0 = Path(td_f) / "x.json"
            x0.write_text("[]")
            check("filing ok on exit 0", RN.file_regen_jobs(x0, runner=lambda *a, **k: Done(0))["ok"] is True)
            check("unreadable rows -> filing UNMEASURED, not ok", RN.file_regen_jobs(Path("/nonexistent/x.json"), runner=lambda *a, **k: Done(0))["ok"] is False)
            bad = RN.file_regen_jobs(x0, runner=lambda *a, **k: Done(1, "REFUSED duplicate: arteval_x_r1"))
            check("filing failure is reported with the exit code and output", bad["ok"] is False and bad["rc"] == 1 and "duplicate" in bad["tail"], bad)

            def boom(*a, **k):
                import subprocess as sp
                raise sp.TimeoutExpired("fill_queue", 120)
            tout = RN.file_regen_jobs(x0, runner=boom)
            check("filing timeout is reported", tout["ok"] is False and tout["rc"] is None and "timed out" in tout["why"], tout)

        # --- a REGEN row names the texPath it redraws (ARTEVAL_REGEN_ROWS_FIX_MISSING_TARGET): fill_queue infers one
        # only when the def draws exactly one texPath, so flyer RM_FireHawk (body + _Flying_ frames) was refused
        # REFUSED_UNCONFIRMED, and fill_queue's exit 1 also covered the rows it DID file
        fh = dict(clean, subject="RM_FireHawk", candidate="r1", round=2, module="flyer")
        row = RN.regen_jobs([fh], "fauna_t")[0]
        check("flyer regen row names its adult body texPath (repo defs)",
              row.get("target_texpath") == "Things/Pawn/Animal/Pyrelands/FireHawk/FireHawk", row.get("target_texpath"))
        row = RN.regen_jobs([fh], "fauna_t", texpath_of=lambda d: "Mod/X/Body")[0]
        check("regen row texPath comes from the resolver", row.get("target_texpath") == "Mod/X/Body", row.get("target_texpath"))
        row = RN.regen_jobs([dict(fh, target_texpath="Mod/Y/Rec")], "fauna_t", texpath_of=lambda d: "Mod/X/Body")[0]
        check("the judged record's texPath wins over the resolver", row.get("target_texpath") == "Mod/Y/Rec", row)
        row = RN.regen_jobs([fh], "fauna_t", texpath_of=lambda d: None)[0]
        check("an unresolvable texPath leaves the row unbound (no guessed path)", "target_texpath" not in row, row)
        with tempfile.TemporaryDirectory() as tq:
            tq = Path(tq)
            for d in ("pending", "active", "done", "failed"):
                (tq / d).mkdir()
            for f, d in (("south", "pending"), ("east", "done"), ("north", "pending")):
                (tq / d / f"arteval_RM_A_r2_{f}.json").write_text("{}")
            (tq / "done/arteval_RM_C.json").write_text("{}")
            jf = tq / "rows.json"
            jf.write_text(json.dumps([{"id": "arteval_RM_A_r2", "target_def": "RM_A", "facings": ["south", "east", "north"]},
                                      {"id": "arteval_RM_B_r2", "target_def": "RM_B", "facings": ["south", "east", "north"]},
                                      {"id": "arteval_RM_C", "target_def": "RM_C", "facings": []}]))
            f0 = RN.file_regen_jobs(jf, runner=lambda *a, **k: Done(0), queue=tq)
            check("exit 0 with a row missing from the queue is NOT ok", f0["ok"] is False and f0["unfiled"] == ["arteval_RM_B_r2"], f0)
            f1 = RN.file_regen_jobs(jf, runner=lambda *a, **k: Done(1, "ERROR skipped row: arteval_RM_B_r2"), queue=tq)
            check("exit 1 names the refused row, not the filed ones", f1["unfiled"] == ["arteval_RM_B_r2"]
                  and f1["filed"] == ["arteval_RM_A_r2", "arteval_RM_C"], f1)
            (tq / "active/arteval_RM_B_r2_east.json").write_text("{}")
            check("a row with one facing queued is still unfiled", RN.file_regen_jobs(jf, runner=lambda *a, **k: Done(0), queue=tq)["unfiled"] == ["arteval_RM_B_r2"])
            for f in ("south", "north"):
                (tq / "pending" / f"arteval_RM_B_r2_{f}.json").write_text("{}")
            f2 = RN.file_regen_jobs(jf, runner=lambda *a, **k: Done(1, "duplicate"), queue=tq)
            check("every row in the queue (pending/active/done) -> ok even on a duplicate exit 1",
                  f2["ok"] is True and f2["unfiled"] == [], f2)
            f_to = RN.file_regen_jobs(jf, runner=boom, queue=tq)
            check("filing timeout with every row already queued is still NOT ok",
                  f_to["ok"] is False and f_to["rc"] is None and "timed out" in f_to["why"], f_to)
    except ImportError as e:
        check("runner importable (candidates)", False, str(e))

    # --- art_sheet: --subjects + --textures keeps --references; letters run out loudly (ART_SHEET_FIX_COMBINED_MODE_DROPS_REFERENCES)
    try:
        from unittest.mock import patch

        sys.path.insert(0, str(HERE.parent / "art"))
        import art_sheet as AS
        import scale_panel
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            mp = td / "m.json"
            mp.write_text(json.dumps({"rows": [{"key": "T_Leaf", "label": "leaf", "part": "Leaf", "look": "Timber", "section": "T",
                                                "resources": ["Mod/T/Leaf"], "size": {"drawSize": [1.0, 2.0], "footprint": [1, 2], "source": "L.cs:1"}}]}))
            def probe_row(resolver, def_name, jobs):
                return {"key": def_name}

            with (patch.object(AS, "BIOME_OUT", td),
                  patch.object(AS, "subject_row", probe_row),
                  patch.object(scale_panel, "Resolver", return_value=object())):
                cp, key = AS.subjects_with_textures("ref_probe", mp, ["RM_SuspensionDeck_Steel"], label="x",
                                                    references={"RM_SuspensionDeck_Steel": ["/a/cand.png"]})
            rows = {r["key"]: r for r in json.loads(Path(cp).read_text())["biomes"][key]["rows"]}
            check("combined mode keeps --references on the def row", rows["RM_SuspensionDeck_Steel"].get("reference_textures") == ["/a/cand.png"], rows["RM_SuspensionDeck_Steel"].keys())
        n = len(AS.LETTERS)
        check("pick_options at the letter limit works", len(AS.pick_options(n)) == n + 2)
        try:
            AS.pick_options(n + 1)
            check("pick_options past the letters refuses by name", False)
        except SystemExit as ex:
            check("pick_options past the letters refuses by name", "letters" in str(ex))
    except (ImportError, AttributeError) as e:
        check("art_sheet importable", False, repr(e))

    # --- plant pool cards share their def's sheet row (ART_EVAL_SHADOW_FIX_PLANT_KEPT_ROWS)
    try:
        import shadow as SH
        pr = [{"subject": "RM_Ruskara__a", "source_files": {"single": "/x/a.png"}}, {"subject": "RM_Ruskara__b", "source_files": {"single": "/x/b.png"}},
              {"subject": "RM_Hound", "source_files": {"south": "/x/h.png"}}]
        check("plant cards map to their def row", [SH.row_id(r) for r in pr] == ["RM_Ruskara", "RM_Ruskara", "RM_Hound"])
        check("one row per def, both cards under it", sorted(SH.by_row(pr)) == ["RM_Hound", "RM_Ruskara"] and len(SH.by_row(pr)["RM_Ruskara"]) == 2)
        check("references are keyed by the def row, all candidates kept", SH.reference_map(pr) == {"RM_Ruskara": ["/x/a.png", "/x/b.png"], "RM_Hound": ["/x/h.png"]}, SH.reference_map(pr))
        # SHADOW_ROWID_FIX_SERIES_TAG_SLIPS_THROUGH / SHADOW_VIEW_ROWS_FIX_MERGED_UNLABELLED
        vr = [{"subject": "RM_Fuzzviper_n", "artpipe_job": "arteval_RM_Fuzzviper_s1r1_n"},
              {"subject": "RM_Fuzzviper_s", "artpipe_job": "arteval_RM_Fuzzviper_s1r1_s"}]
        check("series-prefixed job strips the view tag", [SH.row_id(r) for r in vr] == ["RM_Fuzzviper"] * 2, [SH.row_id(r) for r in vr])
        check("merged views carry a per-view label", [SH.view_label(r) for r in vr] == ["view n", "view s"], [SH.view_label(r) for r in vr])
    except ImportError as e:
        check("shadow importable", False, repr(e))

    # --- fauna_spec reads graphicClass and the art ledger's keeps (ART_EVAL_SPEC_FIX_GRAPHIC_SINGLE_FACINGS)
    try:
        import xml.etree.ElementTree as ET
        import fauna_spec as FS
        from PIL import Image
        sys.path.insert(0, str(HERE.parent / "art"))
        import scale_panel as SP
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            # NIGHTLY_COP_REACH_FIX_ARENA_STAYS_DARK: the scale panel's vanilla human and rat are read from the D: mirror's
            # untracked bundle_textures extract, absent in a walled box; these checks test build_spec, not vanilla art,
            # so they draw stand-ins of the same names.
            vt = td / "vanilla"
            vt.mkdir()
            for nm in ("Naked_Male_south", "ShirtBasic_Male_south", "Male_Average_Normal_south", "Mop_south", "Rat_east"):
                Image.new("RGBA", (128, 128), (128, 128, 128, 255)).save(vt / f"{nm}.png")
            real_vt, SP.VANILLA_TEX = SP.VANILLA_TEX, vt
            SP._vanilla.cache_clear()
            try:
                tdir = td / "src/Mod/M/Textures/X"
                tdir.mkdir(parents=True)
                def png(rel):
                    f = td / "src/Mod/M/Textures" / (rel + ".png"); f.parent.mkdir(parents=True, exist_ok=True)
                    Image.new("RGBA", (64, 64), (200, 50, 50, 255)).save(f); return str(f)
                tex = {"X/One": [png("X/One")], "X/One_east": [png("X/One_east")], "X/One_north": [png("X/One_north")],
                       "X/Rnd/a": [png("X/Rnd/a")], "X/Rnd/b": [png("X/Rnd/b")],
                       "X/Multi_south": [png("X/Multi_south")], "X/Multi_east": [png("X/Multi_east")]}
                def mk(name, gc, path):
                    thing = ET.fromstring(f"<ThingDef><defName>{name}</defName><label>l</label><description>d</description></ThingDef>")
                    gcx = f"<graphicClass>{gc}</graphicClass>" if gc else ""
                    kind = ET.fromstring(f"<PawnKindDef><race>{name}</race><lifeStages><li><bodyGraphicData><texPath>{path}</texPath>"
                                         f"{gcx}<drawSize>1</drawSize></bodyGraphicData></li></lifeStages></PawnKindDef>")
                    return {name: (str(td / "src/Mod/M/Defs/a.xml"), thing)}, {name: [("f", kind)]}
                kept = lambda files: [{"mod": "Mod/M", "rel": "r", "sha": "s"}]
                t1, k1 = mk("RM_One", "Graphic_Single", "X/One")
                sp = FS.build_spec("RM_One", t1, k1, tex, td / "o", kept_lookup=lambda f: [])
                check("Graphic_Single judged on the single file only", list(sp["images"]) == ["single", "scale"], sp["images"])
                check("single spec records the class", sp["graphic_class"] == "Graphic_Single")
                t2, k2 = mk("RM_Rnd", "Graphic_Random", "X/Rnd")
                sp = FS.build_spec("RM_Rnd", t2, k2, tex, td / "o", kept_lookup=lambda f: [])
                check("Graphic_Random fills variants", len(sp["images"].get("variants", [])) == 2 and "south" not in sp["images"], sp["images"])
                t3, k3 = mk("RM_Multi", None, "X/Multi")
                sp = FS.build_spec("RM_Multi", t3, k3, tex, td / "o", kept_lookup=kept)
                check("default class keeps the facing files", "south" in sp["images"] and "single" not in sp["images"], sp["images"])
                check("a PROTECTED picture sets owner_kept + kept_install", sp["owner_kept"] is True and sp["kept_install"][0]["mod"] == "Mod/M", sp)
                sp = FS.build_spec("RM_Multi", t3, k3, tex, td / "o", kept_lookup=lambda f: None)
                check("unreadable ledger is UNMEASURED, not 'not kept'", sp["owner_kept"] is False and "owner_kept_unmeasured" in sp)
                # review 2026-10-24: the shared texture index is never reordered (specs build on 4 threads)
                tex["X/Multi_south"] = ["/zz/Other/Textures/X/Multi_south.png"] + tex["X/Multi_south"]
                before = list(tex["X/Multi_south"])
                FS.build_spec("RM_Multi", t3, k3, tex, td / "o", kept_lookup=lambda f: [])
                check("build_spec leaves the shared texture index's lists in place", tex["X/Multi_south"] == before, tex["X/Multi_south"])
                tex2 = {"X/S_south": [png("X/S_south")]}
                t4, k4 = mk("RM_SouthOnly", None, "X/S")
                check("a south-only Graphic_Multi still gets a scale panel",
                      "scale" in FS.build_spec("RM_SouthOnly", t4, k4, tex2, td / "o", kept_lookup=lambda f: [])["images"])
                # FAUNA_SPEC_SWIMMER_FIX_WALKER_MODULE: swimmers get the swimmer module, wading/walking stay walker
                def mk2(name, race_x, life_x):
                    thing = ET.fromstring(f"<ThingDef><defName>{name}</defName><label>l</label><description>d</description><race>{race_x}</race></ThingDef>")
                    kind = ET.fromstring(f"<PawnKindDef><race>{name}</race><lifeStages><li><bodyGraphicData><texPath>X/Multi</texPath>"
                                         f"<drawSize>1</drawSize></bodyGraphicData>{life_x}</li></lifeStages></PawnKindDef>")
                    return {name: (str(td / "src/Mod/M/Defs/a.xml"), thing)}, {name: [("f", kind)]}
                sw = "<swimmingGraphicData><texPath>X/Multi</texPath></swimmingGraphicData>"
                for nm, rx, lx, want in (("RM_SwA", "<waterSeeker>true</waterSeeker>", sw, "swimmer"),
                                         ("RM_WadeA", "<waterSeeker>true</waterSeeker>", "", "walker"),
                                         ("RM_LandA", "", "", "walker")):
                    tt, kk = mk2(nm, rx, lx)
                    check(f"module of {nm} is {want}", FS.build_spec(nm, tt, kk, tex, td / "o", kept_lookup=lambda f: [])["module"] == want)
                check("module_of: brief body_plan swimmer wins (a pool fish has no def marker)", FS.module_of(False, ET.fromstring("<ThingDef/>"), [], "swimmer") == "swimmer")
                check("module_of: a flyer stays a flyer", FS.module_of(True, ET.fromstring("<ThingDef/>"), [], "swimmer") == "flyer")
                # FAUNASPEC_FIX_FLIGHT_FRAMES_IGNORE_PREFIX: frames are read where the kind's flyingAnimationFramePathPrefix
                # says (RSW_Whisperbird: texPath RimStarWars/SWBestiary/Whisperbird/..., frames swanimals/Whisperbird/...)
                tex3 = {"X/Bird_south": [png("X/Bird_south")], "Y/Bird_Flying_1_south": [png("Y/Bird_Flying_1_south")],
                        "Y/Bird_Flying_2_south": [png("Y/Bird_Flying_2_south")], "Y/Bird_Flying_1_east": [png("Y/Bird_Flying_1_east")]}
                tb = {"RM_Bird": (str(td / "src/Mod/M/Defs/a.xml"), ET.fromstring(
                    "<ThingDef><defName>RM_Bird</defName><label>l</label><description>d</description>"
                    "<statBases><MaxFlightTime>30</MaxFlightTime></statBases></ThingDef>"))}
                kb = {"RM_Bird": [("f", ET.fromstring(
                    "<PawnKindDef><race>RM_Bird</race><flyingAnimationFramePathPrefix>Y/Bird_Flying_</flyingAnimationFramePathPrefix>"
                    "<lifeStages><li><bodyGraphicData><texPath>X/Bird</texPath><drawSize>1</drawSize></bodyGraphicData></li>"
                    "</lifeStages></PawnKindDef>"))]}
                sp = FS.build_spec("RM_Bird", tb, kb, tex3, td / "o", kept_lookup=lambda f: [])
                check("flight frames come from the kind's flyingAnimationFramePathPrefix",
                      sp["module"] == "flyer" and sp.get("images_flight_note") == {"south": 2, "east": 1}
                      and len(sp["images"].get("flight", [])) == 3 and sp.get("flight_labels") == ["east f1", "south f1", "south f2"],
                      (sp.get("images_flight_note"), sp["images"].get("flight"), sp.get("flight_labels")))
                kb["RM_Bird"][0][1].find("flyingAnimationFramePathPrefix").text = "Z/Nothing_Flying_"
                sp = FS.build_spec("RM_Bird", tb, kb, tex3, td / "o", kept_lookup=lambda f: [])
                check("a prefix with no frame art under src/ is said, not an empty strip list",
                      "Z/Nothing_Flying_" in (sp.get("flight_frames_unmeasured") or ""), sp.get("flight_frames_unmeasured"))
                for what, args in (("no kind", ("RM_One", t1, {}, tex)), ("no def", ("RM_Nope", t1, k1, tex))):
                    try:
                        FS.build_spec(*args, td / "o", kept_lookup=lambda f: [])
                        check(f"build_spec {what}: refuses by name", False)
                    except SystemExit as ex:
                        check(f"build_spec {what}: refuses by name", "fauna_spec" in str(ex), str(ex))
            finally:
                SP.VANILLA_TEX = real_vt
                SP._vanilla.cache_clear()
    except ImportError as e:
        check("fauna_spec importable", False, repr(e))

    # --- review 2026-10-24: runner history/resume, shadow ingest idempotence and sheet path
    try:
        import runner as RN
        import shadow as SH
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            for rid, at, dec in (("zz_old", "2026-10-01T00:00:00+00:00", "REGEN"), ("aa_new", "2026-10-20T00:00:00+00:00", "ACCEPT")):
                (td / "runs" / rid).mkdir(parents=True)
                (td / "runs" / rid / "decisions.jsonl").write_text(json.dumps({"subject": "RM_H", "decision": dec, "at": at}) + "\n\n")
            old_state, RN.STATE = RN.STATE, td
            try:
                hd = RN.history_decisions()
            finally:
                RN.STATE = old_state
            check("history: latest decision by its time, not run-dir name; blank lines skipped", hd == {"RM_H": "ACCEPT"}, hd)
            # across a DST change the text order of the offsets is not time order: 01:10-08:00 is after 01:50-07:00
            for rid, at, dec in (("dst_a", "2026-11-01T01:50:00-07:00", "REGEN"), ("dst_b", "2026-11-01T01:10:00-08:00", "ACCEPT")):
                (td / "runs" / rid).mkdir(parents=True)
                (td / "runs" / rid / "decisions.jsonl").write_text(json.dumps({"subject": "RM_D", "decision": dec, "at": at}) + "\n")
            old_state, RN.STATE = RN.STATE, td
            try:
                hd = RN.history_decisions()
            finally:
                RN.STATE = old_state
            check("history: latest by instant across a DST offset change", hd.get("RM_D") == "ACCEPT", hd)

            preview = td / "runs" / "fauna_preview"
            preview.mkdir()
            (preview / "run.json").write_text(json.dumps({"test": True}))
            (preview / "decisions.jsonl").write_text(json.dumps({
                "subject": "RM_H", "decision": "REGEN", "at": "2026-10-21T00:00:00+00:00"}) + "\n")
            sprite = str(td / "catch.png")
            im.save(sprite)
            catch = {"subject": "RM_HCatch", "template": "creature", "module": "catch", "depends_on": "RM_H",
                     "images": {"single": sprite, "scale": sprite, "living_reference": {"south": sprite}}}

            class Catch(RN.Reviewers):
                def opus(self, prompt, card_dir):
                    items = P.checklist_for(P.load_template("creature"), "catch", P.card_facts(catch))
                    return json.dumps(opus_reply(items)), {}

            from unittest.mock import patch
            import round_series as RS
            with patch.object(RN, "STATE", td), patch.object(RS, "RESETS", td / "round_resets.jsonl"), \
                    patch.dict("os.environ", ART_LEDGER_DIR=str(td / "art-ledger")):
                history = RN.history_decisions()["RM_H"]
                caught, = RN.run([catch], "catch_only", rev=Catch(), work_root=td / "work")
            check("catch_history_test_exclusion_untested",
                  history == "ACCEPT" and caught["decision"] == "ACCEPT" and caught["opus"]["band"] == "GOOD",
                  f"history={history}, catch={caught['decision']}")

            # resume after a crash: the REGEN rounds already logged count toward the cap
            sd = td / "s2"
            (sd / "r1").mkdir(parents=True)
            prev = {"subject": "RM_Two", "candidate": "A", "decision": "REGEN", "round": 2, "reasons": [], "template": "creature",
                    "module": "walker", "models": {}, "prompt_versions": {}, "regen": {"request": {"prompt": "p"}, "findings": []}}
            (sd / "r1" / "decisions.jsonl").write_text(json.dumps(prev) + "\n")
            old_state, RN.STATE = RN.STATE, sd
            try:
                RN.run([dict(two[0])], "r1", rev=Clean(), test=False, work_root=td / "w2", state_root=sd)
                rf = json.loads((sd / "regen_rounds.json").read_text())
            finally:
                RN.STATE = old_state
            check("resume keeps the crashed run's regen rounds", rf.get("RM_Two") == 2, rf)
            # ARTEVAL_RUNNER_FIX_TEST_RESUMES_PROD_RUN: run.json's `test` is what fill_queue's source_run gate
            # trusts; a --test run (no owner_kept guard, no rounds) appended under a production run id would ride it
            n_before = len((sd / "r1" / "decisions.jsonl").read_text().splitlines())
            ps2 = {}
            for f in ("south", "east", "north", "scale"):
                ps2[f] = str(td / f"m_{f}.png"); im.save(ps2[f])
            spec_b = dict(two[1], images=ps2)
            for mode, rid in ((True, "r1"), (False, "two_t")):
                if mode is False:
                    RN.run([dict(spec_b, candidate="A")], "two_t", rev=Clean(), test=True, work_root=td / "w2", state_root=sd)
                old_state, RN.STATE = RN.STATE, sd
                try:
                    RN.run([spec_b], rid, rev=Clean(), test=mode, work_root=td / "w2", state_root=sd)
                    refused = False
                except SystemExit as e:
                    refused = "test" in str(e)
                finally:
                    RN.STATE = old_state
                check(f"a run id is never resumed in the other mode (test={mode} onto test={not mode})", refused)
            check("the refused resume appended nothing",
                  len((sd / "r1" / "decisions.jsonl").read_text().splitlines()) == n_before)
            check("run.json keeps its mode", json.loads((sd / "r1" / "run.json").read_text()).get("test") is False)
        check("sheet path read from art_sheet's stdout", SH.built_sheet_path('{\n "html": "Transient/biome_ffar/x_sheet_2026-10-25.html"}', "x", "2026-10-24")
              == SH.ROOT / "Transient/biome_ffar/x_sheet_2026-10-25.html")
        check("sheet path falls back to the date", SH.built_sheet_path("", "x", "2026-10-24").name == "x_sheet_2026-10-24.html")
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            df = td / "d.json"
            df.write_text(json.dumps({"decisions": {"RM_I": {"q": {SH.KEY: "keep"}, "note": ""}}}))
            old = SH.STATE, SH.load_run
            SH.STATE, SH.load_run = td, (lambda rid: [{"subject": "RM_I", "template": "creature", "decision": "ACCEPT"}])
            try:
                a1, a2 = SH.ingest(df, "r"), SH.ingest(df, "r")
                n = len((td / "shadow_log.jsonl").read_text().splitlines())
            finally:
                SH.STATE, SH.load_run = old
            check("re-ingesting the same answers logs them once (the clean streak is not inflated)", len(a1) == 1 and a2 == [] and n == 1, (a1, a2, n))
        # a REVERT first ingested as the default dry run must still be applied by a later --apply-reverts ingest
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            df = td / "d.json"
            df.write_text(json.dumps({"decisions": {"RM_V": {"q": {SH.KEY: "revert"}, "note": ""}}}))
            calls = []

            def fake_revert(rec, apply):
                calls.append(apply)
                return [(["art.py", "install"] + ([] if apply else ["--dry-run"]), 0, "")]
            old = SH.STATE, SH.load_run, SH.revert, SH.LG.add
            SH.STATE, SH.load_run, SH.revert = td, (lambda rid: [{"subject": "RM_V", "template": "creature", "decision": "ACCEPT",
                                                                  "replaces_kept": True}]), fake_revert
            SH.LG.add = lambda *a, **k: "ledger-stub"
            try:
                SH.ingest(df, "r")
                b2 = SH.ingest(df, "r", apply_reverts=True)
                b3 = SH.ingest(df, "r", apply_reverts=True)
                n = len((td / "shadow_log.jsonl").read_text().splitlines())
            finally:
                SH.STATE, SH.load_run, SH.revert, SH.LG.add = old
            check("dry-run ingest then --apply-reverts applies the revert once, logs the ruling once",
                  calls == [False, True] and len(b2) == 1 and b3 == [] and n == 1, (calls, b2, b3, n))
    except (ImportError, NameError, AttributeError) as e:
        check("review 2026-10-24 checks", False, repr(e))

    canvas_size_checks()
    tuning_checks()
    cap_checks()
    race_replay_checks()
    departures_checks()
    regression_resume_mixes_plant_versions()
    raw_reviews_missing_from_run_record()
    fauna_digest_checks()
    print(f"{'PASS' if not FAILS else 'FAIL'}: art_eval selftest, {len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
