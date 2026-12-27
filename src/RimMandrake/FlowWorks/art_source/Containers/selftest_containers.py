"""The containers' pictures keep their promises: `python3 selftest_containers.py`. Exit 1 names every fault."""
import sys
import numpy as np
from PIL import Image
from cut import HERE, LOOKS, OUT, PAIRS, STATES


def load(pair, look, state, root=HERE / "pictures"):
    size, material = pair.split("_")
    p = root / look / f"RM_{size.title()}_{material.title()}_{state}.png"
    return (np.asarray(Image.open(p).convert("RGBA")).astype(float) / 255,
            np.asarray(Image.open(p.with_name(p.stem + "_m.png")).convert("RGB")).astype(float) / 255)


def faults(pair, look, got):
    """Every broken promise of one container in one look; `got` is {state: (picture, mask)}."""
    size, material = pair.split("_")
    out = []
    say = lambda m: out.append(f"{look} {pair}: {m}")
    share = {}
    for st, (c, m) in got.items():
        a = c[..., 3]
        solid = a > 0.5
        if c.shape[:2] != (OUT, OUT) or m.shape[:2] != (OUT, OUT):
            say(f"{st} is not {OUT} px"); continue
        if max(a[0].max(), a[-1].max(), a[:, 0].max(), a[:, -1].max()) > 0:
            say(f"{st} touches the edge of its canvas")
        if (m[..., 0] + m[..., 1]).max() > 1.02:
            say(f"{st} mask has red and green over each other")
        share[st] = ((m[..., 0] > 0.5) & solid).sum() / solid.sum()
        if st == "Empty" and (m[..., 1][solid] > 0.2).mean() < 0.2:      # Full glass is mostly liquid
            say(f"{st} takes the material's colour on under a fifth of its body")
    if "Full" in share:
        if material in ("metal", "leather") and size == "bottle":
            if share["Full"] > 0:
                say("a flask with no window shows a liquid")
        elif share["Full"] < 0.02:
            say("Full shows no liquid")
    if share.get("Empty", 0) > 0:
        say("Empty shows a liquid or dirt")
    if "Dirty" in share:
        if not 0.004 < share["Dirty"] < 0.13:
            say(f"dirt covers {share['Dirty']:.1%}: it is absent or reads as a level")
        if share.get("Full", 0):
            level = got["Full"][1][..., 0] > 0.5
            if (got["Dirty"][1][..., 0] > 0.5)[level].mean() > 0.60:
                say("the dirt covers most of where the liquid stands")
        if "Empty" in share:
            e, _ = got["Empty"]
            d, dm = got["Dirty"]
            clean = dm[..., 0] < 0.002
            if np.abs(e - d)[clean].max() > 0.02:
                say("Dirty differs from Empty where there is no dirt")
    return out


def main():
    bad, ok = [], {}
    for pair in PAIRS:
        for look in LOOKS:
            got = {s: load(pair, look, s) for s in STATES}
            ok[pair, look] = got
            bad += faults(pair, look, got)
    print(f"{len(PAIRS) * len(LOOKS)} containers read, {len(bad)} faults", *bad, sep="\n")
    # the checker itself: each planted fault must go red
    g = ok["bottle_metal", "Modern"]
    full = ok["bottle_glass", "Modern"]
    plant = {"a flask with no window shows a liquid": ("bottle_metal", {**g, "Full": full["Full"]}),
             "reads as a level": ("bottle_glass", {**full, "Dirty": full["Full"]}),
             "Full shows no liquid": ("bottle_glass", {**full, "Full": full["Empty"]}),
             "Empty shows a liquid or dirt": ("bottle_glass", {**full, "Empty": full["Full"]}),
             "takes the material's colour": ("bottle_metal", {**g, "Empty": (g["Empty"][0], 0 * g["Empty"][1])}),
             "Dirty differs from Empty": ("bottle_glass", {**full, "Empty": g["Empty"]})}
    for word, (pair, got) in plant.items():
        if not any(word in f for f in faults(pair, "planted", got)):
            bad.append(word); print("CHECKER BLIND:", word)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
