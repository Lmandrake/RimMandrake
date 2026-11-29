#!/usr/bin/env python3
"""Apply the drafted long-play rulings (long_play_rulings_draft.json) to the bars' files.

One-shot tool of item RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED. The Conductor runs it after he signs the
draft. A cut of a bar's words is a looser bar, so only the Conductor applies it.

  apply_long_play_rulings.py <Mod>... | all          dry run: says what each ruling would change, writes nothing
  apply_long_play_rulings.py --apply <Mod>... | all  writes the files

Each replacement is an exact text replacement in the raw file, so the file's own format (indent, escapes) stays.
A replacement applies only when its old text stands exactly once in the file and inside the named bar's field.
A replacement whose new text already stands in the field is `already applied` and is skipped.

Exit 0: every named ruling applies (or is already applied). Exit 1: a ruling does not apply (each is named; with
--apply no file of that mod is written). Exit 2: could not look (a file is missing or unreadable).
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DRAFT = HERE / "long_play_rulings_draft.json"


def encodings(text):
    """The forms the text can take inside a JSON string: raw UTF-8 and \\u-escaped."""
    a = json.dumps(text, ensure_ascii=False)[1:-1]
    b = json.dumps(text, ensure_ascii=True)[1:-1]
    return [a] if a == b else [a, b]


def field_of(data, where, bar_id, field):
    rows = data.get(where) if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return None
    row = next((r for r in rows if isinstance(r, dict) and r.get("id") == bar_id), None)
    return None if row is None else row.get(field)


def plan_file(raw, rulings):
    """(new raw text or None, lines, faults) for every ruling of one file, applied in order on its raw text."""
    lines, faults = [], []
    for ruling in rulings:
        data = json.loads(raw)
        for rep in ruling["replace"]:
            tag = f"{ruling['mod']} {ruling['id']}.{rep['field']}"
            now = field_of(data, ruling["where"], ruling["id"], rep["field"])
            if not isinstance(now, str):
                faults.append(f"{tag}: the bar or its field is gone (deleted or renamed?)")
                continue
            if rep["old"] not in now:
                if rep["new"] in now:
                    lines.append(f"{tag}: already applied")
                else:
                    faults.append(f"{tag}: the old words are not in the field now: {rep['old'][:70]!r}")
                continue
            hits = [enc for enc in encodings(rep["old"]) if raw.count(enc) == 1]
            if len(hits) != 1:
                n = max(raw.count(e) for e in encodings(rep["old"]))
                faults.append(f"{tag}: the old words stand {n} times in the file, not once")
                continue
            escaped = hits[0] != json.dumps(rep["old"], ensure_ascii=False)[1:-1]
            raw = raw.replace(hits[0], json.dumps(rep["new"], ensure_ascii=escaped)[1:-1], 1)
            data = json.loads(raw)
            got = field_of(data, ruling["where"], ruling["id"], rep["field"])
            if not isinstance(got, str) or rep["new"] not in got:
                faults.append(f"{tag}: after the replacement the field does not hold the new words")
                continue
            lines.append(f"{tag}: cut {rep['old'][:60]!r} -> {rep['new'][:60]!r}")
    return (None if faults else raw), lines, faults


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mods", nargs="+", help="mod names as in the draft, or all")
    ap.add_argument("--apply", action="store_true", help="write the files (default: dry run)")
    ap.add_argument("--root", default=str(HERE.parents[2]), help="repo root (default: this clone)")
    ap.add_argument("--draft", default=str(DRAFT))
    a = ap.parse_args(argv)
    root = Path(a.root)
    try:
        rulings = json.loads(Path(a.draft).read_text(encoding="utf-8"))["rulings"]
    except (OSError, ValueError, KeyError) as e:
        print(f"COULD NOT LOOK: {a.draft}: {e}")
        return 2
    known = sorted({r["mod"] for r in rulings})
    want = known if a.mods == ["all"] else a.mods
    unknown = [m for m in want if m not in known]
    if unknown:
        print(f"FAIL: no ruling for {', '.join(unknown)} (known: {', '.join(known)})")
        return 1
    bad = False
    for mod in want:
        # one file can hold several rulings of one mod: apply them in order on the same text
        mine = [r for r in rulings if r["mod"] == mod]
        writes, mod_faults = {}, []
        for rel in dict.fromkeys(r["file"] for r in mine):
            try:
                raw = (root / rel).read_text(encoding="utf-8")
                json.loads(raw)
            except (OSError, ValueError) as e:
                print(f"COULD NOT LOOK: {rel}: {e}")
                return 2
            new_raw, lines, faults = plan_file(raw, [r for r in mine if r["file"] == rel])
            for ln in lines:
                print("  " + ln)
            mod_faults += faults
            if new_raw is not None and new_raw != raw:
                writes[rel] = new_raw
        if mod_faults:
            bad = True
            print(f"FAIL {mod}: nothing written for this mod")
            for f in mod_faults:
                print("  " + f)
            continue
        if a.apply:
            for rel, text in writes.items():
                p = root / rel
                tmp = p.with_suffix(p.suffix + ".tmp")
                tmp.write_text(text, encoding="utf-8")
                tmp.replace(p)
            print(f"APPLIED {mod}: {', '.join(writes) or 'nothing to write'}")
        else:
            print(f"WOULD APPLY {mod}: {', '.join(writes) or 'nothing to write'} (dry run; --apply writes)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
