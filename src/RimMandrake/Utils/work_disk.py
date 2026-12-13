#!/usr/bin/env python3
"""work_disk.py - the one place that decides which disk a job type's trees go to.

Page: design/specs/2026-12-11-stevedesktop-two-disks/boundary.md. Readings: measurements.md beside it.
Line RIMMANDRAKE_STEVEDESKTOP_TWO_DISKS_MEASURE_THEN_PLACE.

A machine with two Linux disks names its large one in RM_BIG_ROOT and the job types that live there in RM_BIG_KINDS
(a comma list of KINDS); SteveDesktop sets both in infrastructure/stevedesktop/testcentre_env.sh. A machine with no
RM_BIG_ROOT has one root (FAST_ROOT, ~/rm), and every kind reads it, as before.

    work_disk.py show       each kind, its root and why; the big root's state

Exit: 0; 3 could not look (the big root is set and unusable).
"""
import json
import os
import sys
from pathlib import Path

FAST_ROOT = Path(os.environ.get("RM_FAST_ROOT") or os.path.expanduser("~/rm"))
BIG_ROOT_ENV = "RM_BIG_ROOT"
BIG_KINDS_ENV = "RM_BIG_KINDS"
# helper: the pool clone of a detached run that is no mod run (a slim clone); mod: the pool clone of a mod run (a full
# clone: a build, a deploy, an in-game visit); scratch: a worker's scratch trees (scratch_clone.scratch_root()).
KINDS = ("helper", "mod", "scratch")


class UnknownKind(ValueError):
    """A kind that is not one of KINDS: refused by name, never a quiet default."""


def _dev(path):
    """-> the device of the filesystem that holds `path` (its nearest existing parent). The tests patch only this."""
    p = Path(path)
    while not p.exists() and p != p.parent:
        p = p.parent
    return os.stat(p).st_dev


def big_root():
    """-> (Path, None) when the machine names a usable large volume; (None, why) when it names none or an unusable one.
    Usable: an existing directory on another filesystem than FAST_ROOT."""
    raw = os.environ.get(BIG_ROOT_ENV, "").strip()
    if not raw:
        return None, "no %s on this machine" % BIG_ROOT_ENV
    p = Path(raw)
    if not p.is_dir():
        return None, "%s=%s is not a directory" % (BIG_ROOT_ENV, raw)
    try:
        if _dev(p) == _dev(FAST_ROOT):
            return None, "%s=%s is on the same filesystem as %s" % (BIG_ROOT_ENV, raw, FAST_ROOT)
    except OSError as e:
        return None, "%s=%s cannot be read: %s" % (BIG_ROOT_ENV, raw, e)
    return p, None


def big_kinds():
    """-> the kinds the machine puts on its large volume (RM_BIG_KINDS), in KINDS order. A name not in KINDS raises."""
    names = [k.strip() for k in os.environ.get(BIG_KINDS_ENV, "").split(",") if k.strip()]
    bad = [k for k in names if k not in KINDS]
    if bad:
        raise UnknownKind("%s names %s; the kinds are %s" % (BIG_KINDS_ENV, ", ".join(bad), ", ".join(KINDS)))
    return [k for k in KINDS if k in names]


def root_for(kind, fast=None):
    """-> the root that a tree of `kind` goes under: the big root when the kind is on its list and the big root is
    usable, else `fast` (default FAST_ROOT)."""
    if kind not in KINDS:
        raise UnknownKind("kind %r; the kinds are %s" % (kind, ", ".join(KINDS)))
    fast = Path(fast) if fast is not None else FAST_ROOT
    if not os.environ.get(BIG_ROOT_ENV, "").strip() or kind not in big_kinds():
        return fast
    big, _why = big_root()
    return big if big is not None else fast


def disk_of(path):
    """-> ("large" | "fast", None) for a path under the big root (when usable) or under FAST_ROOT, else (None, why).
    The one rule that says which disk a clone path is on (run_speed.py reads it; page
    design/specs/2026-12-11-run-speed-record/boundary.md, a-row-reads-its-disk-from-the-clone-path)."""
    if not str(path or "").strip():
        return None, "no path"
    p = Path(os.path.abspath(str(path)))
    big, _why = big_root()
    if big is not None and p.is_relative_to(Path(os.path.abspath(str(big)))):
        return "large", None
    if p.is_relative_to(Path(os.path.abspath(str(FAST_ROOT)))):
        return "fast", None
    return None, "the path %s is under neither the fast root %s nor a usable big root" % (p, FAST_ROOT)


# What each machine's volumes stood on, and when that changed: host (lower case) -> {change_at, media: {volume: (before, after)}}.
# A volume is the folder name of a root (`rm` is FAST_ROOT, `rmbig` is RM_BIG_ROOT on SteveDesktop). SteveDesktop: `rm` is
# an 80 GB file on the NVMe throughout; `rmbig` stood on the hard disk until 11:25 PM PST 2026-12-12 (= 2026-12-13T07:25:00Z,
# the moment testcentre_env.sh named the new volume) and is a 300 GB file on the NVMe since (line
# RIMMANDRAKE_RECONFIGURE_STEVEDESKTOP_DISKS_TO_STUDY_PICK_A, rows 2.2 to 2.4). A machine or volume not named here has no
# record of its disk: its medium reads UNMEASURED, never a guess (run_speed.py reads these).
HOST_DISKS = {"stevedesktop": {"change_at": 1797146700.0, "media": {"rm": ("ssd", "ssd"), "rmbig": ("hdd", "ssd")}}}


def volume_of(path):
    """-> (the folder name of the root that holds `path`, None), or (None, why). The root is the big root when usable, else
    FAST_ROOT; the same rule as disk_of."""
    if not str(path or "").strip():
        return None, "no path"
    p = Path(os.path.abspath(str(path)))
    big, _why = big_root()
    for root in ([big] if big is not None else []) + [FAST_ROOT]:
        r = Path(os.path.abspath(str(root)))
        if p.is_relative_to(r):
            return r.name, None
    return None, "the path %s is under neither the fast root %s nor a usable big root" % (p, FAST_ROOT)


def _started_num(started):
    return float(started) if isinstance(started, (int, float)) and not isinstance(started, bool) else None


def layout_of(host, started):
    """-> ("before" | "after", None) by `started` against the host's recorded disk change, or (None, why)."""
    h = HOST_DISKS.get(str(host or "").strip().lower())
    if h is None:
        return None, "no disk change is recorded for %s" % (host or "no host")
    t = _started_num(started)
    if t is None:
        return None, "the run has no start time"
    return ("before" if t < h["change_at"] else "after"), None


def medium_of(host, volume, started):
    """-> ("ssd" | "hdd", None) for the volume of that host when the run began, or (None, why)."""
    h = HOST_DISKS.get(str(host or "").strip().lower())
    if h is None:
        return None, "no record of the kind of disk under %s" % (host or "no host")
    pair = h["media"].get(volume)
    if pair is None:
        return None, "no record of the kind of disk under volume %s of %s" % (volume, host)
    lay, why = layout_of(host, started)
    if lay is None:
        return None, why
    return (pair[0] if lay == "before" else pair[1]), None


def big_pool():
    """-> <big root>/runs when the big root is usable, else None. Read by every enumeration of pool clones, whether or not
    a kind is on the list now: a clone made there while a kind was on stays seen after the kind is switched off."""
    big, _why = big_root()
    return big / "runs" if big is not None else None


def scratch_roots():
    """-> every folder of workers' scratch trees, to judge whether a path is one: RM_SCRATCH_ROOT alone when set (a run
    or a test that names its own), else <FAST_ROOT>/scratch and, when the big root is usable, <big root>/scratch. A
    clone made there while `scratch` was on the list stays a scratch clone after it is switched off."""
    if os.environ.get("RM_SCRATCH_ROOT"):
        return [Path(os.environ["RM_SCRATCH_ROOT"])]
    big, _why = big_root()
    return [FAST_ROOT / "scratch"] + ([big / "scratch"] if big is not None else [])


def reading():
    big, why = big_root()
    try:
        kinds, kerr = big_kinds(), None
    except UnknownKind as e:
        kinds, kerr = [], str(e)
    rows = {}
    for k in KINDS:
        try:
            rows[k] = str(root_for(k))
        except UnknownKind as e:
            rows[k] = "refused: %s" % e
    return {"fast_root": str(FAST_ROOT), "big_root": str(big) if big else None, "big_root_why": why,
            "big_kinds": kinds, "big_kinds_error": kerr, "root_of": rows}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] not in (["show"], []):
        print(__doc__)
        return 2
    r = reading()
    print(json.dumps(r, indent=1))
    configured = bool(os.environ.get(BIG_ROOT_ENV, "").strip())
    return 3 if (configured and r["big_root"] is None) or r["big_kinds_error"] else 0


if __name__ == "__main__":
    sys.exit(main())
