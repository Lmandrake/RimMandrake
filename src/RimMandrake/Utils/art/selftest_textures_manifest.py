#!/usr/bin/env python3
"""art_sheet --textures: a texture C# draws with no def gets a census row sized by its manifest (runtimeSize), its
same-part rows are linked across looks, former paths ride on the resource, and the resolver honours the size."""
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import art_sheet as A  # noqa: E402
import scale_panel as SP  # noqa: E402

fails = []


def check(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        fails.append(what)


man = {"rows": [
    {"key": "T_00_Clamp_0Scrapper", "label": "clamp — Scrapper", "part": "Clamp", "look": "Scrapper", "section": "T",
     "resources": ["Mod/New/Clamp"], "former": ["Mod/Old/Clamp", "Mod/Old/Other"],
     "size": {"drawSize": [1.5, 1.5], "footprint": [2, 2], "source": "X.cs:1 TapSize"}, "render_match": "scrapper"},
    {"key": "T_00_Clamp_1Industrial", "label": "clamp — Industrial", "part": "Clamp", "look": "Industrial", "section": "T",
     "resources": ["Mod/New/Styles/Industrial/Clamp"], "size": {"drawSize": [0.32, 0.08], "source": "Y.cs:2"}, "reopen": True,
     "candidates": [{"label": "clamp, new", "source": "made here", "faces": {"south": "x.png"}}]}],
    "lead_html": "<p>LEAD</p>", "ground_terrain": "RM_FE_Ash_Deep"}
with tempfile.TemporaryDirectory() as td:
    mp = Path(td) / "m.json"
    mp.write_text(json.dumps(man))
    old_out = A.BIOME_OUT
    A.BIOME_OUT = Path(td)
    try:
        cpath, key = A.textures_census("selftest_tex", mp, "T")
    finally:
        A.BIOME_OUT = old_out
    c = json.loads(cpath.read_text())
    b = c["biomes"][key]
    rows = {r["key"]: r for r in b["rows"]}
    check(b["lead_html"] == "<p>LEAD</p>", "lead html carried to the census")
    check(b["ground_terrain"] == "RM_FE_Ash_Deep", "manifest ground_terrain carried to the census")
    r0 = rows["T_00_Clamp_0Scrapper"]
    check([t["defName"] for t in r0["twins"]] == ["T_00_Clamp_1Industrial"], "same part linked across looks")
    check(r0["art"]["resources"][0]["former"] == ["Mod/Old/Clamp"], "former path kept only for the same file name")
    check(r0["render_match"] == "scrapper", "render filter carried")
    check(r0["reopen"] is False and rows["T_00_Clamp_1Industrial"]["reopen"] is True, "manifest reopen carried (default off)")
    db_path = Path(td) / "defs.sqlite"
    with sqlite3.connect(db_path) as db:
        db.execute("create table provenance (key text, value text)")
        db.execute("create table mods (load_order int, name text, package_id text, root_dir text)")
    R = SP.Resolver(db_path)
    s = R.size(r0)
    check(s["status"] == "measured" and s["drawSize"] == [1.5, 1.5] and s["footprint"] == [2, 2]
          and "X.cs:1" in s["source"], "resolver sizes a runtime row from its manifest, citing the source")
    s1 = R.size(rows["T_00_Clamp_1Industrial"])
    check(s1["footprint"] == [1, 1] and s1["quad"] == 0.32, "default footprint 1x1, quad = drawn width")
    check(R.describe(r0).get("label") == "clamp — Scrapper", "describe uses the manifest")
# a texture-manifest row may name a corpse/dessicated render family exactly; a biome row never joins one
class _Idx:
    variants = {"s1": [{"kind": "artpipe", "job": "pyr_dessicated_wasp_south", "facing": "south", "date": "2026-10-14"}]}
    def is_purged(self, sha):
        return False
_none = A.name_render_cols(_Idx(), ["wasp"], ["pyr_dessicated_wasp"])
_one = A.name_render_cols(_Idx(), ["wasp"], ["pyr_dessicated_wasp"], exact_any=True)
check(_none == [], "a dessicated render never joins a body row, even named exactly")
check(len(_one) == 1 and _one[0]["faces"] == {"south": "s1"}, "a texture row joins the dessicated family it names")
_word = A.name_render_cols(_Idx(), ["wasp"], [], exact_any=True)
check(_word == [], "exact_any admits only EXACT names, never a corpse joined by word")
# a stand-in (vanilla art no ledger holds) becomes the row's IN GAME column, never purgeable, bytes put in the store
import hashlib as _h
_put = []
_orig_put = A.L.store_put_bytes
A.L.store_put_bytes = lambda b, sha: _put.append(sha)
try:
    with tempfile.TemporaryDirectory() as td2:
        f = Path(td2) / "x_south.png"
        f.write_bytes(b"not-really-a-png")
        sc = A.standin_col({"res": "Things/X", "label": "vanilla stand-in X", "source": "S", "faces": {"south": str(f)}})
finally:
    A.L.store_put_bytes = _orig_put
_sha = _h.sha256(b"not-really-a-png").hexdigest()
check(sc["faces"] == {"south": _sha} and _put == [_sha], "stand-in bytes stored and keyed by sha")
check(sc["kind"] == "donor" and sc["winner"] and not sc["ours"] and sc["label"].startswith("IN GAME"),
      "stand-in is the IN GAME donor column")
check(not A.purgeable_col(sc), "the IN GAME stand-in cannot be purged")
# a row whose IN GAME picture is a stand-in prefills the render named for it; a plain row keeps "what the game shows"
_ren = {"letter": "A", "kind": "artpipe", "bound": True, "faces": {"south": "r"}}
_std = dict(sc, letter="B")
_l, _why, _ = A.prefill_for({"cols": [_ren, _std]}, [])
check(_l == "A" and "stand-in" in _why, "stand-in row prefills the named render")
_l2, _, _ = A.prefill_for({"cols": [_ren, dict(_std, standin=False)]}, [])
check(_l2 == "B", "without a stand-in the prefill stays what the game shows now")
# a manifest size may carry drawOffset (a proposed def taller than its footprint, base on the south edge); absent = centred
_o = SP.runtime_size("X", {"drawSize": [1, 1.5], "footprint": [1, 1], "offset": [0, 0.25], "source": "t"})
check(_o["offset"] == [0.0, 0.25], "runtimeSize offset is honoured")
check(SP.runtime_size("X", {"drawSize": [1, 1], "source": "t"})["offset"] == [0.0, 0.0], "runtimeSize offset defaults to 0")
# a candidate (a picture made for this sheet that no ledger holds) is a pickable column, prefilled, never IN GAME or purgeable
check(rows["T_00_Clamp_1Industrial"]["candidates"][0]["label"] == "clamp, new" and r0["candidates"] == [], "candidates carried to the census")
_candidate_writes = []
A.L.store_put_bytes = lambda b, sha: _candidate_writes.append((b, sha))
try:
    with tempfile.TemporaryDirectory() as td3:
        f = Path(td3) / "c_south.png"
        f.write_bytes(b"candidate")
        cc = A.candidate_col({"label": "clamp, new", "source": "made here", "faces": {"south": str(f)}})
finally:
    A.L.store_put_bytes = _orig_put
_candidate_sha = _h.sha256(b"candidate").hexdigest()
check(_candidate_writes == [(b"candidate", _candidate_sha)] and cc["faces"] == {"south": _candidate_sha},
      "candidate bytes stored and keyed by sha")
check(cc["ours"] and not cc["winner"] and A._short(cc) == "clamp, new",
      "candidate named by its label; not shown as IN GAME")
check(not A.purgeable_col(cc) and A.purgeable_col({"kind": "artpipe"}) and not A.purgeable_col({"kind": "live"}),
      "a candidate has no store-delete button; a render keeps it")
_l3, _why3, _ = A.prefill_for({"cols": [dict(cc, letter="A")]}, [])
check(_l3 == "A" and "no earlier" not in _why3, "a candidate-only row prefills its candidate: " + _why3)
# an `ideas` manifest: one question for each row ("do we want one of our own?"), its groups and suggestions kept in order
_row = lambda k, sec, pre: {"key": k, "label": k.lower(), "section": sec, "description": f"what {k} is", "prefill": pre, "why": f"why {k}",
                            "resources": [f"Ideas/{k}"], "size": {"drawSize": [4.5, 2], "footprint": [1, 1], "source": "a portrait"},
                            "reference_textures": [f"{k}.png"]}
_ideas = {"ideas": {"options": [{"key": "paint", "label": "we paint our own"}, {"key": "leave", "label": "leave it out"}],
                    "criterion": "c", "invented": []},
          "rows": [_row("HAT", "Farmers", "paint"), _row("COAT", "Hutt court", "leave"), _row("MASK", "Farmers", "paint")]}


def _ideas_census(m):
    with tempfile.TemporaryDirectory() as td4:
        (Path(td4) / "m.json").write_text(json.dumps(m))
        was, A.BIOME_OUT = A.BIOME_OUT, Path(td4)
        try:
            p4, k4 = A.textures_census("selftest_ideas", Path(td4) / "m.json", "I")
            return json.loads(p4.read_text())["biomes"][k4]
        finally:
            A.BIOME_OUT = was


_b = _ideas_census(_ideas)
check(_b.get("ideas") == _ideas["ideas"] and "ideas" not in b, "ideas carried to the census; a plain manifest has none")
check(all(not r["twins"] for r in _b["rows"]), "ideas with no part are not linked to each other as one part")
_its = [{"id": k, "flags": ["NO ART YET", "KEPT"], "prefill": "A", "band": "x", "contested": True} for k in ("COAT", "MASK", "HAT")]
_out = A.idea_rows(_its, _b["rows"]) if hasattr(A, "idea_rows") else []
check([(i["id"], i["group"], i["prefill"], i["prefillWhy"], i["effect"]) for i in _out]
      == [("HAT", "Farmers", "paint", "why HAT", "what HAT is"), ("COAT", "Hutt court", "leave", "why COAT", "what COAT is"),
          ("MASK", "Farmers", "paint", "why MASK", "what MASK is")], "each idea keeps the manifest's order, group, suggestion and sentence")
check(all(i["flags"] == ["KEPT"] and not i["contested"] for i in _out) and _out, "an idea never reads NO ART YET")


def _refused(change):
    m = json.loads(json.dumps(_ideas))
    change(m["rows"][1])
    try:
        _ideas_census(m)
    except SystemExit as e:
        return "COAT" in str(e)
    return False


check(_refused(lambda r: r.pop("why")), "an idea with no reason is refused by name")
check(_refused(lambda r: r.update(prefill="maybe")), "a suggestion that is no option is refused by name")
check(".gh.nostick{position:sticky}" in A.BIOME_STYLE, "the heading of a small group sticks too: no row stands under the heading of another group")
print("ALL PASS" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
