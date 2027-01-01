#!/usr/bin/env python3
"""fit.py: which number of a picture says best whether an item was seen.

    python3 src/RimMandrake/Utils/item_size/fit.py <folder of shoot.py, scored by judge.py>

For each shown item it takes the same place with the item and without it (the empty scene of the same ground and light): the difference
of the two pictures IS the item on the screen. Each candidate number gets one score, the AUC: how often a seen item has the higher number
than a missed one (0.5 is no better than a coin). Then a logistic curve on the log of each number, and where it says 90 of 100 are seen.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from seen_number import lab, numbers_of  # noqa: E402


def auc(x, y):
    order = np.argsort(x, kind="mergesort")
    r = np.empty(len(x))
    xs = np.asarray(x)[order]
    r[order] = [(np.searchsorted(xs, v, "left") + np.searchsorted(xs, v, "right") + 1) / 2 for v in xs]
    n1 = y.sum()
    return (r[y].sum() - n1 * (n1 + 1) / 2) / max(1, n1 * (len(y) - n1))


def logistic(x, y):
    """-> (a, b) of P = 1 / (1 + exp(-(a + b x))), a small ridge keeps a clean split finite."""
    X = np.c_[np.ones(len(x)), x]
    w = np.zeros(2)
    for _ in range(60):
        p = 1 / (1 + np.exp(-X @ w))
        H = X.T @ (X * (p * (1 - p))[:, None]) + np.diag([1e-3, 1e-2])
        w += np.linalg.solve(H, X.T @ (y - p) - np.array([1e-3, 1e-2]) * w)
    return w


def measured(folder):
    man = {r["file"]: r for r in json.loads((folder / "manifest.json").read_text())}
    pics = {}

    def pic(f):
        if f not in pics:
            pics[f] = lab(np.asarray(Image.open(folder / f).convert("RGB"), float))
        return pics[f]
    out = {}
    for f, r in man.items():
        if not r["items"]:
            continue
        a, b = pic(f), pic(f.rsplit("_", 2)[0] + "_7_%d.png" % r["ppc"])
        for i in r["items"]:
            n = int(np.ceil(max(i["px"], 3) / 2 + 2))
            u, v = round(i["u"]), round(i["v"])
            box = np.s_[max(0, v - n):v + n + 1, max(0, u - n):u + n + 1]
            m = round(1.5 * r["ppc"])
            round_it = np.s_[max(0, v - m):v + m + 1, max(0, u - m):u + m + 1]
            out[f, i["item"]] = numbers_of(a[box], b[box], b[round_it])
        pics.pop(f)
    return out


def main(folder):
    shown = json.loads((folder / "scored.json").read_text())
    num = measured(folder)
    y = np.array([s["seen"] for s in shown])
    t = np.array([s["told"] for s in shown])
    print("%d shown, %d seen, %d told" % (len(y), y.sum(), t.sum()))
    names = list(next(iter(num.values())))
    cols = {k: np.array([max(num[s["file"], s["item"]][k], 1e-3) for s in shown]) for k in names}
    cols["pixels long"] = np.array([s["px"] for s in shown])
    for k, x in sorted(cols.items(), key=lambda kv: -auc(kv[1], y)):
        a, b = logistic(np.log(x), y)
        at = [np.exp((np.log(p / (1 - p)) - a) / b) for p in (.5, .9)]
        print("%-28s AUC seen %.3f told %.3f | half are seen at %8.1f, 9 of 10 at %8.1f" % (k, auc(x, y), auc(x, t), *at))
    return shown, cols, y, t


if __name__ == "__main__":
    main(Path(sys.argv[1]))
