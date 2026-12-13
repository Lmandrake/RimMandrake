"""Shipped player text never promises cut content or multiplayer (bars bark_wardens_removed, farmer_camps_removed, cuts).

The live floor_payload reading applies validation._payload_offences to the loaded defs' descriptions; this reads the same
texts from the mod's own files, so a stale promise is caught before a game load (two were missed offline until the
Stage 6 range preparation read them on Steve1, 2026-12-13: About.xml and RM_SweetlineWool promised bark-wardens).
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "Utils")]
import validation as V


def shipped_texts(root=HERE):
    """-> {where: text} of every player-facing description and label in Defs/ and About.xml, comments stripped."""
    out = {"About.xml": V._about_text()}
    for folder, _dirs, files in os.walk(os.path.join(root, "Defs")):
        for name in sorted(files):
            if not name.endswith(".xml"):
                continue
            path = os.path.join(folder, name)
            with open(path, encoding="utf-8") as fh:
                text = re.sub(r"<!--.*?-->", "", fh.read(), flags=re.S)
            for i, (tag, body) in enumerate(re.findall(r"<(description|label|labelNoun|reportString)>(.*?)</\1>", text, re.S)):
                out["%s#%s%d" % (os.path.relpath(path, root), tag, i)] = body
    return out


def offences(texts):
    return ["%s promises %r" % (where, hit.group(0)) for where, txt in sorted(texts.items())
            for hit in [V.MULTIPLAYER_TEXT.search(txt or "") or V.CUT_WORDS.search(txt or "")] if hit]


def main():
    # The checker must see a planted promise before its silence on the real files means anything.
    planted = offences({"About.xml": "Also the bark-wardens sleep on every tree."})
    if not planted:
        print("shipped text cuts: checker blind to a planted promise; worst=1 limit=0")
        return 1
    texts = shipped_texts()
    bad = offences(texts)
    for line in bad:
        print("  " + line)
    print("shipped text cuts worst=%d promises; limit=0; texts=%d" % (len(bad), len(texts)))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
