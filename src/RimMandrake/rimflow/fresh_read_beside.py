"""Blind, synchronous reading of a published fix. See 2026-12-01-fresh-read-beside-run/boundary.md."""
import fcntl
from fnmatch import fnmatchcase
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from uuid import uuid4

import job_title as JT
import judge_beside as judge
import time_budget

CouldNotLook = judge.CouldNotLook


class PacketTooLarge(CouldNotLook):
    """The requested files and their pages alone pass the reader's input cap: no wait shrinks the packet, so a caller
    that retries a CouldNotLook does not retry this one; the read is split into smaller reads."""


class Stopped(CouldNotLook):
    """His owner hold or a stop (`pipe off`) holds a mod of the read: no wait lifts it, so a caller that retries a
    CouldNotLook does not retry this one (the read of bf5460f8f6 looped 55 minutes on LeaningScrub OFF by pipe,
    2026-12-15). An unreadable control store stays a plain CouldNotLook and is retried."""


class NotLanded(CouldNotLook):
    """The fix is not on origin/main: no wait lands it, so a caller that retries a CouldNotLook does not retry this one
    (the read of fe2e1c13f46, on a branch that waits for the owner's pass, looped 55 minutes on 2026-12-31)."""


class UnstampedRepair(CouldNotLook):
    """The repair the reader named is published with no Made-in-session trailer at all: a commit made by hand before
    ./publish lands as it was, unstamped, so no try can prove it is the reader's. A caller that retries a CouldNotLook
    does not retry this one (the read of ba83940a60 looped 55 minutes on it, 2026-12-13)."""
BRIEF = """You are the independent fresh reader of a code fix. Read each requested file whole, once, against its
boundary page or locked bars and tests. A significant finding is a measured failure or a concrete input and wrong
result that breaks a promise or causes failure. Judge a test gap only if you can describe what broken behavior
would pass. Without a page, a concrete case must cause failure in ordinary operation. Stop after one read. A nit outside a changed file goes on polish.md and creates no ticket.
Your next prompt supplies a blind packet, not a patch. Return a JSON object keyed by every requested path. Each
value has decision PASS, FIX, or TEST GAP. For FIX and TEST GAP include case (the concrete wrong result or
uncovered failure) and repair (the smallest attainable repair). If unable to inspect an input, report that rather
than returning PASS; a supporting file listed under `omitted` was left out only for size, and its absence alone is
no reason to refuse. The program checks your answer before it seals it (`fresh_read_beside.normalize_verdict`): a
requested path with no decision, or a FIX or TEST GAP with no case or no repair, seals nothing, and the read reads COULD
NOT LOOK. After the program seals your decision, it may ask you to repair it, test first. A significant
second fix flags its file. A test gap alone never flags it. There is no third read.
"""
SHA = re.compile(r"[0-9a-f]{7,40}\Z")
MOD_ROOTS = (["src", "RimMandrake"], ["src", "RimStarWars"], ["src", "RimUtinni"], ["design", "concepts"])
NON_MOD_SRC = frozenset(("rimflow", "Utils", "bridgetools"))
READER_ROLE = "fresh-reader"    # the reader's Codex model lives in the control store: ./pipe model fresh-reader


def __getattr__(name):
    """`READER_MODEL`: the fresh reader's model, read from the control store at each access (role_models.py)."""
    if name == "READER_MODEL":
        return _reader_model()
    raise AttributeError("module %r has no attribute %r" % (__name__, name))


def _reader_model():
    import role_models as RM
    return RM.model(READER_ROLE)
# LIMIT: danger=Codex refuses a turn whose input passes 1,048,576 characters, and the whole read is then COULD NOT LOOK;
# evidence: the read of maturation_autonomy.py at 7afcbe5fc0fb, 2026-12-03, sent 1,416,985 (input_too_large). The packet
# keeps room under that cap for the brief and the prompt line. Supporting tests go first, largest first.
PACKET_MAX_CHARS = 1_000_000


def clean_rel(path, root=None):
    raw = str(path)
    if root is not None and os.path.isabs(raw):
        try:
            raw = Path(raw).resolve(strict=False).relative_to(Path(root).resolve(strict=False)).as_posix()
        except ValueError:
            pass
    rel = judge._check_safe_rel(raw)
    if rel == ".":
        raise judge.Refused("path outside allowed room root refused: %s" % path)
    return rel


def _homed_mod(rel):
    """-> the mod whose design/concepts/<Mod>/code_home.json names a home folder that holds `rel`, or None. A mod built
    inside other mods' folders owns its homes' files for a fresh read: DirectSun's fix in src/RimMandrake/CreatureBehaviors
    read as a mod named "CreatureBehaviors", no pipeline mod, and the one-mod rule refused it (2026-12-12, 482cd6b3dc)."""
    root = Path(__file__).resolve().parents[3]
    for page in sorted(root.glob("design/concepts/*/code_home.json")):
        try:
            homes = json.loads(page.read_text(encoding="utf-8")).get("homes") or []
        except (OSError, ValueError, AttributeError):
            continue
        if any(rel.startswith(str(h.get("folder") or "\0").rstrip("/") + "/") for h in homes if isinstance(h, dict)):
            return page.parent.name
    return None


DESIGN_SOURCE = (".py", ".sh", ".ps1", ".cs", ".js", ".ts")
NO_CODE_DIRS = ("infrastructure/state/", "infrastructure/agents/outside_reviewer_log.md", "Transient/")
NO_CODE_SUFFIXES = (".md", ".txt", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tga", ".dds", ".psd", ".wav",
                    ".ogg", ".mp3", ".mp4", ".dll", ".pdb", ".srchash")


def is_code(path):
    """Select source paths, including executable tests under design, for a published fix."""
    rel = str(path or "").strip()
    if rel.startswith("design/"):
        return rel.lower().endswith(DESIGN_SOURCE)
    return bool(rel) and not rel.startswith(NO_CODE_DIRS) and not rel.lower().endswith(NO_CODE_SUFFIXES)


def _mod_of_rel(rel):
    import code_review_status

    mod = code_review_status.mod_of(rel) or _homed_mod(rel)
    if mod:
        return mod
    parts = rel.split("/")
    if len(parts) >= 4 and parts[:2] in MOD_ROOTS and parts[2] not in NON_MOD_SRC and not parts[2].startswith("_"):
        return parts[2]
    return None
PREP_TOOLS = [
    "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check",
    "--disable", "shell_tool", "--disable", "unified_exec", "--disable", "plugins",
    "--disable", "hooks", "--disable", "memories", "--disable", "skill_search",
    "-c", 'web_search="disabled"', "-c", "project_doc_max_bytes=0",
]


def record_store():
    sys.path.append(os.path.expanduser("~/dev/Lodestar/bin/lib"))
    import agent_storage
    return Path(agent_storage.subdir("scratch", "rimmandrake", "fresh_reads"))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def write_record(path, record):
    """Use the same canonical seal as judge_beside. The atomic rename publishes the whole JSON record."""
    path.parent.mkdir(parents=True, exist_ok=True)
    sealed = dict(record, seal_sha256=digest(record))
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            json.dump(sealed, stream, sort_keys=True, ensure_ascii=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
    return sealed


def sealed(record):
    if not isinstance(record, dict):
        return False
    body = {key: value for key, value in record.items() if key != "seal_sha256"}
    return record.get("seal_sha256") == digest(body)


def read_record(path):
    try:
        contents = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        contents = None
    if contents is None:
        return None
    try:
        record = json.loads(contents)
    except ValueError as error:
        raise CouldNotLook("invalid fresh-read record: %s" % path) from error
    return record if sealed(record) else None


def decisions_at(store, sha):
    """Yield each intact decision and any matching completion receipt."""
    if not SHA.fullmatch(sha or ""):
        return
    for path in sorted((store / sha).glob("*.json")):
        if path.name.endswith(".repair.json"):
            continue
        record = read_record(path)
        if not record or record.get("commit") != sha:
            continue
        done = read_record(path.with_suffix(".repair.json"))
        yield path, record, bool(done and done.get("decision_seal") == record["seal_sha256"]
                                 and (SHA.fullmatch(done.get("repair_commit") or "")
                                      or str(done.get("withdrawn") or "").strip()))


def repair_covered_paths(store, sha):
    covered = set()
    for path in (store / sha).glob("covered-*.json"):
        record = read_record(path)
        if record and record.get("repair_commit") == sha:
            covered.update(record["paths"])
    return covered


def completed(store, sha, paths=None):
    if not SHA.fullmatch(sha or ""):
        return False
    want = {clean_rel(p) for p in paths} if paths is not None else None
    covered = repair_covered_paths(store, sha)
    for _, record, repaired in decisions_at(store, sha):
        covered.update(p for p, verdict in record["decisions"].items() if verdict["decision"] == "PASS" or repaired)
    return bool(covered) and (want is None or want <= covered)


def _indexable_paths(root, store, sha):
    # A FIX's old bytes were refused. Only PASS/withdrawal bytes and the
    # separately covered published repair can seed this derived index.
    paths = set(repair_covered_paths(store, sha))
    for record_path, record, repaired in decisions_at(store, sha):
        receipt = read_record(record_path.with_suffix(".repair.json")) if repaired else None
        withdrawn = (receipt or {}).get("withdrawn") or {}
        for path, verdict in record["decisions"].items():
            if verdict["decision"] == "PASS" or (repaired and (isinstance(withdrawn, str) or path in withdrawn)):
                paths.add(path)
            elif repaired and SHA.fullmatch((receipt or {}).get("repair_commit") or ""):
                # A test added elsewhere or a faulty caller can be repaired
                # without changing the reviewed file. Do not index refused
                # old bytes when the repair actually changed that file.
                try:
                    if git(root, "rev-parse", sha + ":" + path) == git(root, "rev-parse", receipt["repair_commit"] + ":" + path):
                        paths.add(path)
                except CouldNotLook:
                    pass
    return paths


def _blob_directory(store, path):
    return store / "by-blob" / hashlib.sha256(path.encode("utf-8")).hexdigest()


def index_read_blobs(root, store, sha, paths=None):
    """Index completed reads by path and exact blob; the original seal remains authoritative."""
    eligible = _indexable_paths(root, store, sha)
    if paths is not None:
        eligible.intersection_update(clean_rel(path, root) for path in paths)
    for path in eligible:
        blob = git(root, "rev-parse", sha + ":" + path)
        target = _blob_directory(store, path) / (blob + ".json")
        old = read_record(target)
        if old and old.get("commit") == sha and old.get("path") == path and old.get("blob") == blob:
            continue
        write_record(target, {"commit": sha, "path": path, "blob": blob})


def blob_read_complete(root, store, sha, path):
    path = clean_rel(path, root)
    directory = _blob_directory(store, path)
    if not directory.is_dir():
        return False
    blob = git(root, "rev-parse", sha + ":" + path)
    record = read_record(directory / (blob + ".json"))
    if not record or record.get("path") != path or record.get("blob") != blob:
        return False
    read_sha = record.get("commit")
    return (SHA.fullmatch(read_sha or "") is not None and path in _indexable_paths(root, store, read_sha)
            and git(root, "rev-parse", read_sha + ":" + path) == blob)


def git(root, *args):
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=time_budget.CALL_S)
    if result.returncode:
        raise CouldNotLook(result.stderr.strip() or "git %s exited %d" % (args[0], result.returncode))
    return result.stdout.strip()


def published_sha(root, sha):
    if not SHA.fullmatch(sha or ""):
        raise CouldNotLook("give the published fix sha")
    known = subprocess.run(["git", "rev-parse", "--verify", "--quiet", sha + "^{commit}"], cwd=root, capture_output=True,
                           text=True, timeout=time_budget.CALL_S)
    if known.returncode == 1:       # git's answer "no such commit here": no wait makes it known, not even of another repo
        raise NotLanded("no commit %s is in the clone %s: run git fetch origin main there, or name a commit of that repo"
                        % (sha[:11], root))
    if known.returncode:
        raise CouldNotLook(known.stderr.strip() or "git rev-parse exited %d" % known.returncode)
    sha = known.stdout.strip()
    asked = subprocess.run(["git", "merge-base", "--is-ancestor", sha, "origin/main"], cwd=root, capture_output=True,
                           text=True, timeout=time_budget.CALL_S)
    if asked.returncode == 1:       # git's answer "no"; any other code is git that could not answer
        raise NotLanded("%s is not on origin/main as this clone last fetched it: a fresh read reads landed bytes only; "
                        "land the fix (or run git fetch origin main), then read it" % sha[:11])
    if asked.returncode:
        raise CouldNotLook(asked.stderr.strip() or "git merge-base exited %d" % asked.returncode)
    return sha


def stamped_repair(root, sha, session, parse_makers):
    """-> the one commit in sha..origin/main whose trailers name this reader session, else None (none, or several)."""
    log = git(root, "log", "--format=%H%x00%(trailers:only,unfold)%x1e", sha + "..origin/main")
    found = [h.strip() for h, _, t in (entry.partition("\0") for entry in log.split("\x1e") if entry.strip())
             if session in parse_makers(t)["session"]]
    return found[0] if len(found) == 1 else None


def matching_files(root, sha, needles, scope):
    patterns = [word for needle in sorted(set(needles)) for word in ("-e", needle)]
    result = subprocess.run(["git", "grep", "-lzF", *patterns, sha, "--", scope],
                            cwd=root, capture_output=True, text=True, timeout=time_budget.CALL_S)
    if result.returncode not in (0, 1):
        raise CouldNotLook(result.stderr.strip())
    return [entry.partition(":")[2] for entry in result.stdout.split("\0") if entry]


def page_inputs(root, sha, paths, *, page_texts=None):
    """Resolve pages and tests in the same commit as the requested files."""
    import boundary_check
    from code_review_status import code_files_from_lines
    from shared_lists import PAGES_DIR

    inputs = {path: [] for path in paths}
    pages = matching_files(root, sha, (Path(path).name for path in paths),
                           ":(glob)design/specs/*/boundary.md")
    rows = matching_files(root, sha, [*pages, *paths], PAGES_DIR)
    registered = {}
    for row in rows:
        data = json.loads(source_text(root, sha, row))
        registered[data["page"]] = data["tests"]

    entries = {}

    def exists(path):
        if path not in entries:
            names = judge.git_ls_tree(root, sha, path)
            if judge._is_blind(names):
                raise CouldNotLook(names.cause)
            entries[path] = any(rel == path and mode in ("100644", "100755") for mode, rel in names)
        return entries[path]

    for page in sorted(set(pages) | {p for p, t in registered.items() if t in inputs}):
        tests = registered.get(page)
        content = source_text(root, sha, page)
        try:
            named = code_files_from_lines(content.splitlines(), page, exists)
        except boundary_check.Unreadable:
            named = set()
        if tests in inputs:
            named.add(tests)
        related = named & inputs.keys()
        if related and page_texts is not None:
            page_texts[page] = content  # the packet uses these same committed bytes; no second Git read
        for path in related:
            inputs[path].append(page)
            if tests and tests != path:
                inputs[path].append(tests)
    for path in paths:
        parts = path.split("/")
        if len(parts) >= 4 and parts[:2] in MOD_ROOTS and parts[2] not in NON_MOD_SRC and not parts[2].startswith("_"):
            version = Path("design/concepts", parts[2], "version")
            inputs[path].extend(str(version / name) for name in ("bars.md", "locked_bars.json", "test_table.json")
                                if exists(str(version / name)) and str(version / name) not in inputs[path])
    return inputs


def snapshot(root, sha, path):
    entries = judge.git_ls_tree(root, sha, path)
    if judge._is_blind(entries):
        raise CouldNotLook(entries.cause)
    if not any(rel == path and mode in ("100644", "100755") for mode, rel in entries):
        raise CouldNotLook("no regular file at the fix commit: " + path)
    value = judge.git_show_bytes(root, sha, path)
    if judge._is_blind(value):
        raise CouldNotLook(value.cause)
    return value


BAR_FIELDS = ("id", "decides", "supports")     # a bar's map to its checks; its result fields stay out of the packet


def cut_bars(table):
    """-> [{id, decides, supports}] of a test table's bars (a list, or a dict keyed by bar id)."""
    raw = (table or {}).get("bars") or ()
    rows = [dict(v, id=v.get("id") or k) for k, v in raw.items() if isinstance(v, dict)] if isinstance(raw, dict) else raw
    return [{k: b[k] for k in BAR_FIELDS if k in b} for b in rows if isinstance(b, dict)]


def build_packet(root, sha, paths):
    page_texts = {}
    inputs = page_inputs(root, sha, paths, page_texts=page_texts)
    files = {path: page_texts[path] if path in page_texts else source_text(root, sha, path) for path in paths}
    supporting = {p for rows in inputs.values() for p in rows}
    for path in sorted(supporting - files.keys()):
        content = page_texts[path] if path in page_texts else source_text(root, sha, path)
        if path.endswith("/version/locked_bars.json"):
            content = json.dumps({"ids": json.loads(content)["ids"]})
        elif path.endswith("/version/test_table.json"):
            full = json.loads(content)
            table = judge._cut_test_table(full, ())
            add_mod_test_sources(root, sha, table, path, inputs, files)
            table["bars"] = cut_bars(full)
            # Named in the file: given a cut with no `bars` under the real path, two readers of WreckedMachines' range
            # adapter (2026-12-13 and 12-14) wrote a FIX "test_table.json has no bars key" that the table never had.
            table["_cut"] = ("a cut of this file for the reader: each test keeps its definition fields, each bar its id, "
                             "decides and supports; top-level keys left out: %s"
                             % (", ".join(sorted(set(full) - {"version", "tests", "bars"})) or "none"))
            content = json.dumps(table, sort_keys=True)
        files[path] = content
    return fit_packet({"requested": list(paths), "inputs": inputs, "files": files})


def fit_packet(packet):
    """-> the packet under PACKET_MAX_CHARS: supporting files that are not a requested file, a boundary page or a mod's
    version input leave the packet largest first, each named under `omitted`. Raises CouldNotLook when the requested
    files and their pages alone pass the cap."""
    def size():
        return len(json.dumps(packet))
    if size() <= PACKET_MAX_CHARS:
        return packet
    keep = set(packet["requested"])
    droppable = sorted((p for p in packet["files"] if p not in keep and not p.endswith("boundary.md")
                        and "/version/" not in p), key=lambda p: -len(packet["files"][p]))
    omitted = packet.setdefault("omitted", {})
    for path in droppable:
        if size() <= PACKET_MAX_CHARS:
            break
        del packet["files"][path]
        omitted[path] = "left out: the packet passed the reader's input cap; judge the requested file without it"
    if size() > PACKET_MAX_CHARS:
        raise PacketTooLarge("the packet of the requested files and their pages is %d characters, over the reader's "
                             "input cap of %d; read the files in smaller sets" % (size(), PACKET_MAX_CHARS))
    return packet


def source_text(root, sha, path):
    try:
        content = snapshot(root, sha, path).decode("utf-8")
    except UnicodeDecodeError as error:
        raise CouldNotLook("cannot read as UTF-8 source: " + path) from error
    if "\0" in content:
        raise CouldNotLook("cannot read as source text: " + path)
    return content


def add_mod_test_sources(root, sha, table, table_path, inputs, files):
    for row in table["tests"].values():
        test = row.get("file")
        if not isinstance(test, str) or judge._check_safe_rel(test) != test:
            continue
        related = [p for p, pages in inputs.items() if table_path in pages and
                   any(fnmatchcase(p, read) or p.startswith(read.rstrip("/") + "/")
                       for read in row.get("reads") or () if isinstance(read, str))]
        if not related:
            continue
        entries = judge.git_ls_tree(root, sha, test)
        if judge._is_blind(entries):
            raise CouldNotLook(entries.cause)
        if not any(rel == test for _, rel in entries):
            continue  # a planned test can be named without a built file
        if test not in files:
            files[test] = source_text(root, sha, test)
        for path in related:
            if test not in inputs[path]:
                inputs[path].append(test)


def normalize_verdict(paths, session, result):
    if not session or not isinstance(result, dict) or set(result) != set(paths):
        raise CouldNotLook("reader must return one decision for every requested file")
    for path, decision in result.items():
        if not isinstance(decision, dict) or decision.get("decision") not in ("PASS", "FIX", "TEST GAP"):
            raise CouldNotLook("reader did not decide " + path)
        if decision["decision"] != "PASS":
            for key in ("case", "repair"):
                text = decision.get(key)
                if isinstance(text, list) and text and all(isinstance(t, str) and t.strip() for t in text):
                    decision[key] = text = "; ".join(t.strip() for t in text)   # a fault of form, joined
                if not (isinstance(text, str) and text.strip()):
                    raise CouldNotLook("reader did not give a concrete case and repair for " + path)
    return result


def read_fix(root, store, sha, paths, reader, repair=None):
    sha = published_sha(root, sha)
    paths = list(dict.fromkeys(clean_rel(path, root) for path in paths))
    directory = store / sha
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (directory / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        pending = []
        remaining = set(paths) - repair_covered_paths(store, sha)
        for path, record, repaired in decisions_at(store, sha):
            overlap = remaining & record["decisions"].keys()
            if overlap:
                remaining.difference_update(overlap)
                if not repaired and any(record["decisions"][p]["decision"] != "PASS" for p in overlap):
                    pending.append((path, record))
        if remaining:
            targets = [p for p in paths if p in remaining]
            packet = build_packet(root, sha, targets)
            answered = reader(packet)
            session, verdict = answered[0], answered[1]
            who = answered[2] if len(answered) > 2 else None    # {"provider", "model"} that read; Codex's records had none
            from review_identity import SESSION_ENVS, parse_makers
            stamps = git(root, "log", "-1", "--format=%(trailers:only,unfold)", sha)
            if session in parse_makers(stamps)["session"] or session in {os.environ.get(key) for key in SESSION_ENVS}:
                raise CouldNotLook("reader session belongs to the fixing run")
            verdict = normalize_verdict(targets, session, verdict)
            path = directory / (uuid4().hex + ".json")
            body = {"commit": sha, "session": session, "packet_sha256": digest(packet),
                    "decisions": verdict, "at": judge.iso()}
            if who:
                body["reader"] = {"provider": str(who["provider"]), "model": str(who["model"]),
                                  **({"machine": str(who["machine"])} if who.get("machine") else {})}
            record = write_record(path, body)
            if any(v["decision"] != "PASS" for v in verdict.values()):
                pending.append((path, record))
        for path, record in pending:
            if repair is None:
                raise CouldNotLook("the sealed finding still needs its repair: " + str(path))
            answer = repair([record])
            if isinstance(answer, Withdrawn):
                # the reader, after reading the rules, no longer holds its sealed finding: the seal stays as written,
                # the withdrawal is recorded beside it, and the read ends with no repair and no flag
                write_record(path.with_suffix(".repair.json"), {"decision_seal": record["seal_sha256"],
                                                                "withdrawn": answer.reason, "at": judge.iso()})
                continue
            withdrawn = getattr(answer, "withdrawn", None) or {}
            repair_sha = published_sha(root, str(answer))
            git(root, "merge-base", "--is-ancestor", sha, repair_sha)
            if repair_sha == sha:
                raise CouldNotLook("the reader has not published its repair")
            changed = git(root, "diff-tree", "--no-commit-id", "-r", "-z", "--name-only",
                          "--diff-filter=ACMRT", repair_sha).split("\0")
            receipt = {"decision_seal": record["seal_sha256"], "repair_commit": repair_sha,
                       "paths": [rel for rel in changed if is_code(rel)], "at": judge.iso()}
            if withdrawn:
                receipt["withdrawn"] = withdrawn
            write_record(store / repair_sha / ("covered-" + record["seal_sha256"] + ".json"), receipt)
            write_record(path.with_suffix(".repair.json"), receipt)
            index_read_blobs(root, store, repair_sha, receipt["paths"])
        index_read_blobs(root, store, sha, paths)
    return directory


ORDER_HEAD = "ORDERED FIX:"     # the line of a repair prompt that carries the order past a stop (item below)


def check_stops(paths, hand=None):
    """Refuse the read while his hold or a stop holds a mod of `paths`. An ordered fix (the order the reading run's
    launch carries, or the Conductor window's --ordered WHY: control.gate_order) passes the control off of those mods,
    of `all` and of family:role, and the pass is recorded as an ordered_fix act; his owner hold and every narrow off
    still refuse. -> None with no order, else {"order", "passed", "act"}: `passed` the offs the order passed here
    (empty when none stands; the order still goes on to the router), `act` the id of the ordered_fix act that recorded
    them (repair_with_codex names it in the repair session's prompt). Item
    RIMMANDRAKE_LET_ORDERED_FIX_PASS_GATES_ON_SWITCHED_OFF_MOD."""
    import control
    import mod_owner_hold

    normed = [clean_rel(path) for path in paths]
    mods = {mod for path in normed if (mod := _mod_of_rel(path))}
    try:
        conn = control.read()
        try:
            try:
                order = control.gate_order(conn, sorted(mods), hand=hand, own_fix=True) if mods or hand else None
            except control.Refused as error:
                raise Stopped(str(error)) from error
            spec = {"family": "role", "role": "fresh_reader", "mods": sorted(mods), "ordered_fix": order,
                    "item": os.environ.get("RM_CONTROL_ITEM"),
                    "unit": os.environ.get("RM_ROLE_UNIT") or os.environ.get("RM_DETACHED_UNIT")}
            for mod in sorted(mods):
                hold = mod_owner_hold.held(mod)
                if hold and not (order and hold.get("control")):    # a pipe off is passed below by the order
                    gap = control.order_gap(conn, sorted(mods)) if hold.get("control") else ""
                    raise Stopped(mod_owner_hold.status(hold)
                                       + ((gap or control.ORDER_PATH) if hold.get("control") else ""))
            rows = [r for r in control.blocking(conn, control.run_scopes(spec)) if not control.provider_scoped(r)]
            gap = "" if order else control.order_gap(conn, sorted(mods))
        finally:
            conn.close()
        blocked = [r for r in rows if not control.ordered_fix_passes(r, spec)]
        if blocked:
            raise Stopped(control.describe(blocked[0]) + (gap or control.order_path(blocked[0], spec)))
        passed = [r["scope"] for r in rows]
        if passed:
            act = control.record_order_pass(order, "fresh_reader", passed, "mod:" + ",".join(sorted(mods)))
            print("NOTE: ordered fix (%s: %s) passes %s" % (order["by"], order["why"], "; ".join(passed)),
                  file=sys.stderr)
            return {"order": order, "passed": passed, "act": (act or {}).get("id")}
        if order:
            return {"order": order, "passed": [], "act": None}
    except (control.Unreadable, mod_owner_hold.Unreadable) as error:
        raise CouldNotLook(str(error)) from error
    return None


def codex_home():
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")


def transcript(session):
    if not re.fullmatch(r"[0-9a-f-]{36}", session):
        raise CouldNotLook("Codex returned an invalid session id")
    return next((codex_home() / "sessions").glob("*/*/*/rollout-*-" + session + ".jsonl"), None)


def job_name(kind, paths, sha=None):
    """The words FLEET_NOW draws for a Codex call of this module (Augur reads AUGUR_JOB_NAME): what it reads, never a
    session id. e.g. 'Fresh read: a.py, b.py for fix 1a2b3c4'."""
    names = [os.path.basename(str(p)) for p in paths]
    shown = ", ".join(names[:3]) + (" (+%d more)" % (len(names) - 3) if len(names) > 3 else "")
    return "%s: %s%s" % (kind, shown or "no files", " for fix %s" % sha[:7] if sha else "")


PREPARED_NAME = "Fresh reader: prepared session (brief only)"


def codex_errors(stdout):
    """The error messages in `codex exec --json` events: a usage limit or a model refusal is told there, not on stderr."""
    said = []
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        text, err = None, event.get("error")
        if event.get("type") == "error":
            text = event.get("message")
        elif event.get("type") == "turn.failed":
            text = err.get("message") if isinstance(err, dict) else err
        if text and text not in said:
            said.append(text)
    return "; ".join(said)


def codex_call(room, prompt, *, fork=None, resume=None, name=None):
    """One `codex exec` of the fresh reader. It asks Codex's leave line first (`./acct can-use codex`, codex_advice.gate):
    at the line the call is refused (CouldNotLook) and the reader goes to its next provider; a blind answer runs (page
    old-pipeline:design/specs/2026-11-27-codex-lane/boundary.md, a codex fresh read asks the line itself)."""
    import codex_advice
    if codex_advice.gate("fresh_read_beside") != 0:
        raise CouldNotLook("Codex is at its leave line (./acct can-use codex): the Codex reader starts no call")
    if resume:
        # Tool access is added only after the independent decision is sealed. The reader is a distinct run.
        # -m is required: a resume with no -m runs on Codex's CLI default (GPT-6.3 Astra, 2026-12-20), not the reader's model
        argv = ["codex", "exec", "--json", "resume", "--skip-git-repo-check", "-m", _reader_model(),
                "--dangerously-bypass-approvals-and-sandbox", resume, "-"]
        env = dict(os.environ, RM_INLINE_READER_REPAIR="1", CODEX_THREAD_ID=resume)
        for var in ("RM_ROLE_UNIT", "RM_DETACHED_UNIT", "RM_WORK_BUNDLE", "CLAUDE_SESSION_ID",
                     "CLAUDE_CODE_SESSION_ID", "CODEX_SESSION_ID"):
            env.pop(var, None)
    else:
        argv = ["codex", "exec", "--json", "-m", _reader_model(), *PREP_TOOLS]
        argv += ["fork", fork, "-"] if fork else ["-"]
        env = judge.clean_env()
        if "CODEX_HOME" in os.environ:
            env["CODEX_HOME"] = os.environ["CODEX_HOME"]
    env["AUGUR_JOB_NAME"] = name or "Fresh reader: Codex call"
    result = subprocess.run(argv, cwd=room, env=env, input=prompt, capture_output=True, text=True,
                            timeout=time_budget.PUBLISH_S if resume else time_budget.JUDGE_S)
    if result.returncode:
        raise CouldNotLook("Codex reader exited %d: %s" % (
            result.returncode, "; ".join(x for x in (result.stderr.strip(), codex_errors(result.stdout)) if x)))
    session, answer = None, None
    for line in result.stdout.splitlines():
        event = json.loads(line)
        if event["type"] == "thread.started":
            session = event["thread_id"]
        if event["type"] == "item.completed":
            item = event["item"]
            if item["type"] == "agent_message":
                answer = item["text"]
            if not resume and item["type"] not in ("agent_message", "reasoning", "error"):
                raise CouldNotLook("blind reader used a tool: " + item["type"])
    if not session or not answer or session == fork:
        said = codex_errors(result.stdout)
        raise CouldNotLook("Codex returned no independent reader result" + (": " + said if said else ""))
    return session, answer


def prepared_session(store, room, brief):
    name = digest([brief, _reader_model(), PREP_TOOLS])
    prep = store / (name + ".json")
    with (store / (name + ".lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        record = read_record(prep)
        if record:
            valid, _ = judge.verify_fork_target(record)
            if valid:
                return record["session_id"]
        session, answer = codex_call(room, brief + "\nThis is preparation only. Reply READY.", name=PREPARED_NAME)
        log = transcript(session)
        if answer.strip() != "READY" or not log:
            raise CouldNotLook("Codex did not leave a prepared reader transcript")
        write_record(prep, {"session_id": session, "transcript": str(log),
                            "transcript_sha256": judge.sha256_file(log)})
        return session


SEALED_PROVIDERS = ("gemini", "codex", "claude")       # the order of effort.STEP_ORDER


def read_with_codex(store, packet, *, brief=BRIEF, name=None):
    store.mkdir(mode=0o700, parents=True, exist_ok=True)
    room = store / "room"
    room.mkdir(mode=0o700, parents=True, exist_ok=True)
    prompt = "Read the following snapshot. Return only the JSON verdict requested in your brief.\n" + json.dumps(packet)
    support = subprocess.run(["codex", "exec", "fork", "--help"], cwd=room, capture_output=True,
                             timeout=time_budget.CALL_S)
    name = name or job_name("Fresh read", packet.get("requested") or ())
    if support.returncode:
        session, answer = codex_call(room, brief + "\n" + prompt, name=name)
    else:
        session, answer = codex_call(room, prompt, fork=prepared_session(store, room, brief), name=name)
    text = answer.strip()
    if text.startswith("```") and text.endswith("```"):
        text = text.partition("\n")[2][:-3].strip()
    return session, json.loads(text)


def read_with_gemini(store, packet, *, brief=BRIEF, name=None, model=None, runner=None):
    """One blind sealed read on Gemini (agy); delegates to fresh_read_gemini so every caller of this module gets it."""
    import fresh_read_gemini as gemini
    kw = {"brief": brief, "name": name, "model": model}
    if runner is not None:
        kw["runner"] = runner
    return gemini.read_with_gemini(store, packet, **kw)


def read_with_claude(store, packet, *, brief=BRIEF, name=None, model=None, runner=None):
    """One blind sealed read on Claude (`claude -p`); delegates to fresh_read_claude so every caller of this module gets it."""
    import fresh_read_claude as claude
    kw = {"brief": brief, "name": name, "model": model}
    if runner is not None:
        kw["runner"] = runner
    return claude.read_with_claude(store, packet, **kw)


def read_sealed(store, packet, *, provider="codex", brief=BRIEF, name=None, model=None, runner=None):
    """Run one blind sealed read on `provider` ("codex", "gemini" or "claude"). -> (session, verdict dict)."""
    who = str(provider or "codex").strip().lower()
    if who == "codex":
        return read_with_codex(store, packet, brief=brief, name=name)
    if who == "gemini":
        return read_with_gemini(store, packet, brief=brief, name=name, model=model, runner=runner)
    if who == "claude":
        return read_with_claude(store, packet, brief=brief, name=name, model=model, runner=runner)
    raise CouldNotLook("no sealed reader on provider %r" % (provider,))


class Withdrawn:
    """The reader's answer that it no longer holds its sealed finding, with its reason."""

    def __init__(self, reason):
        self.reason = reason


class Repaired(str):
    """A published repair sha, with the findings that the reader withdrew by path beside it ({path: reason})."""

    def __new__(cls, sha, withdrawn=None):
        made = super().__new__(cls, sha)
        made.withdrawn = dict(withdrawn or {})
        return made


WITHDRAWN_PATH = re.compile(r"WITHDRAWN\s+(\S+?):\s*(.*)\Z")


def read_answer(answer, findings):
    """The reader's repair answer -> Withdrawn (every sealed finding dropped) or (sha or None, {path: reason}, words).
    A finding is dropped only by its own line `WITHDRAWN <path>: <why>`; the bare `WITHDRAWN: <why>` drops the record only
    when it holds one finding (2026-12-04: one reason about one of six findings ended the whole read unrepaired)."""
    text = answer.strip()
    if text.startswith("WITHDRAWN:"):
        reason = text[len("WITHDRAWN:"):].strip()
        if not reason:
            raise CouldNotLook("the reader withdrew its sealed finding and names no reason: run the same command again")
        if len(findings) > 1:
            raise CouldNotLook("the reader withdrew with one reason while %d sealed findings stand; a withdrawal names each "
                               "finding it drops (`WITHDRAWN <path>: <why>`), and the rest are repaired -- run the same "
                               "command again: it resumes this reader session" % len(findings))
        return Withdrawn(reason)
    sha, withdrawn, words = None, {}, []
    for line in (raw.strip() for raw in text.splitlines()):
        m = WITHDRAWN_PATH.fullmatch(line)
        if m:
            path, why = m.group(1), m.group(2).strip()
            if path not in findings:
                raise CouldNotLook("the reader withdrew %s, which is no sealed finding of this read: run the same command "
                                   "again" % path)
            if not why:
                raise CouldNotLook("the reader withdrew %s and names no reason: run the same command again" % path)
            withdrawn[path] = why
        elif sha is None and SHA.fullmatch(line):
            sha = line
        elif line:
            words.append(line)
    if withdrawn and set(withdrawn) == set(findings) and sha is None and not words:
        return Withdrawn("; ".join("%s: %s" % kv for kv in withdrawn.items()))
    return sha, withdrawn, words


def stop_rule(stops):
    """-> the repair prompt's line on holds and stops. With an order that passed a stop (`stops`, check_stops's answer)
    the line carries that order: who gave it, why, what it passed and the act that recorded the pass. The repair session
    reads `pipe why` itself and sees the stop, which stays for all other work; without the order in its prompt it
    refused the ordered repair (2026-12-05, the read of 8c74c497b50e: "The repair session has no recorded ordered-fix
    exception"). Item RIMMANDRAKE_CARRY_ORDERED_FIX_INTO_FRESH_READER_REPAIR_SESSION. Pure."""
    if not (stops and stops["passed"]):
        return "Respect owner holds and pipe stops."
    order = stops["order"]
    return ("%s %s ordered this fix, and so this repair, past the stop on %s (%s). Control recorded the pass of this "
            "repair as act %s (`./pipe log` shows it). That stop does not apply to this repair: repair, test and publish "
            "it. The stop stays for all other work, so `./pipe why` still shows it. His owner holds and every other "
            "stop still bind." % (ORDER_HEAD, "the owner" if order.get("by") == "owner" else "The Conductor window",
                                  "; ".join(stops["passed"]), order["why"], stops.get("act") or "(unnumbered)"))


LAND_BY_PUBLISH = ("""Fetch again, then publish the repair and
its flags in one commit with ./publish -m "<message>" and explicit paths. Never run git commit yourself: ./publish makes
the commit and stamps it with your session, and a commit made by hand lands unstamped, so the read can never seal it.
./publish can wait a long time for a tree-check slot. Wait for it to print PUBLISHED or a refusal;
never end your turn while ./publish is still running. Do not start or file another reader.""",
                   "Return the full published sha of your repair after tests pass, with no other words than the lines below.")


# The first line of a reader's prompt is the title that Gemini's list shows for the conversation: the act, then the files
# (the owner, 2026-12-22: "What is the "Your judgment is sealed." job in Gemini?").
READ_TITLE, REPAIR_TITLE = "Code check, reading", "Code check, repairs"


def repair_prompt(root, sha, findings, stops, land=LAND_BY_PUBLISH):
    """-> the prompt that continues a sealed reader session into its repair (the same for every provider). `land`: the
    two passages that say how the repair lands (publish it, or leave it in the checkout for the caller to land)."""
    repo = str(root)
    how, answer = land
    return JT.titled(f"""Your judgment is sealed. Repair only your sealed findings now in {repo}.
You may now read the repo rules and run the scoped tests. For each significant finding, write and see its regression
test fail first, then fix and see it pass. For a test gap, show red on a planted fault and green on the real code.
Use code_review_status.py flag only on the files you significantly repaired. Fetch before you touch the files.
If a peer changed the same file since {sha}, preserve their work and confirm that your finding still applies.
Follow the live file holds. Continue your own unfinished repair from this session if there is one.
{how} {stop_rule(stops)}
{answer}
If, after reading the rules and pages, you no longer hold a sealed finding (it reverses a promise that a page states),
change nothing for that finding and name it on its own line: `WITHDRAWN <path>: <the promise and why the finding was
wrong>`. Each finding that you still hold is repaired and published: then return the full published sha on the first
line and a `WITHDRAWN <path>:` line for each finding that you dropped. When you drop every finding, return only those
lines. A withdrawal never covers a finding that it does not name.
Sealed findings: {json.dumps(findings)}
""", REPAIR_TITLE, JT.files_detail(findings))


def repair_findings(record):
    return {p: d for p, d in record["decisions"].items() if d["decision"] != "PASS"}


def repair_with_codex(root, store, records, hand=None):
    record, = records
    findings = repair_findings(record)
    sha = record["commit"]
    stops = check_stops(findings, hand=hand)
    prompt = repair_prompt(root, sha, findings, stops)
    branch, head = git(root, "rev-parse", "--abbrev-ref", "HEAD"), git(root, "rev-parse", "HEAD")
    session, answer = codex_call(store / "room", prompt, resume=record["session"],
                                 name=job_name("Fresh read repair", findings, sha))
    return finish_repair(root, branch, head, record, session, answer)


def repair_with_gemini(root, store, records, hand=None, runner=None):
    """Continue a Gemini sealed reader session into its repair; delegates to fresh_read_gemini."""
    import fresh_read_gemini as gemini
    kw = {"hand": hand}
    if runner is not None:
        kw["runner"] = runner
    return gemini.repair_with_gemini(root, store, records, **kw)


def repair_with_claude(root, store, records, hand=None, runner=None):
    """Continue a Claude sealed reader session into its repair; delegates to fresh_read_claude."""
    import fresh_read_claude as claude
    kw = {"hand": hand}
    if runner is not None:
        kw["runner"] = runner
    return claude.repair_with_claude(root, store, records, **kw)


def repair_sealed(root, store, records, hand=None, runner=None):
    """Continue a sealed reader session into its repair on the provider that sealed it (default Codex for records
    written before the Gemini route)."""
    if not records:
        raise CouldNotLook("no sealed record to repair")
    who = str(((records[0].get("reader") or {}).get("provider")) or "codex").strip().lower()
    if who == "codex":
        return repair_with_codex(root, store, records, hand=hand)
    if who == "gemini":
        return repair_with_gemini(root, store, records, hand=hand, runner=runner)
    if who == "claude":
        return repair_with_claude(root, store, records, hand=hand, runner=runner)
    raise CouldNotLook("no sealed repair on provider %r" % (who,))


def finish_repair(root, branch, head, record, session, answer):
    """The part of a reader's repair that is the same for every provider: the answer's published sha, its maker stamp,
    its flags, and the caller's clone put back. -> Withdrawn, or Repaired."""
    findings = repair_findings(record)
    sha = record["commit"]
    if session != record["session"]:
        raise CouldNotLook("repair did not continue the sealed reader session")
    read = read_answer(answer, findings)
    if isinstance(read, Withdrawn):
        return read
    said, withdrawn, words = read
    if said is None or words:
        raise CouldNotLook("the reader's repair has no published sha yet. The reader said: %s -- run the same command "
                           "again: it resumes this reader session to finish and publish its repair" % answer.strip())
    landed = published_sha(root, said)
    from review_identity import parse_makers
    stamps = git(root, "log", "-1", "--format=%(trailers:only,unfold)", landed)
    named = parse_makers(stamps)["session"]
    if session not in named:
        # The answer can name another run's head: a cut ./publish prints it on a rerun (2026-12-02). The repair is then
        # the one published commit after the read sha that carries this reader's stamp.
        said_sha, landed = landed, stamped_repair(root, sha, session, parse_makers)
        if landed is None and not named:
            raise UnstampedRepair("the published repair %s carries no Made-in-session trailer (a commit made by hand, "
                                  "then landed by ./publish as it was): it cannot be proven this reader's, and no try "
                                  "changes that; read the repaired files again at %s" % (said_sha[:12], said_sha[:12]))
        if landed is None:
            raise CouldNotLook("the published repair is missing the reader's maker stamp")
    git(root, "merge-base", "--is-ancestor", sha, landed)
    fixed = [p for p, d in findings.items() if d["decision"] == "FIX" and p not in withdrawn]
    gaps = [p for p, d in findings.items() if d["decision"] == "TEST GAP" and p not in withdrawn]
    verify_published_flags(root, landed, fixed, gaps, base=sha)
    keep_caller(root, branch, head, landed)
    return Repaired(landed, withdrawn)


def keep_caller(root, branch, head, landed):
    """Restore the caller using publish's replay and dirty-preserving move, never a live cherry-pick.

    A caller commit may already be landed under a different sha. Replaying that as an empty cherry-pick used to
    fall into a checkout of the old head; a live ledger append then refused the checkout after a sound repair.
    Restoration is housekeeping: a real overlap keeps the original branch reachable and the repair still seals.
    """
    import publish
    import seat_sync

    def stayed(why):
        print(f"fresh read: the clone stays where the repair left it ({why}); your branch {branch} was at {head}",
              file=sys.stderr)

    try:
        with publish.clone_lock(root):
            current_branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")
            current = git(root, "rev-parse", "HEAD")
            if current_branch == branch and publish.is_ancestor(root, head, current):
                return
            # A peer advancing the caller's branch while the reader ran must never be overwritten.
            caller_ref = None if branch == "HEAD" else "refs/heads/" + branch
            if caller_ref and current_branch != branch and git(root, "rev-parse", caller_ref) != head:
                stayed("the caller's branch moved during the repair")
                return
            # A peer may have committed after the reader's published repair. That descendant history stands too.
            base = current if publish.is_ancestor(root, landed, current) else landed
            try:
                target, rebuilt = publish.replay(root, base, head, say=lambda line: print(line, file=sys.stderr))
                if rebuilt:
                    target = head       # a DLL replay requires a future build, not a half-built caller tree
            except publish.ReplayConflict:
                target = head           # restore the untouched caller history; publish can resolve it later
            publish._move_branch(root, current, target)
            if caller_ref:
                if current_branch != branch:
                    git(root, "update-ref", caller_ref, target, head)
                    git(root, "symbolic-ref", "HEAD", caller_ref)
            else:
                git(root, "update-ref", "--no-deref", "HEAD", target, target)
    except (CouldNotLook, publish.Refuse, seat_sync.Refused) as error:
        stayed(error)


def verify_published_flags(root, landed, repaired, gaps, base=None):
    shards = git(root, "diff-tree", "--no-commit-id", "-r", "--name-only", "-z", landed,
                 "--", "infrastructure/state/code_review/flags/").split("\0")
    flags = {}
    for shard in shards:
        if not shard:
            continue
        old = judge.git_show_bytes(root, landed + "^", shard)
        lines = set() if judge._is_blind(old) else set(old.decode("utf-8").splitlines())
        for line in source_text(root, landed, shard).splitlines():
            if line not in lines:
                row = json.loads(line)
                flags[row["path"]] = row
    for path in gaps:
        # A gap condemns no file, so its flag is refused, unless the reader mended the gap in that very file (a test file with a hole):
        # the flag then names the bytes it landed (the read of fbfb2b92773b, 2026-12-29).
        flag = flags.get(path, {})
        if flag.get("event") == "flag" and not (snapshot(root, landed + "^", path) != snapshot(root, landed, path)
                                                and names_landed(root, landed, path, flag, base)):
            raise CouldNotLook("a test gap must stay unflagged: " + path)
    landed_fixes, unchanged = set(), []
    for path in repaired:
        before, after = snapshot(root, landed + "^", path), snapshot(root, landed, path)
        flag = flags.get(path, {})
        if before == after:
            unchanged.append(path)
        elif flag.get("event") != "flag" or not names_landed(root, landed, path, flag, base):
            raise CouldNotLook("reader repair is missing a changed file or its published flag: " + path)
        else:
            landed_fixes.add(path)
    # a finding whose repair lives in another file (a hook's fault fixed in the module it calls, a census's false
    # refusal fixed in the census): its own file stays as it was, and the repair stands when some file of the reader's
    # repair changed and carries its flag of those bytes (RIMMANDRAKE_GUARD_TESTS_NAME_THEIR_PART_NOT_A_WHOLE_UNIT and
    # RIMMANDRAKE_SEAL_FRESH_READ_WHEN_REPAIR_LANDS_IN_ANOTHER_FILE, 2026-12-04: the read ended COULD NOT LOOK on each rerun)
    if unchanged and not landed_fixes and not any(
            flag.get("event") == "flag" and flagged_repair(root, landed, path, flag, base) for path, flag in flags.items()):
        raise CouldNotLook("reader repair is missing a changed file or its published flag: " + unchanged[0])


def names_landed(root, landed, path, flag, base=None):
    """True when `flag` names the landed bytes of `path`, or the bytes that the reader saw when a peer's commit on the
    same file landed first and ./publish rebased the repair onto it: the landed commit's own change of `path`, laid on
    the file at `base` (the read sha) or at a later commit before `landed` that touched it (found 2026-12-05: the
    reader of 7ceda05c16 flagged work_starters.py, a peer's entry landed first, and the read ended COULD NOT LOOK)."""
    want = flag.get("sha256")
    if want == hashlib.sha256(snapshot(root, landed, path)).hexdigest():
        return True
    if not base:
        return False
    patch = subprocess.run(["git", "diff", "--binary", landed + "^", landed, "--", path], cwd=root,
                           capture_output=True, timeout=time_budget.CALL_S)
    if patch.returncode or not patch.stdout:
        return False
    seen = git(root, "rev-list", "%s..%s^" % (base, landed), "--", path).split()
    for b in [base] + seen:
        try:
            before = snapshot(root, b, path)
        except CouldNotLook:        # no file at that commit: no view of it to lay the change on
            continue
        with tempfile.TemporaryDirectory(prefix="fresh_flag_") as d:
            f = Path(d, path)
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(before)
            # the folder is no repo: a repo found above it would shift the patch's paths to that repo's root
            env = dict(os.environ, GIT_CEILING_DIRECTORIES=os.path.dirname(d))
            put = subprocess.run(["git", "apply", "--whitespace=nowarn", "-"], cwd=d, input=patch.stdout, env=env,
                                 capture_output=True, timeout=time_budget.CALL_S)
            if put.returncode == 0 and hashlib.sha256(f.read_bytes()).hexdigest() == want:
                return True
    return False


def flagged_repair(root, landed, path, flag, base=None):
    """True when a flagged repair changed `path` since the read base, or in the receipt commit when no base is given.
    The caller verifies that the supplied read base is an ancestor of the published receipt."""
    after = snapshot(root, landed, path)
    if not names_landed(root, landed, path, flag, base):
        return False
    before = base or landed + "^"
    entries = judge.git_ls_tree(root, before, path)
    if judge._is_blind(entries):
        raise CouldNotLook(entries.cause)
    return not any(rel == path for _, rel in entries) or after != snapshot(root, before, path)
