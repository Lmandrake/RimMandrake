"""Save and return a Conductor job's scratch clone before publishing its receipt."""
import filecmp
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

import clone_park
import run_store


GIT_OPERATIONS = ("rebase-apply", "rebase-merge", "CHERRY_PICK_HEAD", "MERGE_HEAD", "REVERT_HEAD",
                  "sequencer", "index.lock")
# Hang guard for Git and the systemd user manager during return.
READ_TIMEOUT_S = 120  # budget: class=call
# A wedged provider holds a clone and a slot. The Gemini report_cards job ran
# 5 h 55 min on 2026-12-01. See the Conductor jobs boundary.
WHOLE_JOB_HANG_S = 60 * 60 * 60


def working_directory(job):
    """Return the borrowed directory, if the launcher supplied one."""
    cwd = Path(job, "cwd.txt")
    if not cwd.exists():
        return None
    value = cwd.read_text(encoding="utf-8").strip()
    if not value:
        raise ValueError(f"{cwd} needs a working directory")
    return value


def active_job(clone, job):
    units = subprocess.check_output(
        ["systemctl", "--user", "list-units", "rm-codex-job-*", "rm-gemini-job-*", "--all", "--plain",
         "--no-legend", "--no-pager", "--full"], text=True, timeout=READ_TIMEOUT_S, stdin=subprocess.DEVNULL)
    own_groups = Path("/proc/self/cgroup").read_text().splitlines()
    for row in units.splitlines():
        fields = row.split(maxsplit=4)
        unit, _, active, _ = fields[:4]
        if active in ("inactive", "failed"):
            continue
        if any(group.endswith("/" + unit) for group in own_groups):
            continue
        description = fields[4] if len(fields) == 5 else ""
        match = re.fullmatch(r"rm-(?:codex|gemini)-job-(.+)\.service", unit)
        if not match:
            continue
        key = match[1]
        if any(script in description for script in ("run_codex_job.py", "run_gemini_job.py")):
            args = shlex.split(description)
            other_job = Path(args[-1]).resolve()
            if not other_job.is_dir():
                raise RuntimeError(f"cannot read active job {unit} directory {other_job}")
        elif re.fullmatch(r"[a-f0-9]{32}", key) and "codex_lane.py work" in description:
            from whole_jobs import job_root

            other_job = job_root() / key
        else:
            other_job = job.parent / key
        for name in ("cwd.txt", "clone.txt"):
            try:
                other = (other_job / name).read_text(encoding="utf-8").strip()
            except FileNotFoundError:
                continue
            if not other:
                raise RuntimeError(f"cannot read active job {unit} assignment in {other_job / name}")
            if Path(other).resolve() == clone:
                return unit
            break
    return None


def keep_reason(clone, job):
    for marker in GIT_OPERATIONS:
        if (clone / ".git" / marker).exists():
            return f"Git operation in progress ({marker})"
    if unit := active_job(clone, job):
        return f"active job unit {unit}"
    # A process may name a clone on its command line while its cwd is elsewhere.
    name = re.escape(os.fsencode(clone.name))
    named = re.compile(rb"(?<![\w.-])" + name + rb"(?![\w.-])")
    for proc in Path("/proc").glob("[0-9]*"):
        if proc.name == str(os.getpid()):
            continue
        try:
            cwd = os.readlink(proc / "cwd")
            if Path(cwd).is_relative_to(clone):
                return f"process {proc.name} has its working directory in the clone"
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            pass
        try:
            if named.search((proc / "cmdline").read_bytes()):
                return f"process {proc.name} names the clone on its command line"
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            pass
    return None


def git(clone, *args, env=None):
    result = subprocess.run(["git", *args], cwd=clone, env=env, capture_output=True,
                            stdin=subprocess.DEVNULL, timeout=READ_TIMEOUT_S)
    if result.returncode:
        error = result.stderr.decode(errors="replace").strip()
        raise RuntimeError(f"git {args[0]}: {error or result.returncode}")
    return result.stdout


def save_patch(clone, job, saved):
    # Use a separate index so staging the worktree for the patch leaves the worker's index intact.
    with tempfile.TemporaryDirectory(dir=clone / ".git") as git_tmp, tempfile.TemporaryDirectory(dir=job) as job_tmp:
        index = Path(git_tmp, "index")
        shutil.copyfile(clone / ".git/index", index)
        git(clone, "add", "-A", env=dict(os.environ, GIT_INDEX_FILE=str(index)))
        patch = Path(job_tmp, "patch.diff")
        with patch.open("wb") as out:
            run_store.capped_copy(["env", f"GIT_INDEX_FILE={index}", "git", "-C", str(clone), "diff", "--cached",
                                   "--binary", "--no-ext-diff", "--no-textconv", "HEAD"],
                                  out, run_store.BUNDLE_PATCH_MAX, "patch.diff")
        if not patch.stat().st_size:
            return
        target = job / "patch.diff"
        if target.exists() and not filecmp.cmp(target, patch, shallow=False):
            fd, previous = tempfile.mkstemp(dir=job, prefix="patch.previous-", suffix=".diff")
            os.close(fd)
            os.replace(target, previous)
            saved["previous_patch"] = previous
        os.replace(patch, target)
        saved["patch"] = str(target)


def return_clone(clone, job, item=None):
    """-> the receipt: status freed or kept (with the reason), and any bundle and patch paths. `item` names the run
    store's home for the bundle; without it, the job folder's item.txt (a Codex lane job folder has none)."""
    saved = {}
    try:
        path = Path(clone)
        clone = path.resolve()
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils"))
        import work_disk     # the scratch folder on either disk (design/specs/2026-12-11-stevedesktop-two-disks/)
        roots = [r.resolve() for r in work_disk.scratch_roots()]
        if (path.is_symlink() or clone.parent.parent not in roots or not clone.name.startswith("cx-")
                or not (clone / ".git").is_dir() or (clone / ".git").is_symlink() or job.is_relative_to(clone)):
            raise RuntimeError("path is outside the job's scratch clones")
        if why := keep_reason(clone, job):
            raise RuntimeError(why)
        if not (clone / ".git/index").is_file():
            raise RuntimeError("Git index is missing")

        git(clone, "fetch", "--prune", "--no-auto-maintenance", "origin")
        cherry = git(clone, "cherry", "origin/main", "HEAD")
        if why := keep_reason(clone, job):
            raise RuntimeError(why)

        effects = run_store.Effects({}, run_store.Store())
        # The detached-run bundler also saves work on other local refs and work absent from the combined patch.
        item = item or (job / "item.txt").read_text(encoding="utf-8").strip()
        bundle = effects.bundle_clone(item, str(clone), upstream="origin/main")
        if bundle:
            saved["bundle"] = bundle
        if any(line.startswith(b"+ ") for line in cherry.splitlines()):
            if not bundle or not Path(bundle, "commits.bundle").is_file():
                raise RuntimeError("git cherry found unlanded commits and no commit bundle was made")
        if bundle:
            save_patch(clone, job, saved)

        if why := keep_reason(clone, job):
            raise RuntimeError(why)
        # A replay/check clone can still need this clone's objects after the job's own processes exit.
        # Use the reaper's map: an unreadable map keeps the lender, just as an unreadable live-use check does.
        utils = str(Path(__file__).resolve().parent.parent / "Utils")
        if utils not in sys.path:
            sys.path.insert(0, utils)
        import scratch_reap
        borrowers = scratch_reap.Borrows()
        if reasons := borrowers.hold + borrowers.of(clone):
            raise RuntimeError("; ".join(reasons))
        if why := keep_reason(clone, job):
            raise RuntimeError(why)
        if why := clone_park.remove_tree(str(clone)):
            raise RuntimeError(f"removal failed: {why}")
        return dict(saved, status="freed")
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        return dict(saved, status="kept", reason=str(exc))


def filing_refusals_left():
    """-> one line per filing refusal that this job's run did not resolve (filing_gate.run_end_lines, the same lines a
    Claude helper's run end carries), or [] for a job with no unit. A record that cannot be read gives one line, `could not
    look`: never an empty list. Never raises: the return goes on."""
    unit = (os.environ.get("RM_ROLE_UNIT") or "").strip()
    if not unit:
        return []
    try:
        import doorbell
        import filing_gate
        return filing_gate.run_end_lines(unit, doorbell.state_dir())
    except Exception as e:  # noqa: BLE001
        return ["filing refusals: could not look (%s: %s)" % (type(e).__name__, e)]


def finish_job(job, clone, result, *, borrowed):
    job = Path(job).resolve()
    left = filing_refusals_left()
    if left:
        result = dict(result, filing_refusals=left)
    # Make sure the job folder can receive the receipt before removing anything.
    with tempfile.TemporaryDirectory(dir=job) as tmp:
        receipt = Path(tmp, "done.json")
        with receipt.open("w", encoding="utf-8") as out:
            outcome = {"status": "borrowed", "reason": "cwd.txt names the working directory"} if borrowed else return_clone(clone, job)
            json.dump(dict(result, clone=clone, clone_return=outcome), out)
        os.replace(receipt, job / "done.json")


def ended_kept(root):
    """-> [(clone, job folder)] for each ended job under `root` whose own return kept its clone (done.json
    clone_return.status "kept") while the clone still stands, and one line per done.json that cannot be read."""
    found, said = [], []
    for done in sorted(Path(root).glob("*/done.json")):
        try:
            rec = json.loads(done.read_text(encoding="utf-8"))
            ret = rec.get("clone_return") or {}
            clone = rec.get("clone") or ""
        except (OSError, ValueError, AttributeError) as e:
            said.append("ended job %s: could not look (%s: %s)" % (done.parent.name, type(e).__name__, e))
            continue
        if ret.get("status") == "kept" and clone and os.path.isdir(os.path.join(clone, ".git")):
            found.append((clone, done.parent))
    return found, said


def retry_gate(clone, job, borrows):
    """-> why an ended job's kept clone must wait for the reaper, or None when its return may run again now. The reaper's
    24 h guards two dangers: work that exists only in the clone, and a file somebody still reads there. An ended job
    pushes nothing more, so the gate reads them now: any tracked change or any untracked byte (generated art, a sheet
    someone has open) waits (scratch_reap.dirty_files, the reaper's own reading; a 0-byte lock file holds nothing); a
    commit whose patch is not on origin/main after a fetch waits; a live process, a job unit, a Git operation or a
    borrower (the reaper's map) waits."""
    utils = str(Path(__file__).resolve().parent.parent / "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import scratch_reap
    clone = Path(clone).resolve()
    if why := keep_reason(clone, Path(job).resolve()):
        return why
    if reasons := borrows.hold + borrows.of(clone):
        return "; ".join(reasons)
    paths, tracked, _untracked, size, err = scratch_reap.dirty_files(clone)
    if err:
        return err
    if tracked or size:
        return "%d tracked change(s), %d untracked byte(s) in %d path(s)" % (tracked, size, len(paths))
    git(clone, "fetch", "--prune", "--no-auto-maintenance", "origin")
    if any(line.startswith(b"+ ") for line in git(clone, "cherry", "origin/main", "HEAD").splitlines()):
        return "a commit whose patch is not on origin/main"
    return None


def return_ended(jobs=None, returner=None, gate=None, borrows=None):
    """The hourly return sweep's third half: an ended job whose own return kept its clone gets the return again once
    retry_gate reads clean. The job-end return is refused whenever a publish check tree borrows the clone's objects at
    that moment (publish._reuse_kept points a kept tree at the last publishing clone), and nothing tried again: on
    2026-12-13 18 ended Codex clones (about 50 GB) waited 24 h for the reaper while Archmagi stood under its pool floor
    (RIMMANDRAKE_WIN_DISK_ROOM_ON_ARCHMAGI_FLOOR_HIT_ALL_DAY). A freed retry writes its receipt to clone_retry.json in
    the job folder. -> one line per clone; never raises."""
    out = []
    try:
        if jobs is None:
            from whole_jobs import job_root
            jobs, said = ended_kept(job_root())
            out += said
        if not jobs:
            return out
        if gate is None:
            if borrows is None:
                utils = str(Path(__file__).resolve().parent.parent / "Utils")
                if utils not in sys.path:
                    sys.path.insert(0, utils)
                import scratch_reap
                borrows = scratch_reap.Borrows()
            gate = lambda c, j: retry_gate(c, j, borrows)  # noqa: E731
        for clone, job in jobs:
            name = Path(clone).name
            try:
                why = gate(clone, job)
            except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as e:
                why = "the gate could not look: %s: %s" % (type(e).__name__, e)
            if why:
                out.append("ended %s: waits for the reaper (%s)" % (name, why))
                continue
            receipt = (returner or return_clone)(clone, Path(job).resolve())
            if receipt.get("status") == "freed":
                try:
                    (Path(job) / "clone_retry.json").write_text(json.dumps(dict(receipt, clone=str(clone))), encoding="utf-8")
                except OSError:
                    pass
            out.append("ended %s: %s%s" % (name, receipt.get("status"), " (%s)" % receipt["reason"] if receipt.get("reason") else ""))
    except Exception as e:  # noqa: BLE001 - a sweep that cannot look says so; it never stops the sweep before it
        out.append("ended-job sweep could not look: %s: %s" % (type(e).__name__, e))
    return out


def return_strays(stranded=None, returner=None):
    """The hourly return sweep's second half: a Codex scratch clone (cx-*) that holds work no remote has, that nothing has
    touched for an hour and that no live run owns (the pool's own `stranded` reading) gets the same save-then-free return
    as a finished job's clone. A session that committed in its own clone and stopped (a second Codex session landed the
    same fix, 2026-12-07 cx-harness-repair-cause-4c678ad7) left it to ring disk.pool_breach until someone returned it by
    hand (OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL). return_clone keeps the clone, with its reason, on any doubt.
    -> one line per clone; never raises."""
    out = []
    try:
        if stranded is None:
            utils = str(Path(__file__).resolve().parent.parent / "Utils")
            if utils not in sys.path:
                sys.path.insert(0, utils)
            import scratch_clone
            stranded = scratch_clone.scratch_stranded().get("stranded") or []
        for path in stranded:
            name = Path(path).name
            if not name.startswith("cx-"):
                continue
            item = "STRAY_" + re.sub(r"[^A-Z0-9]+", "_", name.upper()).strip("_")
            job = Path(tempfile.mkdtemp(prefix="stray-return-"))
            try:
                receipt = (returner or return_clone)(path, job, item=item)
            finally:
                shutil.rmtree(job, ignore_errors=True)
            out.append("stray %s: %s%s" % (name, receipt.get("status"), " (%s)" % receipt["reason"] if receipt.get("reason") else ""))
    except Exception as e:  # noqa: BLE001 - a sweep that cannot look says so; it never stops the run sweep before it
        out.append("stray sweep could not look: %s: %s" % (type(e).__name__, e))
    return out
