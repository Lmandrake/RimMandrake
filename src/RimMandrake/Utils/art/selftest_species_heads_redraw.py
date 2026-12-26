#!/usr/bin/env python3
"""Selftest of species_heads_redraw.py (SPECIES_HEADS_REDRAW_GREY_FOR_TINT): the scope read from the defs, the rows
it files, the canon lines a head card answers, the outcome check and the install guard. Offline, no queue, no model.
Exit 0 all pass, 1 a failure."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import species_heads_redraw as D  # noqa: E402
sys.path.append(str(HERE.parent / "artpipe"))
import common as COMMON  # noqa: E402

FAILS = []


def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  {info}"))
    if not ok:
        FAILS.append(name)


def head_png(p: Path, fill=(200, 200, 200), size=512):
    """A head-shaped oval sized like a vanilla head (the envelope's centre half of the canvas)."""
    from PIL import ImageDraw
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((size * 0.30, size * 0.27, size * 0.70, size * 0.72), fill=fill + (255,))
    p.parent.mkdir(parents=True, exist_ok=True)
    im.save(p)


def _planted_heads() -> Path:
    """A HeadTypeDefs file with one drawn head whose species the driver does not know."""
    p = Path(tempfile.mkdtemp()) / "Heads.xml"
    p.write_text(f"<Defs><HeadTypeDef><defName>RSW_PlantedHead</defName><graphicPath>{D.HEAD_DIR}/NoSuchSpecies/"
                 "NoSuchSpecies_Head</graphicPath></HeadTypeDef></Defs>")
    return p


def fill_queue_camera(text: str) -> bool:
    """True when the queue's own filing check finds no overhead camera in a one-facing prompt."""
    return not __import__("re").search(r"top[- ]down", text, 2)


def main() -> int:
    # --- scope: read from the defs
    s = D.sets()
    subj = [x["subject"] for x in s]
    check("every head that a xenotype draws is ours or in scope (a donor head outside the scope is never queued)",
          D.unscoped() == [], D.unscoped())
    with patch.object(D, "drawn_heads", return_value=D.drawn_heads() | {"RSW_PlantedHead"}), \
            patch.object(D, "HEADS_XML", _planted_heads()):
        check("a donor head that no species entry covers is reported", D.unscoped() == ["RSW_PlantedHead"], D.unscoped())
    check("subjects unique", len(set(subj)) == len(subj))
    check("montrals are an attachment", any(x["subject"] == "RSW_Togruta__Montrals" and x["module"] == "attachment"
                                           for x in s))
    check("every species of the ticket is in scope", {x["species"] for x in s} == set(D.SPECIES))
    check("canon_for finds each species (subject prefix)", all(D.canon_card(x) for x in s), [x["subject"] for x in s
                                                                                          if not D.canon_card(x)])

    # --- rows: no retired outline words; the attachment repaints its donor facing, heads draw fresh
    rows = {x["subject"]: D.row_for(x, 1, None) for x in s}
    words = [k for k, r in rows.items() if any(w in (r["prompt"] + r["style_notes"]).lower()
                                               for w in ("black outline", "keyline"))]
    check("no row asks for an outline (fill_queue refuses one)", not words, words)
    m = rows["RSW_Togruta__Montrals"]
    check("montrals row repaints the donor per facing", "{facing}" in m.get("reference", "") and "canon_reference" not in m)
    check("a head row has no reference (east master, derived facings)",
          all("reference" not in r for k, r in rows.items() if k != "RSW_Togruta__Montrals"))
    check("variant text reaches the prompt", "diamond" in rows["RSW_Togruta__Female1"]["prompt"]
          and "diamond" not in rows["RSW_Togruta__Female0"]["prompt"])
    check("Dathomirian variants differ", rows["RSW_Dathomirian__Male0"]["prompt"] != rows["RSW_Dathomirian__Male1"]["prompt"])
    check("install_to is the shipped texture", rows["RSW_Herglic__Head"]["install_to"].endswith(
        "Heads/Herglic/Herglic_{facing}.png"))

    # --- canon card: the head card does not answer for the montrals layer; the montrals card does
    th = D.canon_card(next(x for x in s if x["subject"] == "RSW_Togruta__Female0"))
    tm = D.canon_card(next(x for x in s if x["subject"] == "RSW_Togruta__Montrals"))
    check("Togruta head card: no montral/lek must-show line (NEGATIVE kept)",
          not [l for l in th["must_show"] if ("montral" in l.lower() or "lek" in l.lower())
               and not l.lower().startswith("negative")], th["must_show"])
    check("Togruta head card: the moved lines are kept as engine limits", any("montrals attachment" in l
                                                                               for l in th["engine_limits"]))
    check("montrals card answers the lekku lines", any("lek" in l.lower() for l in tm["must_show"]))
    check("montrals card: the lekku's canon length is an engine limit of the head canvas",
          any("lekku" in l and "canvas" in l for l in tm["engine_limits"]), tm["engine_limits"])
    check("colour layout is an engine limit on a skin-tinted head",
          not any(l.lower().startswith("colour layout") for l in th["must_show"]))

    # --- the outcome check, on a planted tree
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        tex, runs = td / "Textures", td / "runs"
        prov = td / "prov.json"
        old = (D.TEX, D.RUNS, D.PROVENANCE, D.DELEGATED, D.ART_EVENTS, D.REPO)
        D.TEX, D.RUNS, D.PROVENANCE, D.DELEGATED, D.ART_EVENTS, D.REPO = (tex, runs, prov, td / "delegated",
                                                                          td / "art_events", td)
        # check_rows measures every picture of every set: the six sets read below are enough
        all_sets, s, real_sets = s, s[:6] + [x for x in s if x["module"] == "attachment"], D.sets
        D.sets = lambda: s
        try:
            for x in s:
                for f in D.FACINGS:
                    head_png(tex / f"{x['tex']}_{f}.png")
            donor = tex / f"{s[0]['tex']}_south.png"
            prov.write_text(json.dumps({"rows": [{"sha": D.sha(donor)}]}))
            rows1 = {r["subject"]: r for r in D.check_rows()}
            check("donor bytes -> UNMET", rows1[s[0]["subject"]]["state"] == "UNMET"
                  and "donor" in rows1[s[0]["subject"]]["why"], rows1[s[0]["subject"]])
            # an ACCEPT that judged these exact bytes, and the donor gone
            prov.write_text(json.dumps({"rows": [{"sha": "0" * 64}]}))
            (runs / "r1").mkdir(parents=True)
            recs = [dict(subject=x["subject"], decision="ACCEPT",
                         source_sha256={f: D.sha(tex / f"{x['tex']}_{f}.png") for f in D.FACINGS}) for x in s]
            (runs / "r1" / "decisions.jsonl").write_text("\n".join(json.dumps(r) for r in recs) + "\n")
            rows2 = {r["subject"]: r for r in D.check_rows()}
            check("ours, judged, grey -> MET", rows2[s[0]["subject"]]["state"] == "MET", rows2[s[0]["subject"]])
            # a picture changed after its ACCEPT
            head_png(tex / f"{s[1]['tex']}_east.png", fill=(190, 190, 190))
            rows3 = {r["subject"]: r for r in D.check_rows()}
            check("bytes the ACCEPT did not judge -> UNMET", rows3[s[1]["subject"]]["state"] == "UNMET"
                  and "east" in rows3[s[1]["subject"]]["why"], rows3[s[1]["subject"]])
            # a coloured picture under the skin shader
            x2 = s[2]
            for f in D.FACINGS:
                head_png(tex / f"{x2['tex']}_{f}.png", fill=(220, 120, 40))
            recs.append(dict(subject=x2["subject"], decision="ACCEPT",
                             source_sha256={f: D.sha(tex / f"{x2['tex']}_{f}.png") for f in D.FACINGS}))
            (runs / "r1" / "decisions.jsonl").write_text("\n".join(json.dumps(r) for r in recs) + "\n")
            rows4 = {r["subject"]: r for r in D.check_rows()}
            check("a coloured head -> UNMET (not greyscale)",
                  rows4[x2["subject"]]["state"] == "UNMET" and "greyscale" in rows4[x2["subject"]]["why"],
                  rows4[x2["subject"]])
            # a mask left beside a redrawn head
            (tex / f"{s[0]['tex']}_southm.png").write_bytes(b"x")
            rows5 = {r["subject"]: r for r in D.check_rows()}
            check("a colour mask left beside it -> UNMET",
                  rows5[s[0]["subject"]]["state"] == "UNMET" and "mask" in rows5[s[0]["subject"]]["why"],
                  rows5[s[0]["subject"]])
            # a judge's ruling (escalation) installed through install --ruled: the art ledger's live event cites it
            x4, x5 = s[4], s[5]
            (runs / "r1" / "decisions.jsonl").write_text("\n".join(
                json.dumps(r) for r in recs if r["subject"] not in (x4["subject"], x5["subject"])) + "\n")
            rows_bare = {r["subject"]: r for r in D.check_rows()}
            check("no ACCEPT and no ruling -> UNMET", rows_bare[x4["subject"]]["state"] == "UNMET", rows_bare[x4["subject"]])
            (td / "art_events").mkdir()
            vdir = td / "delegated" / "day"
            vdir.mkdir(parents=True)
            ruled_file = vdir / f"{x4['subject']}__ruled.json"
            ruled_file.write_text(json.dumps(dict(subject=x4["subject"], decision=D.RULED_DECISION, ruling="note X",
                                                  source_sha256={f: D.sha(tex / f"{x4['tex']}_{f}.png")
                                                                 for f in D.FACINGS})))
            evs = [dict(type="live", rel=f"{x4['tex']}_{f}.png", sha=D.sha(tex / f"{x4['tex']}_{f}.png"),
                        why=f"{D.DELEGATED_ART}{ruled_file.relative_to(td)}") for f in D.FACINGS]
            (td / "art_events" / "BENCH.jsonl").write_text("\n".join(json.dumps(e) for e in evs) + "\n")
            rows7 = {r["subject"]: r for r in D.check_rows()}
            check("bytes a judge's ruling installed -> MET", rows7[x4["subject"]]["state"] == "MET", rows7[x4["subject"]])
            head_png(tex / f"{x4['tex']}_north.png", fill=(180, 180, 180))
            rows8 = {r["subject"]: r for r in D.check_rows()}
            check("bytes changed after the ruled install -> UNMET", rows8[x4["subject"]]["state"] == "UNMET"
                  and "north" in rows8[x4["subject"]]["why"], rows8[x4["subject"]])
            plain = [dict(type="live", rel=f"{x5['tex']}_{f}.png", sha=D.sha(tex / f"{x5['tex']}_{f}.png"),
                          why=f"{D.DELEGATED_ART}delegated/day/{x5['subject']}__r1.json") for f in D.FACINGS]
            (vdir / f"{x5['subject']}__r1.json").write_text(json.dumps(dict(
                subject=x5["subject"], decision="REGEN",
                source_sha256={f: D.sha(tex / f"{x5['tex']}_{f}.png") for f in D.FACINGS})))
            (td / "art_events" / "OTHER.jsonl").write_text("\n".join(json.dumps(e) for e in plain) + "\n")
            rows9 = {r["subject"]: r for r in D.check_rows()}
            check("an install that cites no ruling and no ACCEPT -> UNMET", rows9[x5["subject"]]["state"] == "UNMET",
                  rows9[x5["subject"]])
            # a missing facing reads UNMEASURED, never MET
            (tex / f"{s[3]['tex']}_north.png").unlink()
            rows6 = {r["subject"]: r for r in D.check_rows()}
            check("a missing facing -> UNMEASURED", rows6[s[3]["subject"]]["state"] == "UNMEASURED")
        finally:
            D.TEX, D.RUNS, D.PROVENANCE, D.DELEGATED, D.ART_EVENTS, D.REPO = old
            s, D.sets = all_sets, real_sets

    # --- the montrals head_reference composite: {label: file}, never one path string (the card builder iterates it)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        mf = {}
        for f in D.FACINGS:
            mf[f] = td / f"m_{f}.png"
            head_png(mf[f], fill=(150, 150, 150))
        old_tex = D.TEX
        D.TEX = td / "tex"
        try:
            for f in D.FACINGS:
                head_png(D.TEX / f"{D.HEAD_DIR}/Togruta/Female_Togruta0_{f}.png")
            hr = D.head_reference(mf, td / "panels")
        finally:
            D.TEX = old_tex
        check("head_reference is a {label: file} composite of every facing",
              isinstance(hr, dict) and len(hr) == len(D.FACINGS) and all(Path(v).is_file() for v in hr.values()), hr)

    # --- tone: a set is lifted to the vanilla skin's near-white by ONE gain (a darker head does not match its body), and
    # the faint haze left by background removal is cleared
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        raw = {}
        for f, v in zip(D.FACINGS, (200, 190, 180)):
            raw[f] = td / f"{f}.png"
            head_png(raw[f], fill=(v, v, v))
        im = Image.open(raw["south"])
        im.putpixel((3, 3), (90, 90, 90, 6))
        im.save(raw["south"])
        gain = D.level_gain(raw.values())
        for f, p in raw.items():
            D.grey(p, td / f"g_{f}.png", gain)
        tone = {f: Image.open(td / f"g_{f}.png").getpixel((256, 256))[0] for f in D.FACINGS}
        check("the lit skin of a set reaches the vanilla near-white, its views keep their ratio",
              abs(tone["south"] - D.SKIN_WHITE) <= 2 and abs(tone["north"] / tone["south"] - 0.9) < 0.02
              and abs(tone["east"] / tone["south"] - 0.95) < 0.02, (gain, tone))
        check("haze below the visible alpha is cleared", Image.open(td / "g_south.png").getpixel((3, 3))[3] == 0)

    # --- pick_renders: a head never mixes rounds (its facings derive from one east master); an attachment may
    with tempfile.TemporaryDirectory() as td:
        rend = Path(td)
        hs = next(x for x in s if x["subject"] == "RSW_Togruta__Male2")
        for f in D.FACINGS:
            (rend / f"{D.job_ids(hs, 3)[f]}.png").write_bytes(b"x")
        (rend / f"{D.job_ids(hs, 4)['east']}.png").write_bytes(b"x")
        ids, raw = D.pick_renders(hs, 4, rend)
        check("a head takes every facing from its newest round (no v3 south beside a v4 east)",
              all("_v4_" in ids[f] for f in D.FACINGS) and not raw["south"].is_file(), ids)
        ms = next(x for x in s if x["subject"] == "RSW_Togruta__Montrals")
        for f in ("south", "east"):
            (rend / f"{D.job_ids(ms, 1)[f]}.png").write_bytes(b"x")
        (rend / f"{D.job_ids(ms, 4)['north']}.png").write_bytes(b"x")
        ids, raw = D.pick_renders(ms, 4, rend)
        check("an attachment takes each facing's newest render", "_v1_" in ids["south"] and "_v4_" in ids["north"]
              and all(p.is_file() for p in raw.values()), ids)

    # --- a failed rebuild must leave nothing for judge to submit
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        specs, renders = root / "specs", root / "renders"
        specs.mkdir()
        renders.mkdir()
        subject = hs["subject"]
        stale = specs / f"{subject}.spec.json"
        stale.write_text(json.dumps(dict(subject=subject, candidate="r1")))
        east = D.job_ids(hs, 2)["east"]
        (renders / f"{east}.png").write_bytes(b"round 2 east")
        with patch.object(D, "data", return_value=root):
            spec_rc = D.main(["spec", "--round", "2", subject])
            with patch.object(D.subprocess, "run", return_value=D.subprocess.CompletedProcess([], 0)) as runner:
                judge_rc = D.main(["judge", "--run-id", "r2", subject])
        check("an incomplete rebuild cannot submit the previous spec",
              spec_rc == 1 and judge_rc == 2 and not stale.exists() and not runner.called,
              (spec_rc, judge_rc, stale.exists(), runner.call_count))

    # --- a complete rebuild writes its spec into specs/ and leaves every render's bytes alone
    # (Gungan F round 9, 2026-12-02: the spec JSON was written over the north render, because the grey loop's
    # `for f, p in raw.items()` rebound the spec path `p`)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "specs").mkdir()
        (root / "renders").mkdir()
        subject = hs["subject"]
        renders = {f: root / "renders" / f"{D.job_ids(hs, 5)[f]}.png" for f in D.FACINGS}
        for p in renders.values():
            head_png(p)
        before = {f: D.sha(p) for f, p in renders.items()}

        def fake_fit(s, files, out):
            return {f: str(p) for f, p in files.items()}

        def fake_run(argv, **_k):
            Path(argv[argv.index("--out") + 1]).write_bytes(b"panel")
            return D.subprocess.CompletedProcess(argv, 0, "", "")

        with (patch.object(D, "data", return_value=root), patch.object(D, "fit_set", fake_fit),
              patch.object(D.subprocess, "run", fake_run),
              patch.dict(sys.modules, head_truth=type(sys)("head_truth"))):
            sys.modules["head_truth"].truth = lambda spec: None
            spec_rc = D.main(["spec", "--round", "5", subject])
        spec_file = root / "specs" / f"{subject}.spec.json"
        after = {f: D.sha(p) for f, p in renders.items()}
        check("a complete rebuild writes the spec in specs/ and changes no render",
              spec_rc == 0 and spec_file.is_file() and after == before,
              (spec_rc, spec_file.is_file(), [f for f in D.FACINGS if after[f] != before[f]]))

    # --- install accepts the judged set and refuses every facing if one changed after ACCEPT
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        subject, candidate = hs["subject"], "r1"
        specs, run, verdicts = root / "specs", root / "runs" / "r1", root / "delegated" / "day"
        for directory in (specs, run, verdicts):
            directory.mkdir(parents=True)
        files = {f: root / f"{f}.png" for f in D.FACINGS}
        for shade, p in enumerate(files.values(), start=200):
            head_png(p, fill=(shade, shade, shade))
        decision = dict(subject=subject, candidate=candidate, decision="ACCEPT",
                        source_sha256={f: D.sha(p) for f, p in files.items()})
        (run / "decisions.jsonl").write_text(json.dumps(decision) + "\n")
        (verdicts / f"{subject}__{candidate}.json").write_text(json.dumps(decision))
        (specs / f"{subject}.spec.json").write_text(json.dumps(
            dict(images={f: str(p) for f, p in files.items()}, target_texpath=hs["tex"])))
        installed = []

        def record_accepted_install(argv, **_kwargs):
            file_arg = argv.index("--file")
            installed.append((argv[file_arg - 1], D.sha(Path(argv[file_arg + 1]))))
            return D.subprocess.CompletedProcess(argv, 0, "", "")

        expected = [(f"{hs['tex']}_{f}.png", decision["source_sha256"][f]) for f in D.FACINGS]
        with (patch.object(D, "data", return_value=root), patch.object(D, "REPO", root),
              patch.object(D, "RUNS", run.parent), patch.object(D, "DELEGATED", verdicts.parent),
              patch.object(D.subprocess, "run", side_effect=record_accepted_install) as installer):
            accepted_rc = D.main(["install", "--run-id", "r1"])
            check("install pairs each ACCEPTed facing's source bytes with its destination exactly once",
                  accepted_rc == 0 and sorted(installed) == sorted(expected),
                  (accepted_rc, installed, expected))
            installer.reset_mock()
            head_png(files["east"], fill=(190, 190, 190))
            install_rc = D.main(["install", "--run-id", "r1"])
        check("install refuses changed east bytes before invoking the installer",
              install_rc == 1 and not installer.called, (install_rc, installer.call_count))

    # --- install --ruled: a judge's ruling names a job; install the spec only when the spec was fitted from that job
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        subject = hs["subject"]
        (root / "specs").mkdir()
        files = {f: root / f"{f}.png" for f in D.FACINGS}
        for shade, p in enumerate(files.values(), start=190):
            head_png(p, fill=(shade, shade, shade))
        ruled_job = D.job_base(hs, 3)
        spec = root / "specs" / f"{subject}.spec.json"
        spec.write_text(json.dumps(dict(images={f: str(p) for f, p in files.items()}, target_texpath=hs["tex"],
                                        artpipe_job=ruled_job)))
        ok = D.subprocess.CompletedProcess([], 0, "", "")
        installed = []

        def record_install(argv, **_kwargs):
            source = Path(argv[argv.index("--file") + 1])
            destination = argv[argv.index("--file") - 1]
            installed.append((destination, D.sha(source)))
            return ok

        expected = [(f"{hs['tex']}_{f}.png", D.sha(files[f])) for f in D.FACINGS]
        with (patch.object(D, "data", return_value=root), patch.object(D, "REPO", root),
              patch.object(D, "DELEGATED", root / "delegated"),
              patch.object(D.subprocess, "run", side_effect=record_install) as installer):
            ruled_rc = D.main(["install", "--ruled", f"{subject}={ruled_job}", "--ruling", "note X"])
            whys = [c.args[0][c.args[0].index("--why") + 1] for c in installer.call_args_list]
            cited = {w[len(D.DELEGATED_ART):].split()[0] for w in whys if w.startswith(D.DELEGATED_ART)}
            vf = root / next(iter(cited)) if len(cited) == 1 else None
            v = json.loads(vf.read_text()) if vf and vf.is_file() else {}
            check("install --ruled installs every facing, citing a verdict file in the repo that records the ruling "
                  "(art_guard admits a delegated install only by its verdict file)",
                  ruled_rc == 0 and installer.call_count == len(D.FACINGS)
                  and all(w.startswith(D.DELEGATED_ART) for w in whys)
                  and v.get("decision") == D.RULED_DECISION
                  and v.get("ruling") == "note X" and v.get("artpipe_job") == ruled_job
                  and v.get("source_sha256") == {f: D.sha(p) for f, p in files.items()},
                  (ruled_rc, installer.call_count, whys, v))
            check("install --ruled pairs each facing's source bytes with its destination exactly once",
                  sorted(installed) == sorted(expected), installed)
            installer.reset_mock()
            other_rc = D.main(["install", "--ruled", f"{subject}={D.job_base(hs, 4)}", "--ruling", "note X"])
            check("install --ruled refuses a spec fitted from another job before invoking the installer",
                  other_rc == 1 and not installer.called, (other_rc, installer.call_count))
            installer.reset_mock()
            try:
                bare_rc = D.main(["install", "--ruled", f"{subject}={ruled_job}"])
            except SystemExit as e:
                bare_rc = e.code
            check("install --ruled without --ruling installs nothing", bare_rc not in (0, None) and not installer.called,
                  (bare_rc, installer.call_count))

    # --- register: an attachment keeps the donor's width and base; a taller picture stays taller
    from PIL import ImageDraw
    tall = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    ImageDraw.Draw(tall).rectangle((100, 20, 299, 419), fill=(200, 200, 200, 255))     # 200 wide, 400 tall
    box = (150, 200, 350, 400)                                                         # donor: 200 wide, 200 tall
    got = D.alpha_box(D.register(tall, box))
    check("register: donor width and base kept, the taller height kept",
          got and abs((got[2] - got[0]) - 200) <= 2 and abs(got[3] - 400) <= 2 and (got[3] - got[1]) > 300, got)
    # --- register onto the canon footprint (RIMMANDRAKE_REDRAW_MONTRALS_TALLER_CANON_HEIGHT): the montral tips land on
    # the canon tip line, the width and base stay the donor's, and nothing below the crown line moves
    short = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    dr = ImageDraw.Draw(short)
    dr.rectangle((150, 300, 349, 399), fill=(200, 200, 200, 255))      # the lekku band below the crown
    dr.rectangle((150, 250, 179, 299), fill=(90, 90, 90, 255))         # two short montral cones above the crown (y=300)
    dr.rectangle((320, 250, 349, 299), fill=(90, 90, 90, 255))
    canon = D.register(short, box, tip=60, crown=300)
    cb = D.alpha_box(canon)
    check("register onto the canon footprint: tips on the tip line, donor width and base kept",
          cb and abs(cb[1] - 60) <= 2 and abs((cb[2] - cb[0]) - 200) <= 2 and abs(cb[3] - 400) <= 2, cb)
    plain = D.register(short, box)
    check("register onto the canon footprint: the part below the crown line is the plain registration's, pixel for pixel",
          canon.crop((0, 300, 512, 512)).tobytes() == plain.crop((0, 300, 512, 512)).tobytes())
    check("register onto the canon footprint: the cones keep their width, only their height grows",
          D.alpha_box(canon.crop((150, 0, 180, 300))) == (0, 60, 30, 300), D.alpha_box(canon.crop((150, 0, 180, 300))))
    # the tip line comes from the installed Togruta heads: crown minus CANON_RISE head heights
    heads = {"Female_Togruta0": (180, 150, 330, 350), "Male_Togruta0": (180, 160, 330, 360)}
    with tempfile.TemporaryDirectory() as td:
        hd = Path(td) / D.HEAD_DIR / "Togruta"
        hd.mkdir(parents=True)
        for stem, bx in heads.items():
            im = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
            ImageDraw.Draw(im).rectangle((bx[0], bx[1], bx[2] - 1, bx[3] - 1), fill=(200, 200, 200, 255))
            im.save(hd / f"{stem}_south.png")
        with patch.object(D, "TEX", Path(td)):
            crown, hh = D.togruta_crown("south")
            tip = D.canon_tip("south")
        check("togruta_crown: the median crown and head height of the installed Togruta heads",
              (crown, hh) == (155, 200), (crown, hh))
        check("canon_tip: CANON_RISE head heights above the crown", tip == round(155 - D.CANON_RISE * 200), tip)
        with patch.object(D, "TEX", Path(td) / "absent"):
            try:
                D.togruta_crown("south")
                gone = "no error"
            except SystemExit as e:
                gone = str(e)
        check("togruta_crown: no installed head is 'could not look', never a guessed crown", "could not look" in gone,
              gone)

    # --- the canon-height row of the outcome check: the installed montral tips against the installed Togruta crown
    with tempfile.TemporaryDirectory() as td:
        tex = Path(td)
        ms = next(x for x in s if x["module"] == "attachment")
        for f in D.FACINGS:
            im = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
            ImageDraw.Draw(im).rectangle((180, 150, 329, 349), fill=(200, 200, 200, 255))    # crown 150, 200 tall
            (tex / D.HEAD_DIR / "Togruta").mkdir(parents=True, exist_ok=True)
            im.save(tex / D.HEAD_DIR / "Togruta" / f"Female_Togruta0_{f}.png")

        def montrals(top):
            for f in D.FACINGS:
                im = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
                ImageDraw.Draw(im).rectangle((150, top, 359, 420), fill=(200, 200, 200, 255))
                (tex / ms["tex"]).parent.mkdir(parents=True, exist_ok=True)
                im.save(tex / f"{ms['tex']}_{f}.png")
        with patch.object(D, "TEX", tex):
            montrals(16)                    # 0.67 head heights above the crown
            tall = D.montral_height_row()
            montrals(70)                    # 0.40: the r7 that this ticket replaces
            short = D.montral_height_row()
            (tex / f"{ms['tex']}_east.png").unlink()
            gone = D.montral_height_row()
        check("canon height row: tips 0.67 head heights above the crown -> MET", tall["state"] == "MET", tall)
        check("canon height row: tips 0.40 head heights above the crown -> UNMET, naming the rise",
              short["state"] == "UNMET" and "0.40" in short["why"], short)
        check("canon height row: a missing facing -> UNMEASURED", gone["state"] == "UNMEASURED", gone)

    # --- file --canon-height: each montral facing repaints a guide drawn on the canon footprint, sent to Archmagi
    sent, cmds = {}, []
    guides = {f: Path(f"/x/guide_{f}.png") for f in D.FACINGS}
    with tempfile.TemporaryDirectory() as td, \
            patch.object(D, "data", lambda: Path(td)), \
            patch.object(D, "canon_guide", lambda s, out: guides), \
            patch.object(D, "send_file", lambda local, dest: sent.__setitem__(str(local), dest) or True), \
            patch.object(D, "remote", lambda cmd, stdin=None, timeout=900: cmds.append((cmd, stdin)) or
                         __import__("subprocess").CompletedProcess([], 0, "", "")):
        rc = D.main(["file", "--round", "8", "--canon-height", "--dry-run", "RSW_Togruta__Montrals"])
    flat = json.loads(cmds[0][1]) if cmds else []
    refs = {r["id"].rsplit("_", 1)[1]: r.get("reference") for r in flat}
    check("file --canon-height: one row per facing, each repainting its guide as sent to Archmagi",
          rc == 0 and set(refs) == set(D.FACINGS) and all(refs[f] == sent.get(str(guides[f])) for f in D.FACINGS)
          and all(v.startswith(D.REMOTE_ROWS) for v in refs.values()) and "canon_reference" not in flat[0],
          (rc, refs, sent))
    check("file --canon-height: the prompt asks for the taller montrals of the guide",
          flat and all("tall" in r["prompt"].lower() for r in flat), [r["prompt"][-200:] for r in flat])
    try:
        D.main(["file", "--round", "8", "--canon-height", "--dry-run", "RSW_Togruta__Female0"])
        head = "no error"
    except SystemExit as e:
        head = str(e)
    check("file --canon-height refuses a head set (it reshapes the montrals attachment only)", "montrals" in head, head)
    # --- judge_fix: a request about the set never reaches a one-facing job as "three facings"
    with tempfile.TemporaryDirectory() as td:
        old_runs = D.RUNS
        D.RUNS = Path(td)
        try:
            (D.RUNS / "rx").mkdir()
            (D.RUNS / "rx" / "decisions.jsonl").write_text(json.dumps(dict(subject="S", regen=dict(request=dict(
                edits=[dict(change="The eye pods match across all three facings and the three views, from the "
                                 "notch at the top down the back of the skull. In all facings and all four facings the wings "
                                 "are raised overhead, no top-down view.")])))) + "\n")
            fx = D.judge_fix("rx", "S")
        finally:
            D.RUNS = old_runs
        check("judge_fix: no 'three facings' in a one-facing prompt", "three" not in fx.lower() and fx, fx)
        check("judge_fix: 'at the top down the back' is not read as an overhead camera",
              fill_queue_camera(fx) and "the top, down the back" in fx, fx)

        check("judge_fix: no phrase is left that filing refuses", not COMMON.facing_contradictions(fx), COMMON.facing_contradictions(fx))

    # --- wire: the def edit on the real defs (text only), and idempotent
    h0, g0 = D.HEADS_XML.read_text(), D.GENES_XML.read_text()
    check("wire: no head gene that ships paints its head through a mask that we do not have", not D.BS_HEAD.search(g0), D.BS_HEAD.findall(g0)[:1])
    gone = D.wire_defs(h0, g0.replace("<forcedHeadTypes>\n      <li>RSW_GandHead</li>\n    </forcedHeadTypes>", """<forcedHeadTypes>
      <li>RSW_GandHead</li>
    </forcedHeadTypes>
    <modExtensions>
      <li Class="BigAndSmall.PawnExtension">
        <headPaths>
          <Male>RimMandrakeSW/x</Male>
        </headPaths>
        <headMaterial>
          <shader>CutoutComplex</shader>
        </headMaterial>
      </li>
    </modExtensions>"""), set())[1]
    check("wire: a donor's masked head material comes off its gene and nothing else does", "RSW_GandHead" in g0 and not D.BS_HEAD.search(gone)
          and gone == D.wire_defs(h0, g0, set())[1])
    ours = {x["target_def"] for x in s if x["species"] in ("Togruta", "Dathomirian") and x["module"] == "head"}
    h1, g1, _n = D.wire_defs(h0, g0, ours)
    tb = __import__("re").search(r'<HeadTypeDef Name="RimMandrake_TogrutaHeadBase".*?</HeadTypeDef>', h1, 16).group(0)
    check("wire: Togruta base loses its skin-shader override", "useSkinShader>false" not in tb and "CutoutComplex" not in tb, tb)
    mg = __import__("re").search(r"<defName>RSW_TogrutaMontrals</defName>.*?</GeneDef>", g1, 16).group(0)
    check("wire: montrals skin-coloured with the skin shader", "<colorType>Skin</colorType>" in mg
          and "<useSkinShader>true</useSkinShader>" in mg and "CutoutComplex" not in mg, mg)
    h2, g2, n2 = D.wire_defs(h1, g1, ours)
    check("wire is idempotent", (h2, g2) == (h1, g1) and all("already" in x for x in n2), n2)
    other = lambda t: __import__("re").sub(r'<HeadTypeDef Name="RimMandrake_(Togruta|Dathomirian)HeadBase".*?</HeadTypeDef>', "", t, flags=16)
    check("wire touches no other head def", other(h1) == other(h0))

    # --- wire: a part the redrawn head paints is no longer drawn by a gene as well
    xt = (D.XENOTYPES / "RimMandrakeXenotypes.xml").read_text()
    fake = "".join(f"  <XenotypeDef>\n    <defName>{x}</defName>\n    <genes>\n      <li>Keep_Me</li>\n" + "".join(
        f"      <li>{g}</li>\n" for g in gs) + "    </genes>\n  </XenotypeDef>\n"
        for sp in D.PAINTED_PARTS.values() for x, gs in sp.items())
    w1, wn = D.wire_parts(fake, {"Taung"})
    tau = lambda t: t.split("<defName>RSW_RimMandrakeTaung")[1].split("</XenotypeDef>")[0]
    check("wire: a redrawn species loses the genes that draw what its head paints", "RSW_" not in tau(w1)
          and "Keep_Me" in tau(w1) and len(wn) == 5, tau(w1))
    check("wire: a species that waits for a head keeps its parts", w1.split("<defName>RSW_RimMandrakeTaung")[0]
          == fake.split("<defName>RSW_RimMandrakeTaung")[0] and "chinspines" in w1)
    check("wire: painted parts are dropped once", D.wire_parts(w1, {"Taung"}) == (w1, []))
    check("wire: every PAINTED_PARTS xenotype is in the shipped file, under a species we draw",
          all(f"<defName>{x}</defName>" in xt for v in D.PAINTED_PARTS.values() for x in v)
          and set(D.PAINTED_PARTS) <= set(D.SPECIES))
    dn = {x["species"] for x in s if x["module"] == "head"}
    check("the Zygerrian has a head of its own, not the Cathar's", "Zygerrian" in dn and "RSW_CatharHead" not in
          xt.split("<defName>RSW_RimMandrakeZygerrian")[1].split("</XenotypeDef>")[0])

    # --- a fit that misses only because one view came out smaller is levelled, not redrawn
    short = "east skull height vs south: 0.837 (limit 0.900)"
    wide = "east side skull wider than front: 1.248 (limit 1.200)"
    check("a side view a little short is scaled level", D.refit_args([short], []) == ["--facing-scale", "east=1.108"],
          D.refit_args([short], []))
    check("a wide profile is squeezed after the views are level", D.refit_args([short, wide], []) == ["--facing-scale", "east=1.108"]
          and D.refit_args([wide], ["--facing-scale", "east=1.108"])[-2:] == ["--squeeze-x", "east=0.952"])
    check("a view far too small, a second miss after its scale, and any other miss go back to the painter",
          D.refit_args(["east skull height vs south: 0.600 (limit 0.900)"], []) is None
          and D.refit_args([short], ["--facing-scale", "east=1.108"]) is None
          and D.refit_args([short, "south touches canvas edge: 0.001 (limit 0.010)"], []) is None and D.refit_args([], []) is None)

    print(f"selftest_species_heads_redraw: {len(FAILS)} failed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
