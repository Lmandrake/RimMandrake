#!/usr/bin/env python3
"""people_gear_feed.py — the art queue's source of people and gear: every species head, droid, worn garment,
carried weapon and item of ours that still shows a donor's picture. The feeder (artpipe/idle_fill.py) runs `feed` on each tick, beside the biome audit.

Owed = the installed bytes are a donor's (species_heads_provenance.json, people_gear_provenance.json) AND the queue holds
no job of the set, of any round and in any state. A set the judge sends back is refiled by its own driver with the judge's
edits (`file --from-run`), never here.

    python3 src/RimMandrake/Utils/art/people_gear_feed.py list                      what is owed, most-met first
    python3 src/RimMandrake/Utils/art/people_gear_feed.py feed --cap N [--dry-run]   file up to N drawing jobs (on the
                                                                                    queue's machine)
`feed` prints one JSON line last: filed, owed (drawings still owed after it), undescribed (people art still on a donor's picture
that no driver here can draw: heads, weapons and items without words, and the kinds no driver covers yet, `uncovered`)."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import carried_gear_redraw as C  # noqa: E402
import droid_redraw as R  # noqa: E402
import item_icon_redraw as I  # noqa: E402
import people_reach  # noqa: E402
import species_heads_redraw as D  # noqa: E402
import worn_gear_redraw as W  # noqa: E402

STATES = ("pending", "active", "done", "failed")
PREFIXES = ("sphead_", "swdroid_", "wgear_", "weap_", I.PREFIX)      # the job ids of the five drivers
FILED_RE = re.compile(r"^(\d+) job\(s\) filed\b", re.M)


def head_reach() -> Counter:
    """{HeadTypeDef: summed weight of the xenotypes whose genes force it}."""
    genes = {g.findtext("defName"): g for g in ET.parse(D.GENES_XML).getroot().findall("GeneDef")}
    met, out = people_reach.xenotypes(), Counter()
    for x in sorted(D.XENOTYPES.glob("*.xml")):
        for xeno in ET.parse(x).getroot().iter("XenotypeDef"):
            weight = met[(xeno.findtext("defName") or "").strip()]
            for li in xeno.iterfind("genes/li"):
                gene = genes.get((li.text or "").strip())
                for h in gene.iterfind("forcedHeadTypes/li") if gene is not None else ():
                    out[(h.text or "").strip()] += weight
    return out


def donor_heads() -> list[dict]:
    """The head sets owed: a donor's bytes, or an own head (species_heads_own.py) that is not drawn yet."""
    donor, reach = D.donor_shas(), head_reach()
    sets = [s for s in D.sets() if s["module"] == "head" and any(
        D.sha(p) in donor if (p := D.TEX / f"{s['tex']}_{f}.png").is_file() else s.get("own") for f in D.FACINGS)]
    return sorted(sets, key=lambda s: (-reach[s["target_def"]], s["subject"]))


def donor_gear() -> list[dict]:
    return W.owed()


def donor_weapons() -> list[dict]:
    return [s for s in C.owed() if C.text_for(s["key"])]


def donor_items() -> list[dict]:
    return I.by_name([])


def uncovered() -> Counter:
    """{texture folder: count} of people-art pictures still a donor's that no driver of this file draws (head attachments,
    gene icons, projectiles, furniture): named on every tick, so the feeder never calls them nothing."""
    covered = {f"{D.MOD}/Textures/{s['tex']}_{f}.png" for s in D.sets() for f in D.FACINGS}
    for s in W.slots():
        covered |= {p.relative_to(D.REPO).as_posix() for p in W.pictures(s).values() if p.is_relative_to(D.REPO)}
        covered |= {f"{s['mod']}/Textures/{i}.png" for i in s["icons"]}
    covered |= {C.shipped(s).relative_to(D.REPO).as_posix() for s in C.slots()}
    covered |= {I.picture(s, t).relative_to(D.REPO).as_posix() for s in I.slots() for t in s["pics"]}
    drawn = R.sets()
    covered |= {p.relative_to(D.REPO).as_posix() for s in drawn for p in R.pictures(s).values()}
    covered |= {p.relative_to(D.REPO).as_posix() for p in R.unused([s["tex"] for s in drawn if s["tex"] in R.TEXT], all_heads=True)}
    out = Counter()
    for r in json.loads(W.PROVENANCE.read_text())["rows"]:
        p = r["ours"]
        mod, _, tex = p.partition("/Textures/")
        if mod.startswith(C.MODS) and mod.split("/")[-1] not in I.BEASTS and p not in covered and not any(
                x in p for x in C.NOT_OURS) and (D.REPO / p).is_file() and D.sha(D.REPO / p) == r["sha"]:
            out[mod.split("/")[-1] + "/" + "/".join(tex.split("/")[:-1][:4])] += 1
    return out


def undescribed() -> list[str]:
    donor = D.donor_shas()
    paths = {h.findtext("defName"): h.findtext("graphicPath") for h in ET.parse(D.HEADS_XML).getroot().findall("HeadTypeDef")}
    heads = [n for n in D.unscoped() if any((p := D.TEX / f"{paths[n]}_{f}.png").is_file() and D.sha(p) in donor
                                            for f in D.FACINGS)]
    return heads + C.undescribed() + R.undescribed() + I.undescribed()


def is_filed(first_round_base: str, ids: set) -> bool:
    """True when `ids` (job ids) hold any round of the set whose round-1 job base is given."""
    return any(re.match(re.escape(first_round_base[:-1]) + r"\d+(_|$)", i) for i in ids)


def owed(ids: set) -> list[dict]:
    """fill_queue rows of every set that is owed and not on the queue, in the order to draw them."""
    rows = [D.row_for(s, 1, None) for s in donor_heads()]
    rows += [R.row_for(s, 1, "", min(30 + i // 4, 90)) for i, s in enumerate(R.owed())]
    rows += [W.row_for(s, 1, "", min(35 + i // 5, 90)) for i, s in enumerate(donor_gear())]
    rows += [C.row_for(s, 1, "", min(40 + i // 6, 90)) for i, s in enumerate(donor_weapons())]
    rows += [I.row_for(s, 1, "", min(50 + i // 8, 90)) for i, s in enumerate(donor_items())]
    return [r for r in rows if not is_filed(r["id"], ids)]


def jobs(rows: list[dict]) -> int:
    """Drawings the rows ask for: one per facing, one for a picture without facings."""
    return sum(max(len(r["facings"]), 1) for r in rows)


def within(rows: list[dict], cap: int) -> list[dict]:
    """The first rows that together ask for at most `cap` drawings."""
    n = 0
    while n < len(rows) and jobs(rows[:n + 1]) <= cap:
        n += 1
    return rows[:n]


def queue_ids(root: Path) -> set:
    out = set()
    for st in STATES:
        out |= {n[:-5] for n in os.listdir(root / st) if n.endswith(".json") and n.startswith(PREFIXES)}
    return out


def feed(root: Path, cap: int, dry: bool) -> dict:
    rows = owed(queue_ids(root))
    now, other = within(rows, cap), uncovered()
    res = dict(filed=0, owed=jobs(rows), undescribed=len(undescribed()) + sum(other.values()), rc=0,
               uncovered=dict(other.most_common(12)))
    if now:
        with tempfile.NamedTemporaryFile("w", suffix=".json", prefix="people_gear_", delete=False) as fh:
            json.dump(now, fh)
        try:
            r = subprocess.run([sys.executable, str(HERE.parent / "artpipe" / "fill_queue.py"), "--input", fh.name]
                               + (["--dry-run"] if dry else []), capture_output=True, text=True,
                               timeout=1200)     # hang guard: filing 200 rows takes about a minute
        finally:
            os.unlink(fh.name)
        print((r.stdout + r.stderr).strip()[-3000:])
        m = FILED_RE.search(r.stdout)
        res.update(rc=r.returncode, filed=int(m.group(1)) if m and not dry else 0)
        res["owed"] -= res["filed"]
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    p = sub.add_parser("feed")
    p.add_argument("--cap", type=int, required=True)
    p.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "list":
        rows = owed(set())
        for r in rows:
            print(r["priority"], r["id"], r["target_def"])
        print(f"{len(rows)} sets still show a donor's picture ({jobs(rows)} drawings); without words: {undescribed()}")
        for k, n in uncovered().most_common():
            print(f"  no driver yet: {n:4} {k}")
        return 0
    sys.path.insert(0, str(HERE.parent / "artpipe"))
    import state_dir
    state_dir.require(state_dir.STATE_ROOT)
    res = feed(state_dir.STATE_ROOT, a.cap, a.dry_run)
    print(json.dumps(res))
    return res["rc"]


if __name__ == "__main__":
    sys.exit(main())
