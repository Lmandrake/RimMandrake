#!/usr/bin/env python3
"""Proof for WEEPINGSTONES_SETTLED_FOLLOWUPS_1: the Vellak text, the huldu fur icon and the dead catches landed."""
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MOD = ROOT / "src/RimMandrake/WeepingStones"
ITEM = "WEEPINGSTONES_SETTLED_FOLLOWUPS_1"
# First 12 hex of the 2026-10-07 gapall renders these replace.
OLD = {"Huldu": "16c98b90489f", "Loomu": "e65730d0ee05", "Skarrin": "ff9591892cb8",
       "Vizhik": "ad6eb677ad19", "Karrek": "1e3b20c69bb2", "Ivvol": "98c2472bf02a"}
MURRIN_KEPT = "94ddb6a01d13"
# The art-eval pipeline redrew his kept murrin catch on a REGEN verdict (CATCH_WRONG; item
# MURRINCATCH_REDRAW_KEPT_BUT_OUTSHONE, owner card 2026-10-23 "Yes, but show me after"). The pin moves to the redraw, and
# only the ledgered install passes: its live event names the kept picture as prev and cites a keep ruling by that card.
MURRIN_REDRAWN = {"sha": "b91048586294e0b5c775652d1c27955bf0442a67aa9250bd5309df58ae7c0944",
                  "event": "dfec2357c9c448269c8e", "ruling": "4877abee8bb65670b5aa"}
REDRAW_CARD = "Kept art judged really bad: may the pipeline redraw it on its own? → Yes, but show me after"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def thing(xml: Path, name: str) -> ET.Element:
    for d in ET.parse(xml).getroot().iter("ThingDef"):
        if d.findtext("defName") == name:
            return d
    raise SystemExit(f"FAIL no ThingDef {name} in {xml}")


def installs() -> dict[str, str]:
    """sha -> the install event's text, across every seat's art shard."""
    out: dict[str, str] = {}
    for shard in (ROOT / "infrastructure/state/art/events").glob("*.jsonl"):
        for line in shard.read_text(encoding="utf-8").splitlines():
            if ITEM in line:
                ev = json.loads(line)
                # the binding carries the source creature, so it wins over the same sha's live event
                if ev.get("sha") and (ev.get("source_creature") or ev["sha"] not in out):
                    out[ev["sha"]] = line
    return out


def art_events(*ids: str) -> dict[str, dict]:
    """The art ledger events with these ids, across every seat's shard."""
    out: dict[str, dict] = {}
    for shard in (ROOT / "infrastructure/state/art/events").glob("*.jsonl"):
        for line in shard.read_text(encoding="utf-8").splitlines():
            if any(i in line for i in ids):
                ev = json.loads(line)
                if ev.get("id") in ids:
                    out[ev["id"]] = ev
    return out


def murrin_catch_redraw(cur: str) -> list[str]:
    """Problems with the murrin catch: it must be the ledgered redraw that replaced his kept picture."""
    r = MURRIN_REDRAWN
    if cur.startswith(MURRIN_KEPT):
        return ["RM_MurrinCatch is still the kept silver heap that the art-eval pipeline judged CATCH_WRONG"]
    if cur != r["sha"]:
        return [f"RM_MurrinCatch {cur[:12]} is neither the kept picture nor its ledgered redraw {r['sha'][:12]}"]
    evs = art_events(r["event"], r["ruling"])
    ev, ru = evs.get(r["event"], {}), evs.get(r["ruling"], {})
    if not (ev.get("type") == "live" and ev.get("sha") == r["sha"] and (ev.get("prev") or "").startswith(MURRIN_KEPT)
            and ev.get("ruling_id") == r["ruling"]):
        return [f"art ledger event {r['event']} does not install the redraw over the kept picture"]
    if not (ru.get("type") == "ruling" and ru.get("verdict") == "keep" and ru.get("by_card") == REDRAW_CARD):
        return [f"art ledger ruling {r['ruling']} is not a keep by the kept-art redraw card"]
    return []


def lineage(ledger: dict[str, str], cur: str) -> str:
    """The sha of this item's install that `cur` descends from: a later install (an outline repaint, say) records the
    picture it replaced as `prev` on its live event, so a repaint of this item's catch still traces back to it."""
    prevs: dict[str, str] = {}
    for shard in (ROOT / "infrastructure/state/art/events").glob("*.jsonl"):
        for line in shard.read_text(encoding="utf-8").splitlines():
            if '"type":"live"' in line and '"prev"' in line:
                ev = json.loads(line)
                if ev.get("sha") and ev.get("prev"):
                    prevs.setdefault(ev["sha"], ev["prev"])
    seen = set()
    while cur not in ledger and cur in prevs and cur not in seen:
        seen.add(cur)
        cur = prevs[cur]
    return cur


def source_of(ledger: dict[str, str], cur: str, n: str) -> str | None:
    """Why the catch of RM_<n> whose live sha is `cur` fails its source record, or None: a ledger event of this item
    must name the creature and a settled picture of it, and that picture must really be RM_<n>'s in the ledger."""
    ev = json.loads(ledger.get(cur, "{}"))
    if ev.get("source_creature") != f"RM_{n}":
        return f"names source {ev.get('source_creature')!r}"
    src = ev.get("source_sha") or ""
    folder = f"Things/Pawn/Animal/RM_{n}/RM_{n}_"
    if folder not in (ev.get("source_rel") or ""):
        return f"source_rel {ev.get('source_rel')!r} is not RM_{n}'s art"
    for shard in (ROOT / "infrastructure/state/art/events").glob("*.jsonl"):
        for line in shard.read_text(encoding="utf-8").splitlines():
            if src and src in line and folder in line:
                picture = json.loads(line)
                if (picture.get("type") == "live" and picture.get("sha") == src
                        and (picture.get("rel") or "").startswith(folder)):
                    return None
    return f"source_sha {src[:12]!r} is not a ledger picture of RM_{n}"


def main() -> int:
    bad: list[str] = []
    d = thing(MOD / "Defs/ThingDefs_Races/RM_WeepingStonesNatives.xml", "RM_Vellak")
    text = d.findtext("description") or ""
    for want in ("furred snake", "pack animals"):
        if want not in text:
            bad.append(f"RM_Vellak description lacks {want!r}")
    if "Camel" in text or "RM_ tier" in text:
        bad.append("RM_Vellak description keeps the pre-art text")

    fur = thing(MOD / "Defs/ThingDefs_Items/RM_HulduFur.xml", "RM_Leather_Huldu").find("graphicData")
    tex = fur.findtext("texPath") if fur is not None else None
    if tex != "Things/Item/Resource/RM_LeatherHuldu":
        bad.append(f"RM_Leather_Huldu texPath is {tex!r}")
    elif not (MOD / "Textures" / f"{tex}.png").is_file():
        bad.append("RM_Leather_Huldu icon PNG missing")
    # LeatherBase is Graphic_StackCount, which would read texPath as a folder.
    if fur is None or fur.findtext("graphicClass") != "Graphic_Single":
        bad.append("RM_Leather_Huldu must override graphicClass to Graphic_Single")

    ledger = installs()
    for n, old in OLD.items():
        png = MOD / f"Textures/Things/Item/Fish/RM_{n}Catch.png"
        cur = lineage(ledger, sha(png))
        if cur.startswith(old) or sha(png).startswith(old):
            bad.append(f"RM_{n}Catch is still the old gapall picture")
        if cur not in ledger:
            bad.append(f"RM_{n}Catch {cur[:12]} has no ledger event naming {ITEM}")
        elif why := source_of(ledger, cur, n):
            bad.append(f"RM_{n}Catch {cur[:12]} source record: {why}")
    if (MOD / "Textures/Things/Item/Fish/RM_IvvolCatch_east.png").exists():
        bad.append("stray RM_IvvolCatch_east.png: the catch is Graphic_Single, the game never reads it")
    bad += murrin_catch_redraw(sha(MOD / "Textures/Things/Item/RM_MurrinCatch.png"))

    for b in bad:
        print("FAIL", b)
    print("ok" if not bad else f"{len(bad)} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
