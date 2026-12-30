#!/usr/bin/env python3
"""Regression tests for world-map-settlements method scripts (page.py, pics.py, ways.py).

Run: python3 design/specs/2026-12-30-world-map-settlements/method/selftest_settlement_methods.py
"""
import json
import math
import os
import subprocess
import sys
import tempfile

try:
    import cv2  # noqa: F401
    import numpy as np
    from PIL import Image
except ModuleNotFoundError:
    venv_py = os.path.expanduser("~/.cache/wlook-venv/bin/python")
    if os.path.isfile(venv_py) and os.path.abspath(sys.executable) != os.path.abspath(venv_py):
        os.execv(venv_py, [venv_py] + sys.argv)
    raise

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE_PY = os.path.join(HERE, "page.py")
PICS_PY = os.path.join(HERE, "pics.py")

FACTIONS = (
    "Hutts", "Junkers", "Tusken", "Moot", "Empire", "Hive",
    "Homestead", "Blackstar", "Wildsteam", "Deepwater", "Helix", "FreeDroids",
)
CROP_VIEWS = ("c_tusken", "c_hutt", "c_moot", "c_empire", "c_hive")

RESULTS = []


def check(name, fn):
    try:
        ok, detail = fn()
    except Exception as e:
        ok, detail = False, f"{type(e).__name__}: {e}"
    RESULTS.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


def _make_page_workspace(root, m_day_ways):
    work = os.path.join(root, "work")
    img_dir = os.path.join(root, "img")
    method_dir = os.path.join(root, "method")
    os.makedirs(work, exist_ok=True)
    os.makedirs(img_dir, exist_ok=True)
    os.makedirs(method_dir, exist_ok=True)
    for d in ("towns", "ground", "seals"):
        ddir = os.path.join(root, "assets", d)
        os.makedirs(ddir, exist_ok=True)
        for k in FACTIONS:
            Image.new("RGBA", (8, 8), (120, 100, 80, 255)).save(os.path.join(ddir, f"{k}.png"))
    for n in m_day_ways:
        Image.new("RGB", (600, 600), (30 * n, 40, 50)).save(os.path.join(img_dir, f"m_day_{n}.jpg"))
    with open(os.path.join(method_dir, "views.json"), "w", encoding="utf-8") as fh:
        json.dump({"m_day": [0, 235]}, fh)
    with open(os.path.join(method_dir, "places.py"), "w", encoding="utf-8") as fh:
        fh.write(
            "def on(centre, alt, size=(2494, 1658)):\n"
            "    return [\n"
            "        ('Moot', 'The Ore Moot', (280.0, 290.0), 40.0, 30.0),\n"
            "        ('Homestead', 'Bitterleaf', (320.0, 300.0), 40.0, 30.0),\n"
            "        ('Junkers', 'The Claim Jump', (290.0, 270.0), 40.0, 30.0),\n"
            "    ]\n"
        )
    return work, img_dir, os.path.join(root, "look.html")


def t_page_fresh_includes_all_ways():
    with tempfile.TemporaryDirectory() as tmp:
        work, img_dir, html_path = _make_page_workspace(tmp, range(7))
        r = subprocess.run([sys.executable, PAGE_PY], cwd=work, capture_output=True, text=True)
        if r.returncode != 0:
            return False, f"rc={r.returncode} stderr={r.stderr.strip()}"
        all_ways = os.path.join(img_dir, "all_ways.jpg")
        if not os.path.exists(all_ways):
            return False, "all_ways.jpg was not created"
        html = open(html_path, encoding="utf-8").read()
        has_fig = 'src="img/all_ways.jpg"' in html
        return has_fig, f"all_ways.jpg exists, referenced in look.html={has_fig}"


def t_page_partial_ways_no_crash():
    with tempfile.TemporaryDirectory() as tmp:
        work, img_dir, html_path = _make_page_workspace(tmp, (0, 6))
        r = subprocess.run([sys.executable, PAGE_PY], cwd=work, capture_output=True, text=True)
        if r.returncode != 0:
            return False, f"rc={r.returncode} stderr={r.stderr.strip()}"
        ok = os.path.exists(html_path) and not os.path.exists(os.path.join(img_dir, "all_ways.jpg"))
        return ok, f"rc=0 html_exists={os.path.exists(html_path)}"


def _make_pics_workspace(root):
    work = os.path.join(root, "work")
    img_dir = os.path.join(root, "img")
    live_dir = os.path.join(root, "live")
    method_dir = os.path.join(root, "method")
    for d in (work, img_dir, live_dir, method_dir):
        os.makedirs(d, exist_ok=True)
    views = {v: [i, 128] for i, v in enumerate(CROP_VIEWS)}
    with open(os.path.join(method_dir, "views.json"), "w", encoding="utf-8") as fh:
        json.dump(views, fh)
    clean = np.zeros((700, 900, 3), np.uint8)
    today = np.full((700, 900, 3), 240, np.uint8)
    for v in CROP_VIEWS:
        cv2.imwrite(os.path.join(live_dir, f"{v}_clean.png"), clean)
        cv2.imwrite(os.path.join(live_dir, f"{v}_today.png"), today)
    label_log = os.path.join(root, "label_calls.log")
    with open(os.path.join(method_dir, "ways.py"), "w", encoding="utf-8") as fh:
        fh.write(
            "import cv2, numpy as np\n"
            f"LOG = {label_log!r}\n"
            "def way(img, n, places, h, hover=None):\n"
            "    if n == 0:\n"
            "        return img.copy()\n"
            "    return np.full_like(img, min(255, n * 20))\n"
            "def label(img, text, xy, px, col):\n"
            "    with open(LOG, 'a', encoding='utf-8') as f:\n"
            "        f.write(text + '\\n')\n"
        )
    with open(os.path.join(method_dir, "places.py"), "w", encoding="utf-8") as fh:
        fh.write(
            "NAMES = [\n"
            "    'The Long Camp', \"Gorga the Immense's Palace\", 'The Claim Jump',\n"
            "    'The Ore Moot', 'Ashgarrison', 'The Unfinished Work',\n"
            "]\n"
            "def on(centre, alt, size=(900, 700)):\n"
            "    return [('Moot', nm, (450.0, 350.0), 40.0, 30.0) for nm in NAMES]\n"
        )
    return work, img_dir, label_log


def t_pics_view_subset_no_crash():
    with tempfile.TemporaryDirectory() as tmp:
        work, img_dir, _ = _make_pics_workspace(tmp)
        r = subprocess.run([sys.executable, PICS_PY, "6", "c_moot"], cwd=work, capture_output=True, text=True)
        if r.returncode != 0:
            return False, f"rc={r.returncode} stderr={r.stderr.strip()}"
        ok = (
            os.path.exists(os.path.join(img_dir, "c_moot_6.jpg"))
            and os.path.exists(os.path.join(img_dir, "c_moot_0.jpg"))
            and not os.path.exists(os.path.join(img_dir, "six_6.jpg"))
        )
        return ok, f"rc=0 c_moot_6={os.path.exists(os.path.join(img_dir, 'c_moot_6.jpg'))}"


def t_pics_way_zero_preserves_today_and_single_strip():
    with tempfile.TemporaryDirectory() as tmp:
        work, img_dir, label_log = _make_pics_workspace(tmp)
        r = subprocess.run([sys.executable, PICS_PY, "0"], cwd=work, capture_output=True, text=True)
        if r.returncode != 0:
            return False, f"rc={r.returncode} stderr={r.stderr.strip()}"
        im0 = cv2.imread(os.path.join(img_dir, "c_moot_0.jpg"))
        if im0 is None:
            return False, "c_moot_0.jpg missing"
        mean0 = float(im0.mean())
        six0 = os.path.exists(os.path.join(img_dir, "six_0.jpg"))
        calls = len(open(label_log, encoding="utf-8").read().splitlines()) if os.path.exists(label_log) else 0
        ok = mean0 > 200.0 and six0 and calls == 6
        return ok, f"mean0={mean0:.1f} six_0={six0} label_calls={calls} (want 6 for 1 strip)"


def t_ways_globe_spread_stays_inside_disc():
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import ways as W

    H, Ww = 1658, 2494
    cx, cy = Ww / 2.0, H / 2.0
    r_planet = H / 2.0 / math.tan(math.radians(10.0)) * math.tan(math.asin(100.0 / 620.0))
    r_max = r_planet - 40.0
    places = [
        ("Hutts", "RimOuter", (cx + r_max, cy), 40.0, 30.0),
        ("Junkers", "RimInner", (cx + r_max - 10.0, cy), 40.0, 30.0),
        ("Moot", "RimSide", (cx + r_max - 5.0, cy + 12.0), 40.0, 30.0),
    ]
    painted = []
    orig_seal = W.seal
    try:
        W.seal = lambda img, k, xy, s, op=1.0: painted.append((k, xy))
        W.way(np.zeros((H, Ww, 3), np.uint8), 4, places, "globe")
    finally:
        W.seal = orig_seal
    if len(painted) != len(places):
        return False, f"expected {len(places)} seals, got {len(painted)}"
    radii = [math.hypot(xy[0] - cx, xy[1] - cy) for _, xy in painted]
    dists = [
        math.hypot(painted[i][1][0] - painted[j][1][0], painted[i][1][1] - painted[j][1][1])
        for i in range(len(painted))
        for j in range(i)
    ]
    max_r = max(radii)
    min_d = min(dists)
    ok = max_r <= r_max + 1e-3 and min_d >= 78.0 - 1.0
    return ok, f"max_r={max_r:.2f} (limit {r_max:.2f}), min_dist={min_d:.2f} (want >=77.0)"


def main():
    check("page_fresh_includes_all_ways", t_page_fresh_includes_all_ways)
    check("page_partial_ways_no_crash", t_page_partial_ways_no_crash)
    check("pics_view_subset_no_crash", t_pics_view_subset_no_crash)
    check("pics_way_zero_preserves_today_and_single_strip", t_pics_way_zero_preserves_today_and_single_strip)
    check("ways_globe_spread_stays_inside_disc", t_ways_globe_spread_stays_inside_disc)
    passed = sum(RESULTS)
    total = len(RESULTS)
    print(f"RESULT: {'GREEN' if passed == total else 'RED'} ({passed}/{total})")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
