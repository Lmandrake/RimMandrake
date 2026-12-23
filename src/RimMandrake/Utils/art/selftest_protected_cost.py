#!/usr/bin/env python3
"""artledger.Index.protected: the same answer as always (a keep protects, a release of that picture ends it), and a picture
that nobody kept is answered without reading the rulings list. A sheet asks this for every picture in the store; reading
all rulings each time took most of a four-minute sheet build."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artledger as L  # noqa: E402

fails = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


class Counted(list):
    reads = 0

    def __iter__(self):
        Counted.reads += 1
        return super().__iter__()


trust = next(iter(L.TRUST_PROTECTS))
keep = lambda i, sha: {"id": i, "verdict": "keep", "by": "owner", "trust": trust, "target": {"shas": [sha]}}      # noqa: E731
k1, k2, k3 = keep("k1", "a"), keep("k2", "b"), keep("k3", "c")
rel_one = {"id": "r1", "releases": "k2", "target": {"sha": "b"}}         # releases picture b only
rel_other = {"id": "r2", "releases": "k1", "target": {"sha": "zzz"}}     # names another picture: k1 still protects a
rel_all = {"id": "r3", "releases": "k3", "target": {}}
idx = L.Index.__new__(L.Index)
idx.rulings = Counted([k1, k2, k3, rel_one, rel_other, rel_all])
idx.rulings_by_sha = {"a": [k1], "b": [k2], "c": [k3], "d": [dict(k1, by="agent")]}
check([k["id"] for k in idx.protected("a")] == ["k1"], "a keep protects; a release that names another picture does not end it")
check(idx.protected("b") == [] and idx.protected("c") == [], "a release of this picture, or of the whole keep, ends it")
Counted.reads = 0
check(idx.protected("nobody") == [] and idx.protected("d") == [], "a picture without an owner keep is not protected")
check(Counted.reads == 0, f"answered without reading the rulings list (read {Counted.reads} times)")
print("ALL PASS" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
