#!/usr/bin/env python3
"""Check the companion's declared tool names, arguments, and required arguments against the snapshot.

    python3 tool_snapshot_guard.py --staged [ROOT]
    python3 tool_snapshot_guard.py --pair CS_DIR SNAPSHOT

The commit check reads the index. It checks touched tools and removals when companion sources change,
and the whole snapshot when the snapshot itself changes. Other bridge providers are outside this check.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tool_schemas as T  # noqa: E402

CS_DIR = "src/RimMandrake/bridgetools/JawaBench.BridgeTools/"
SNAP = "src/RimMandrake/Utils/northstar_driver/tool_schemas.json"
FIX = ("python3 src/RimMandrake/Utils/northstar_driver/tool_schemas.py --supplement-only "
       "src/RimMandrake/bridgetools/JawaBench.BridgeTools && git add " + SNAP)


def drift(cs_texts, snapshot_tools, removed=()):
    declared = {name: (path, spec) for path, source in cs_texts.items() for name, spec in T.parse_csharp(source).items()}
    out = []
    for name, (path, spec) in declared.items():
        entry = snapshot_tools.get(name)
        if entry is None:
            out.append((name, "%s: missing snapshot entry" % path))
        elif any(sorted(entry.get(k, [])) != spec[k] for k in ("parameters", "required")):
            out.append((name, "%s: parameters or required arguments differ" % path))
    out.extend((name, "removed from the companion, still in snapshot")
               for name in (set(removed) - declared.keys()) & snapshot_tools.keys())
    return sorted(out)


def _git(root, *args):
    return subprocess.run(["git", "-C", root] + list(args), capture_output=True, check=True, timeout=60).stdout


def _cs_paths(names):
    return [n for n in names if n.startswith(CS_DIR) and n.endswith(".cs")]


def _source_at(root, rev, paths):
    texts = {}
    for path in paths:
        try:
            texts[path] = _git(root, "show", rev + ":" + path).decode("utf-8")
        except subprocess.CalledProcessError:
            # A path in a diff can be absent at one end (addition or deletion).
            continue
    return texts


def staged(root):
    names = _git(root, "diff", "--cached", "--name-only", "--no-renames", "-z").decode("utf-8").split("\0")
    cs = _cs_paths(names)
    if not cs and SNAP not in names:
        return []
    try:
        snap = json.loads(_git(root, "show", ":" + SNAP).decode("utf-8"))["tools"]
    except subprocess.CalledProcessError:
        snap = {}
    if SNAP in names:
        tracked = _git(root, "ls-files", "-z", "--", CS_DIR).decode("utf-8").split("\0")
        texts = _source_at(root, "", _cs_paths(tracked))
        removed = [n for n, v in snap.items() if T.companion_entry(n, v)]
    else:
        texts = _source_at(root, "", cs)
        before = _source_at(root, "HEAD", cs)
        removed = [n for src in before.values() for n in T.parse_csharp(src)]
    return drift(texts, snap, removed)


def pair(cs_dir, snapshot):
    texts = {}
    for fn in sorted(os.listdir(cs_dir)):
        if fn.endswith(".cs"):
            with open(os.path.join(cs_dir, fn), encoding="utf-8") as f:
                texts[fn] = f.read()
    snap = T.load(snapshot)["tools"]
    return drift(texts, snap, [n for n, v in snap.items() if T.companion_entry(n, v)])


def report(found):
    if not found:
        return 0
    print("pre-commit: REFUSED - %d companion tool schema difference(s):" % len(found),
          file=sys.stderr)
    for name, path in found[:20]:
        print("  %s  (%s)" % (name, path), file=sys.stderr)
    print("  Refresh the snapshot and stage it:\n    " + FIX,
          file=sys.stderr)
    return 1


def main(argv):
    if len(argv) >= 2 and argv[1] == "--staged":
        return report(staged(argv[2] if len(argv) > 2 else "."))
    if len(argv) == 4 and argv[1] == "--pair":
        return report(pair(argv[2], argv[3]))
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
