import json, sys, collections
from pathlib import Path
REPO = Path.cwd()
sys.path.insert(0, str(REPO / "src/RimMandrake/Utils/art")); sys.path.insert(0, str(REPO / "src/RimMandrake/Utils"))
import artledger as L
idx = L.cached_index()
d = json.load(open(sys.argv[1]))
out = []
for r in d:
    keys = [f["key"] for f in r["flags"]]
    if keys != ["nsw"]:
        continue
    for f, x in r["fixes"].items():
        src = r["files"][f]
        sha = L.sha256_file(Path(src))
        try:
            mod, rel = L.locate(src)
            live = idx.live.get((L.canonical_mod(mod), L.canonical_rel(rel)), {}).get("sha")
        except Exception as e:
            mod = rel = live = None
        kept = bool(idx.protected(sha))
        out.append(dict(def_=r["def"], mod=r["mod"], texPath=r["texPath"], facing=f, action=x["action"],
                        scale=x.get("scale"), nsw=r["ratios"]["nsw"], plan=r["plan"], kept=kept,
                        live_matches_ledger=(live == sha), file=src, sha=sha, why=x.get("why", ""),
                        other_fixes=[k for k in r["fixes"] if k != f]))
json.dump(out, open(sys.argv[2], "w"), indent=1)
c = collections.Counter((o["action"], o["kept"]) for o in out)
print(len(out), "facing rows over", len({o['texPath'] for o in out}), "pictures;", dict(c))
print("ledger mismatch:", sum(not o["live_matches_ledger"] for o in out))
print("by mod:", collections.Counter(o["mod"] for o in out).most_common())
