"""Bundles: tokens and minutes against member count; member close times inside a run."""
import os, sys, json, collections, statistics as st, datetime
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
sys.path.insert(0, os.path.join(REPO, "src/RimMandrake/rimflow")); import model
A = json.load(open("all.json")); R = A["rows"]; B = A["bundles"]
iso = lambda s: datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
closes = collections.defaultdict(list)
for e in model.read():
    if e.get("event") in ("close", "drop", "supersede", "wait") and e.get("ts"): closes[e.get("id")].append((iso(e["ts"]), e["event"]))
runs = collections.defaultdict(list)
for r in R:
    if r["bundle"] and r["tokens"] and r["ended"]: runs[r["bundle"]].append(r)
pts = []
for b, rs in runs.items():
    if b not in B: continue
    n = len(B[b]["members"]); tok = sum(r["tokens"] for r in rs); mins = sum((r["ended"] - r["at"]) / 60 for r in rs)
    pts.append((n, tok, mins, len(rs), b, B[b]["home"]))
byn = collections.defaultdict(list)
for n, tok, mins, k, b, h in pts: byn[n].append((tok, mins, k))
print("members  bundles  median_tokens(M)  median_minutes  runs_per_bundle_mean")
for n in sorted(byn):
    v = byn[n]; print(n, len(v), round(st.median(t for t, _, _ in v) / 1e6, 2), round(st.median(m for _, m, _ in v)), round(st.mean(k for _, _, k in v), 2))
# least squares tokens = a + b*n over all bundles
xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
mx, my = st.mean(xs), st.mean(ys)
b1 = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs); a = my - b1 * mx
print("OLS over %d bundles: tokens = %.2fM + %.2fM x members" % (len(pts), a / 1e6, b1 / 1e6))
# Theil-Sen (robust)
sl = [(ys[j] - ys[i]) / (xs[j] - xs[i]) for i in range(len(xs)) for j in range(i + 1, len(xs)) if xs[j] != xs[i]]
bs = st.median(sl); a2 = st.median(y - bs * x for x, y in zip(xs, ys))
print("Theil-Sen: tokens = %.2fM + %.2fM x members" % (a2 / 1e6, bs / 1e6))
# member waits inside multi-member single-run bundles
print("\nmulti-member bundles: minutes from run start to each member's first close/drop/wait")
gaps = []
for n, tok, mins, k, b, h in sorted(pts, key=lambda p: -p[0]):
    if n < 2 or k != 1: continue
    r = runs[b][0]; t = []
    for mid, oc in B[b]["members"]:
        c = [ts for ts, ev in closes.get(mid, []) if r["at"] <= ts <= r["ended"] + 600]
        t.append(round((min(c) - r["at"]) / 60) if c else None)
    tt = sorted(x for x in t if x is not None)
    if len(tt) >= 2: gaps.append((tt[-1] - tt[0], mins))
    print(n, h[:34], "run", round(mins), "min; member done at", t, [oc for _, oc in B[b]["members"]])
if gaps: print("first-to-last member done spread: median", st.median(g for g, _ in gaps), "max", max(g for g, _ in gaps), "n", len(gaps))
