"""ruins.py: the small looted structures of the Rust Cathedral from orbit.
../assets/city_small/*.webp (the drawings) -> $WLOOK/ship/Orbit/Ruins.png, RuinsMount.png, RuinsAvenue.png -> the mod's Orbit/*.dds. WLOOK and TEXCONV as in pack.py.

  python3 ruins.py            makes the three pictures of the mod from the drawings
  python3 ruins.py words      the words of the looted mount

Ruins.png        whole.webp on the left half and ruined.webp on the right, 4 x 4 cells each. Water and pale sludge of the whole ones are dulled, and no light on any of them is bright: nothing there shines.
RuinsMount.png   mount_looted.webp, cut out with the outline of hub.webp (the drawing it was made from: codex_image.py edit --image hub.webp on brown --prompt "$(python3 ruins.py words)").
                 The user, 2026-12-31: "The place must look like it is thoroughly looted already [...] And it must remain looking like that." So it has no gold.
RuinsAvenue.png  avenue.webp, one piece of avenue, faded out at its ends."""
import os
import sys

WORDS = """Image 1 is a ruin on a planet map, seen from orbit: an eight-sided stepped mount with a ring of ten halls round it. Give back the same picture, same size, same places, same camera exactly overhead, same strong low sun from the exact LEFT with dark shadows to the right, same painterly satellite style, but the place has been LOOTED BARE thousands of years ago. Nobody would think that one thing of value is left in it.
THE MOUNT: no gold at all, nothing that shines. Its fine plating has been torn off and carried away long ago. What is left is the dull bare frame underneath: dead old bronze, grey-brown and matt (about colour 128,104,80), stained with long streaks and blotches of red-brown rust (about 112,62,42). On each terrace large plates are missing, and the gaps show a dark ribbed frame; the edges of the terraces are chipped and uneven; one corner at the lower right has slumped; red rust dust has drifted over the lower left terraces. The top terrace is stripped too, and the black opening in the middle is an empty broken hole. It keeps its five broad terraces and its eight sides, so it is still read at once as a great stepped mount, only a little paler than the land round it.
THE TEN HALLS stand open and empty: their black roofs have been cut open or have fallen in on most of them, and inside is only dark dust and bare ribs; their rims are dull brown, pitted, broken in places, with no bright metal.
The ground between them is red-brown rust dust with a few thin scattered scraps.
No light, no glow, no glint, no bright metal, no yellow anywhere. Dry, dead, silent, worthless. Outside the ragged outline of the ruin keep the flat plain brown background exactly as it is. No text."""
HERE = os.path.dirname(os.path.abspath(__file__))
DRAWN = os.path.join(HERE, "..", "assets", "city_small")
MOUNT_LIGHT = 1.45                         # the mount itself against its drawing: a little paler than the land, so that the eye finds the middle


def read(name):
    import numpy as np
    from PIL import Image
    return np.asarray(Image.open(os.path.join(DRAWN, name)).convert("RGBA")).astype(np.float32) / 255


def soft(alpha, by):
    """The edge of a drawing, without the faint halo that the drawing tool leaves round it."""
    import numpy as np
    from scipy.ndimage import gaussian_filter
    return gaussian_filter(np.clip((alpha - 0.25) / 0.75, 0, 1), by)


def size(a, w, h):
    """Another size, light and edge together, and under the clear parts the colour of what lies beside them: no dark rim in the small copies."""
    import numpy as np
    from PIL import Image
    from scipy.ndimage import gaussian_filter
    al = a[..., 3]
    p = [np.asarray(Image.fromarray(x).resize((w, h), Image.LANCZOS)) for x in (a[..., 0] * al, a[..., 1] * al, a[..., 2] * al, al)]
    al = np.clip(p[3], 0, 1)
    near = [np.stack([gaussian_filter(x, s) for x in p], -1) for s in (2, 8, 30, 120)]
    o = np.zeros((h, w, 3), np.float32) + near[-1][..., :3] / np.maximum(near[-1][..., 3:], 1e-4)
    for n in near[-2::-1]:
        k = np.clip(n[..., 3:] * 20, 0, 1)
        o = o * (1 - k) + k * n[..., :3] / np.maximum(n[..., 3:], 1e-4)
    k = np.clip(al[..., None] * 4, 0, 1)
    o = o * (1 - k) + k * np.stack(p[:3], -1) / np.maximum(al[..., None], 1e-4)
    return np.dstack([np.clip(o, 0, 1), al])


def dull(c):
    """Still water and pale sludge of the whole structures, as the accepted stills have them: nearly black, and no white."""
    import numpy as np
    rgb = c[..., :3]
    blue = np.clip((rgb[..., 2] - rgb[..., 0] * 1.05) / 0.06, 0, 1)[..., None]
    rgb = rgb * (1 - 0.72 * blue) + 0.72 * blue * rgb.mean(-1, keepdims=True) * np.array([0.78, 0.86, 1.0]) * 0.72
    pale = np.clip((rgb.mean(-1, keepdims=True) - 0.58) / 0.15, 0, 1) * np.clip(1 - (rgb[..., :1] - rgb[..., 2:3]) / 0.22, 0, 1)
    return np.dstack([rgb * (1 - 0.42 * pale), c[..., 3]]).astype(np.float32)


def matt(a, knee, gold=0.75):
    """Nothing shines: light above the knee is bent down to a third, and the yellow of a gold tone goes toward grey-brown."""
    import numpy as np
    c = a[..., :3]
    y = c.mean(-1, keepdims=True)
    yellow = np.clip((c[..., :2].min(-1, keepdims=True) - c[..., 2:3]) / 0.15, 0, 1)
    c = y + (c - y) * (1 - (1 - gold) * yellow)
    c = c * np.where(y > knee, (knee + (y - knee) / 3) / np.maximum(y, 1e-3), 1)
    return np.dstack([np.clip(c, 0, 1), a[..., 3]]).astype(np.float32)


def crisp(a):
    """The game shows a picture of 512 on 40 to 160 points, which blurs it: a blurred structure looks fatter and paler than the accepted one. So its edges and gaps are drawn
    stronger here, at the widths that are left there, and its rim is trimmed and dark as if it stood in the ground."""
    import numpy as np
    from scipy.ndimage import gaussian_filter, grey_erosion
    c, on = a[..., :3], a[..., 3:]
    for wide, much in ((5, 0.25), (14, 0.30)):
        under = np.dstack([gaussian_filter(c[..., i] * on[..., 0], wide) for i in range(3)]) / np.maximum(gaussian_filter(on[..., 0], wide), 0.02)[..., None]
        c = c + much * (c - under) * on
    inner = gaussian_filter(grey_erosion(on[..., 0], (13, 13)), 5)[..., None]
    edge = gaussian_filter(grey_erosion(on[..., 0], (9, 9)), 1.5)
    return np.dstack([np.clip(c * (0.7 + 0.3 * np.clip(inner * 1.4, 0, 1)), 0, 1), edge]).astype(np.float32)


def ruins():
    import numpy as np
    from scipy.ndimage import grey_erosion
    out = np.zeros((2048, 4096, 4), np.float32)
    for half, name in enumerate(("whole.webp", "ruined.webp")):
        a = read(name)
        n = a.shape[0] / 4
        for i in range(16):
            x, y = int(i % 4 * n), int(i // 4 * n)
            c = a[y:y + 313, x:x + 313].copy()
            c[..., 3] = soft(grey_erosion(c[..., 3], (3, 3)), 1.2)
            c[:2, :, 3] = c[-2:, :, 3] = c[:, :2, 3] = c[:, -2:, 3] = 0
            out[i // 4 * 512:i // 4 * 512 + 512, half * 2048 + i % 4 * 512:half * 2048 + i % 4 * 512 + 512] = matt(crisp(size(dull(c), 512, 512)), 0.42) if half == 0 else matt(crisp(size(c, 512, 512)), 0.44, 0.9)
    return out


def mount():
    import numpy as np
    a, was = read("mount_looted.webp"), read("hub.webp")
    a[..., 3] = soft(was[..., 3], 2)
    q = (np.arange(a.shape[0]) - a.shape[0] / 2) / a.shape[0]
    on = np.clip((0.27 - np.hypot(q[:, None], q[None])) / 0.03, 0, 1)[..., None]
    a[..., :3] = np.clip(a[..., :3] * (1 - on + on * MOUNT_LIGHT * np.array([0.98, 1.03, 0.90])), 0, 1)
    return matt(crisp(size(a, 1024, 1024)), 0.46)


def avenue():
    import numpy as np
    a = read("avenue.webp")
    h, w = a.shape[:2]
    along, over = np.minimum(np.arange(w), w - 1 - np.arange(w)) / 40, np.minimum(np.arange(h), h - 1 - np.arange(h)) / 5
    a[..., 3] = np.clip(along, 0, 1)[None] * np.clip(over, 0, 1)[:, None]
    return size(matt(a, 0.42), 512, 96)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="?", default="bake", choices=("bake", "words"), help="bake the three pictures, or print the words of the mount")
    if ap.parse_args().what == "words":
        print(WORDS)
        sys.exit()
    import numpy as np
    from PIL import Image
    import pack
    pack.TC, pack.W = os.environ["TEXCONV"], os.environ["WLOOK"]
    ship = os.path.join(pack.W, "ship", "Orbit")
    os.makedirs(ship, exist_ok=True)
    for name, made in (("Ruins", ruins()), ("RuinsMount", mount()), ("RuinsAvenue", avenue())):
        p = os.path.join(ship, name + ".png")
        Image.fromarray((made * 255 + 0.5).astype("uint8")).save(p)
        pack.run([p], "BC3_UNORM", pack.OUT + "Orbit")
        print(name, made.shape, os.path.getsize(pack.OUT + "Orbit/" + name + ".dds"), "bytes")
