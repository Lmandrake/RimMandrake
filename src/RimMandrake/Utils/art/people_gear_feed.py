#!/usr/bin/env python3
"""people_gear_feed.py — the art queue's source of people and gear: every species head and every worn garment of ours that
still shows a donor's picture. The feeder (artpipe/idle_fill.py) runs `feed` on each tick, beside the biome audit.

Owed = the installed bytes are a donor's (species_heads_provenance.json, people_gear_provenance.json) AND the queue holds
no job of the set, of any round and in any state. A set the judge sends back is refiled by its own driver with the judge's
edits (`file --from-run`), never here.

    python3 src/RimMandrake/Utils/art/people_gear_feed.py list                      what is owed, most-met first
    python3 src/RimMandrake/Utils/art/people_gear_feed.py feed --cap N [--dry-run]   file up to N drawing jobs (on the
                                                                                    queue's machine)
`feed` prints one JSON line last: filed, owed (sets still owed after it), undescribed (donor heads that xenotypes draw and
no driver describes: a species needs its words in species_heads_redraw.SPECIES before it can be drawn)."""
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
import people_reach  # noqa: E402
import species_heads_redraw as D  # noqa: E402
import worn_gear_redraw as W  # noqa: E402

STATES = ("pending", "active", "done", "failed")
JOBS_PER_SET = len(D.FACINGS)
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
    donor, reach = D.donor_shas(), head_reach()
    sets = [s for s in D.sets() if s["module"] == "head" and any(
        (p := D.TEX / f"{s['tex']}_{f}.png").is_file() and D.sha(p) in donor for f in D.FACINGS)]
    return sorted(sets, key=lambda s: (-reach[s["target_def"]], s["subject"]))


def donor_gear() -> list[dict]:
    return W.owed()


def undescribed() -> list[str]:
    donor = D.donor_shas()
    paths = {h.findtext("defName"): h.findtext("graphicPath") for h in ET.parse(D.HEADS_XML).getroot().findall("HeadTypeDef")}
    return [n for n in D.unscoped() if any((p := D.TEX / f"{paths[n]}_{f}.png").is_file() and D.sha(p) in donor
                                           for f in D.FACINGS)]


def is_filed(first_round_base: str, ids: set) -> bool:
    """True when `ids` (job ids) hold any round of the set whose round-1 job base is given."""
    return any(re.match(re.escape(first_round_base[:-1]) + r"\d+(_|$)", i) for i in ids)


def owed(ids: set) -> list[dict]:
    """fill_queue rows of every set that is owed and not on the queue, in the order to draw them."""
    rows = [D.row_for(s, 1, None) for s in donor_heads()]
    rows += [W.row_for(s, 1, "", min(35 + i // 5, 90)) for i, s in enumerate(donor_gear())]
    return [r for r in rows if not is_filed(r["id"], ids)]


def queue_ids(root: Path) -> set:
    out = set()
    for st in STATES:
        out |= {n[:-5] for n in os.listdir(root / st) if n.endswith(".json") and n.startswith(("sphead_", "wgear_"))}
    return out


def feed(root: Path, cap: int, dry: bool) -> dict:
    rows = owed(queue_ids(root))
    now = rows[:max(cap, 0) // JOBS_PER_SET]
    res = dict(filed=0, owed=len(rows), undescribed=len(undescribed()), rc=0)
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
        res["owed"] -= res["filed"] // JOBS_PER_SET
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
        print(f"{len(rows)} sets still show a donor's picture; undescribed heads: {undescribed()}")
        return 0
    sys.path.insert(0, str(HERE.parent / "artpipe"))
    import state_dir
    state_dir.require(state_dir.STATE_ROOT)
    res = feed(state_dir.STATE_ROOT, a.cap, a.dry_run)
    print(json.dumps(res))
    return res["rc"]


if __name__ == "__main__":
    sys.exit(main())
