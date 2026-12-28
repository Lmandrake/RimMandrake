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


if __name__ == "__main__":
    sys.exit(main())
