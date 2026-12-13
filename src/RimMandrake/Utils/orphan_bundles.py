#!/usr/bin/env python3
"""orphan_bundles.py — judge the orphan store's bundles against origin/main; delete the ones fully landed.

RIMMANDRAKE_PRUNE_ORPHAN_BUNDLES_FULLY_LANDED (2026-11-16): relentless.bundle_clone writes a bundle for every
returned clone that held anything (store/orphans/bundles/<stamp>-<ITEM>/), and nothing ever pruned them: 357 bundles,
7.7 GB. A bundle is LANDED when every piece of work in it is on origin/main in content:

    real.patch, index.patch   the tracked edits: reverse-apply cleanly to origin/main's tree (temp index, no clone touched)
    real_untracked.tar        each file: origin/main holds the same bytes at that path, or origin's .gitignore ignores it
    commits.bundle            each commit not on origin: its diff reverse-applies to origin/main's tree
    ignored.tar               ignored files: derived by definition, never work

    orphan_bundles.py judge [--json OUT]     one line per bundle: LANDED | UNLANDED <why> | UNJUDGED <why>
    orphan_bundles.py prune --apply          delete the LANDED ones; the rest are listed, never touched
"""
import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
STORE = os.environ.get("RM_ORPHAN_BUNDLES", "/home/mandrake/rm/runs/store/orphans/bundles")
DERIVED = ("ignored.tar", "HEAD", "diff.patch")    # diff.patch: real.patch plus pool noise (a hard link when equal)
CACHE_VERSION = 1


def git(*a, env=None, inp=None, check=False):
    cmd = ["git", "-C", REPO]
    if a and a[0] in ("log", "rev-list", "diff", "diff-tree"):
        cmd += ["-c", "core.deltaBaseCacheLimit=16m"]
    cmd += list(a)
    return subprocess.run(cmd, capture_output=True, text=inp is None or isinstance(inp, str),
                          input=inp, env=env, timeout=600)


def _default_cache_path(store: str) -> str | None:
    env_p = os.environ.get("RM_ORPHAN_CACHE")
    if env_p is not None:
        return env_p or None
    if os.path.realpath(store) == os.path.realpath(STORE):
        base = os.environ.get("XDG_STATE_HOME", os.path.expanduser("~/.local/state"))
        return os.path.join(base, "rm-scratch-reap", "orphan_judge_cache.json")
    return None


def _bundle_fp(d: str) -> list:
    out = []
    with os.scandir(d) as it:
        for e in it:
            st = e.stat(follow_symlinks=False)
            out.append([e.name, st.st_size, st.st_mtime_ns, stat.S_IFMT(st.st_mode)])
    out.sort()
    return out


class Origin:
    """origin/main's tree, read lazily once: path -> blob id, plus a temp index seeded from it for reverse-apply checks."""

    def __init__(self, ref="origin/main", path_hist=None):
        self.ref = ref
        self.tip = git("rev-parse", "-q", "--verify", ref + "^{commit}").stdout.strip()
        self._loaded = False
        self._blobs = {}
        self._modes = {}
        self._hist = {}
        self._persisted_hist = path_hist if isinstance(path_hist, dict) else None
        self._changed_cache: dict[str, set[str] | None] = {}
        self._tmp = None
        self._idx = None
        self._env = None

    def _ensure_loaded(self):
        if self._loaded:
            return
        out = git("ls-tree", "-r", "-z", self.ref).stdout
        blobs = {}
        modes = {}
        for rec in out.split("\0"):
            if "\t" in rec:
                meta, path = rec.split("\t", 1)
                mode, _, blob = meta.split()
                blobs[path] = blob
                modes[path] = mode
        self._blobs = blobs
        self._modes = modes
        self._tmp = tempfile.mkdtemp(prefix="orphan_judge.")
        self._idx = os.path.join(self._tmp, "index")
        self._env = dict(os.environ, GIT_INDEX_FILE=self._idx)
        git("read-tree", self.ref, env=self._env)
        self._loaded = True

    @property
    def blobs(self):
        self._ensure_loaded()
        return self._blobs

    @property
    def modes(self):
        self._ensure_loaded()
        return self._modes

    @property
    def env(self):
        self._ensure_loaded()
        return self._env

    def paths_changed_since(self, old_tip: str) -> set[str] | None:
        """All paths touched in (old_tip, self.tip], or None if old_tip is not an ancestor of self.tip."""
        if not old_tip or not self.tip:
            return None
        if old_tip == self.tip:
            return set()
        if old_tip not in self._changed_cache:
            anc = git("merge-base", "--is-ancestor", old_tip, self.tip)
            if anc.returncode != 0:
                self._changed_cache[old_tip] = None
            else:
                r = git("log", "--name-only", "--format=", f"{old_tip}..{self.tip}")
                if r.returncode != 0:
                    self._changed_cache[old_tip] = None
                else:
                    self._changed_cache[old_tip] = {ln for ln in r.stdout.splitlines() if ln}
        return self._changed_cache[old_tip]

    def _scan_history_range(self, rev_spec: str, paths: list[str]):
        for i in range(0, len(paths), 200):
            chunk = paths[i:i + 200]
            out = git("log", rev_spec, "--format=", "--raw", "--no-abbrev", "--no-renames", "--", *chunk).stdout
            for ln in out.splitlines():
                if not ln.startswith(":") or "\t" not in ln:
                    continue
                meta, path = ln.split("\t", 1)
                parts = meta.split()
                if len(parts) >= 4 and path in self._hist:
                    self._hist[path].add(parts[3])

    def history_batch(self, paths):
        """Populate self._hist[path] for all missing paths using incremental persisted history when available."""
        need = sorted({p for p in paths if p and p not in self._hist})
        if not need:
            return
        full_need: list[str] = []
        inc_groups: dict[str, list[str]] = {}
        for p in need:
            ent = self._persisted_hist.get(p) if self._persisted_hist is not None and self.tip else None
            if isinstance(ent, list) and len(ent) == 2 and isinstance(ent[0], str) and isinstance(ent[1], list):
                old_tip, old_blobs = ent[0], set(ent[1])
                if old_tip == self.tip:
                    self._hist[p] = old_blobs
                    continue
                changed = self.paths_changed_since(old_tip)
                if changed is not None:
                    self._hist[p] = old_blobs
                    if p in changed:
                        inc_groups.setdefault(old_tip, []).append(p)
                    else:
                        ent[0] = self.tip
                    continue
            self._hist[p] = set()
            full_need.append(p)
        for old_tip, inc_paths in inc_groups.items():
            self._scan_history_range(f"{old_tip}..{self.tip}", inc_paths)
            if self._persisted_hist is not None and self.tip:
                for p in inc_paths:
                    self._persisted_hist[p] = [self.tip, sorted(self._hist[p])]
        if full_need:
            self._scan_history_range(self.ref, full_need)
            if self._persisted_hist is not None and self.tip:
                for p in full_need:
                    self._persisted_hist[p] = [self.tip, sorted(self._hist[p])]

    def history(self, path):
        """-> every blob id origin's history ever held at path (the work landed, maybe edited later)."""
        if path not in self._hist:
            self.history_batch([path])
        return self._hist[path]

    def blob_landed(self, path, blob):
        """A deletion lands when origin no longer holds the path; content lands when origin ever held those bytes."""
        if set(blob) == {"0"}:
            return path not in self.blobs
        return self.blobs.get(path, "").startswith(blob) or any(b.startswith(blob) for b in self.history(path))

    def lines_landed(self, path, added):
        """Append-mostly files (ledger shards, docs edited by several clones) never held one writer's exact bytes: the
        edit landed when every non-blank line it added is in origin's current file."""
        want = [x.strip() for x in added if x.strip()]
        if not want or path not in self.blobs:
            return False
        have = set(x.strip() for x in git("cat-file", "-p", self.blobs[path], inp=None).stdout.splitlines())
        return all(x in have for x in want)

    def patch_files_landed(self, patch_path, reverse_ok):
        """-> paths whose patch post-image or changed mode is unverified."""
        files, cur = [], None
        with open(patch_path, "rb") as f:
            for raw in f:
                ln = raw.decode("utf-8", "replace").rstrip("\n")
                if ln.startswith("diff --git "):
                    cur = {"path": ln.split(" b/", 1)[-1], "new": None, "mode": None, "added": []}
                    files.append(cur)
                elif cur and ln.startswith("new mode "):
                    cur["mode"] = ln.split()[2]
                elif cur and ln.startswith("index ") and cur["new"] is None:
                    cur["new"] = ln.split()[1].split("..")[1]
                elif cur and ln.startswith("+") and not ln.startswith("+++"):
                    cur["added"].append(ln[1:])
        # Git can warn about a mode mismatch and still accept a reverse check.
        wrong_modes = [x["path"] for x in files
                       if x["mode"] and self.modes.get(x["path"]) != x["mode"]]
        if reverse_ok:
            return wrong_modes
        # Batch history lookups for paths not matching origin's tip blob.
        need_hist = [x["path"] for x in files
                     if x["new"] and set(x["new"]) != {"0"} and not self.blobs.get(x["path"], "").startswith(x["new"])]
        if need_hist:
            self.history_batch(need_hist)
        left = [x["path"] for x in files if x["new"] and not self.blob_landed(x["path"], x["new"])
                and not self.lines_landed(x["path"], x["added"])]
        derived = self.ignored(left)     # an edit to a file origin has since stopped tracking and ignores
        return list(dict.fromkeys(wrong_modes + [p for p in left if p not in derived]))

    def patch_landed(self, patch_path):
        """-> (reason or None, unlanded paths)."""
        if os.path.getsize(patch_path) == 0:
            return None, []
        r = git("apply", "--cached", "--reverse", "--check", patch_path, env=self.env)
        left = self.patch_files_landed(patch_path, reverse_ok=r.returncode == 0)
        if not left:
            return None, []
        return "%d file(s) whose edit origin never held: %s" % (len(left), ", ".join(left[:4])), left

    def ignored(self, paths):
        if not paths:
            return set()
        r = git("check-ignore", "--no-index", "--stdin", "-z", inp="\0".join(paths) + "\0")
        # a path origin tracks is work even when a pattern matches it (pins, force-added files)
        return set(p for p in r.stdout.split("\0") if p and p not in self.blobs)

    def _hash_tar_member(self, t, m) -> str:
        """Git blob hash of tar member `m`, streaming in 1 MB chunks (no subprocess for sha1 repos)."""
        sample = next(iter(self.blobs.values()), "")
        fh = t.extractfile(m)
        if not sample or len(sample) == 40:
            h = hashlib.sha1(f"blob {m.size}\0".encode())
            while chunk := fh.read(1 << 20):
                h.update(chunk)
            return h.hexdigest()
        return git("hash-object", "--stdin", inp=fh.read()).stdout.strip().decode()

    def tar_landed(self, tar_path):
        """-> [paths] in the tar that origin holds neither in the same bytes nor ignores."""
        pending = {}
        with tarfile.open(tar_path) as t:
            members = [m for m in t.getmembers() if m.isfile()]
            if not members:
                return []
            ign = self.ignored(sorted({m.name for m in members}))
            live_members = [m for m in members if m.name not in ign]
            if not live_members:
                return []
            # Batch history check for paths not at origin's tip before reading any tar payload bytes.
            need_hist = [m.name for m in live_members if m.name not in self.blobs]
            if need_hist:
                self.history_batch(need_hist)
            for m in live_members:
                # If origin never held this path at tip or in history, no bytes can match — skip reading payload.
                if m.name not in self.blobs and not self._hist.get(m.name):
                    pending[m.name] = True
                    continue
                blob = self._hash_tar_member(t, m)
                if not self.blob_landed(m.name, blob):
                    pending[m.name] = True
        return sorted(pending)

    def commits_landed(self, bundle_path):
        """-> (reason or None, unlanded paths, structural_unjudged)."""
        heads = git("bundle", "list-heads", bundle_path)
        if heads.returncode != 0:
            return "unreadable commits.bundle", [], True
        ns = "refs/orphan-judge/"
        names = [ln.split()[1] for ln in heads.stdout.splitlines() if len(ln.split()) == 2]
        specs = ["+%s:%s%d" % (ref, ns, i) for i, ref in enumerate(names)]
        if not specs:
            return None, [], False
        r = git("fetch", "-q", "--no-tags", bundle_path, *specs)
        if r.returncode != 0:
            return "fetch from commits.bundle failed: " + r.stderr.strip(), [], False
        try:
            refs = [x for x in git("for-each-ref", "--format=%(objectname)", ns).stdout.split() if x]
            shas = git("rev-list", "--no-merges", *refs, "--not", self.ref).stdout.split()
            for c in shas:
                raw = git("diff-tree", "-r", "--no-commit-id", "--no-abbrev", "--no-renames", c + "^", c).stdout
                entries = []
                need_hist = []
                for ln in raw.splitlines():
                    meta, path = ln.split("\t", 1)
                    blob = meta.split()[3]
                    entries.append((path, blob))
                    if set(blob) != {"0"} and not self.blobs.get(path, "").startswith(blob):
                        need_hist.append(path)
                if need_hist:
                    self.history_batch(need_hist)
                for path, blob in entries:
                    if self.blob_landed(path, blob):
                        continue
                    d = git("diff", c + "^", c, "--", path, inp=b"").stdout.decode("utf-8", "replace").splitlines()
                    if not self.lines_landed(path, [x[1:] for x in d if x.startswith("+") and not x.startswith("+++")]):
                        return "commit %s: %s, whose edit origin never held" % (c[:10], path), [path], False
            return None, [], False
        finally:
            for ref in git("for-each-ref", "--format=%(refname)", ns).stdout.split():
                git("update-ref", "-d", ref)

    def close(self):
        if self._tmp:
            shutil.rmtree(self._tmp, ignore_errors=True)


def judge_detail(bundle, o):
    """-> ("LANDED" | "UNLANDED" | "UNJUDGED", why, unlanded_paths, has_untracked, structural)."""
    names = set(os.listdir(bundle))
    known = set(DERIVED) | {"real.patch", "index.patch", "real_untracked.tar", "untracked.tar", "commits.bundle"}
    # run_store writes an empty carry marker when commits.bundle holds recovery work.
    marker = os.path.join(bundle, "carry")
    if ("carry" in names and "commits.bundle" in names and not os.path.islink(marker)
            and os.path.isfile(marker) and os.path.getsize(marker) == 0):
        known.add("carry")
    other = sorted(names - known)
    for p in ("real.patch", "index.patch"):
        if p in names:
            why, left = o.patch_landed(os.path.join(bundle, p))
            if why:
                return "UNLANDED", "%s: %s" % (p, why), left, True, False
    if "real_untracked.tar" in names:
        left = o.tar_landed(os.path.join(bundle, "real_untracked.tar"))
        if left:
            return "UNLANDED", "%d untracked file(s) not on origin: %s" % (len(left), ", ".join(left[:4])), left, True, False
    elif "untracked.tar" in names:
        return "UNJUDGED", "untracked.tar without real_untracked.tar (older bundle format)", [], False, True
    if "commits.bundle" in names:
        why, left, structural = o.commits_landed(os.path.join(bundle, "commits.bundle"))
        if why:
            return ("UNJUDGED" if structural else "UNLANDED"), why, left, False, structural
    if other:
        return "UNJUDGED", "unknown member(s): " + ", ".join(other[:4]), [], False, True
    return "LANDED", "", [], False, False


def judge(bundle, o):
    """-> ("LANDED" | "UNLANDED" | "UNJUDGED", why)."""
    verdict, why, _, _, _ = judge_detail(bundle, o)
    return verdict, why


def size(d):
    seen, n = set(), 0
    for root, _, files in os.walk(d):
        for f in files:
            st = os.lstat(os.path.join(root, f))
            if (st.st_dev, st.st_ino) not in seen:
                seen.add((st.st_dev, st.st_ino))
                n += st.st_blocks * 512
    return n


def _load_cache(path: str | None) -> dict:
    if not path:
        return {"version": CACHE_VERSION, "stores": {}}
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict) and d.get("version") == CACHE_VERSION and isinstance(d.get("stores"), dict):
            return d
    except (OSError, ValueError):
        pass
    return {"version": CACHE_VERSION, "stores": {}}


def _save_cache(path: str | None, data: dict):
    if not path:
        return
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        tmp = f"{path}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, separators=(",", ":"))
        os.replace(tmp, path)
    except OSError:
        pass


def _cache_hit(entry: dict | None, fp: list, o: Origin):
    """Return (verdict, why, bytes) if cached entry is still valid at o.tip, else None."""
    if not isinstance(entry, dict) or entry.get("fp") != fp:
        return None
    verdict = entry.get("verdict")
    why = entry.get("why", "")
    b = entry.get("bytes")
    if not isinstance(b, int):
        return None
    if verdict == "UNJUDGED" and entry.get("structural"):
        return verdict, why, b
    if verdict == "UNLANDED":
        old_tip = entry.get("origin_tip") or ""
        paths = entry.get("unlanded_paths") or []
        if not old_tip or not paths:
            return None
        changed = o.paths_changed_since(old_tip)
        if changed is None:
            return None
        if entry.get("has_untracked") and any(p == ".gitignore" or p.endswith("/.gitignore") for p in changed):
            return None
        if not (set(paths) & changed):
            entry["origin_tip"] = o.tip
            return verdict, why, b
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("judge", "prune"))
    ap.add_argument("--store", default=STORE)
    ap.add_argument("--json")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--cache", help="path to cross-pass verdict cache JSON (empty disables)")
    a = ap.parse_args(argv)
    cache_p = (a.cache or None) if a.cache is not None else _default_cache_path(a.store)
    cache_all = _load_cache(cache_p)
    store_key = f"{os.path.realpath(REPO)}|{os.path.realpath(a.store)}"
    store_cache = cache_all["stores"].get(store_key)
    if not isinstance(store_cache, dict):
        store_cache = {}
    path_hist_all = cache_all.get("path_hist")
    if not isinstance(path_hist_all, dict):
        path_hist_all = {}
        cache_all["path_hist"] = path_hist_all
    repo_hist = path_hist_all.get(os.path.realpath(REPO))
    if not isinstance(repo_hist, dict):
        repo_hist = {}
        path_hist_all[os.path.realpath(REPO)] = repo_hist
    new_store_cache = {}
    o = Origin(path_hist=repo_hist)
    rows = []
    try:
        for name in sorted(os.listdir(a.store)):
            d = os.path.join(a.store, name)
            if not os.path.isdir(d):
                continue
            try:
                fp = _bundle_fp(d)
                hit = _cache_hit(store_cache.get(name), fp, o)
                if hit is not None:
                    verdict, why, nbytes = hit
                    new_store_cache[name] = store_cache[name]
                else:
                    verdict, why, unlanded_paths, has_untracked, structural = judge_detail(d, o)
                    nbytes = size(d)
                    if verdict == "UNLANDED" and unlanded_paths and o.tip:
                        new_store_cache[name] = {
                            "fp": fp, "verdict": verdict, "why": why, "bytes": nbytes,
                            "origin_tip": o.tip, "unlanded_paths": unlanded_paths,
                            "has_untracked": has_untracked, "structural": False,
                        }
                    elif verdict == "UNJUDGED" and structural:
                        new_store_cache[name] = {
                            "fp": fp, "verdict": verdict, "why": why, "bytes": nbytes,
                            "origin_tip": "", "unlanded_paths": [],
                            "has_untracked": False, "structural": True,
                        }
            except Exception as e:  # noqa: BLE001 - one unreadable bundle is listed, never deleted
                verdict, why, nbytes = "UNJUDGED", "error: %s" % str(e), size(d)
            rows.append({"bundle": name, "verdict": verdict, "why": why, "bytes": nbytes})
            print("%-9s %s %s" % (verdict, name, why), flush=True)
    finally:
        o.close()
    if a.json:
        with open(a.json, "w") as f:
            json.dump(rows, f, indent=1)
    tot = {v: (sum(1 for r in rows if r["verdict"] == v), sum(r["bytes"] for r in rows if r["verdict"] == v))
           for v in ("LANDED", "UNLANDED", "UNJUDGED")}
    print("SUMMARY " + "  ".join("%s %d (%.2f GB)" % (v, n, b / 1e9) for v, (n, b) in tot.items()))
    if a.cmd == "prune" and a.apply:
        for r in rows:
            if r["verdict"] == "LANDED":
                shutil.rmtree(os.path.join(a.store, r["bundle"]))
                new_store_cache.pop(r["bundle"], None)
        print("pruned %d landed bundle(s), %.2f GB" % (tot["LANDED"][0], tot["LANDED"][1] / 1e9))
    cache_all["stores"][store_key] = new_store_cache
    _save_cache(cache_p, cache_all)
    return 0


if __name__ == "__main__":
    sys.exit(main())
