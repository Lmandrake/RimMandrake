#!/usr/bin/env python3
"""selftest_modset_builder_mods_tier.py -- a tier named by its mods (LIGHTSPEED_REWIRE_ROUND_AS_TESTQ_CLIENT).

Relentless sends every live-proof clause with no live-tier line to SteveDesktop as a testq job of profile
tier:mods__<tokens> (proof_lines.mods_tier writes the name); the worker resolves that name here, at the job's
source_sha. What must hold, offline, on a fake installed map:
  - the name round-trips: proof_lines.mods_tier(pids) -> modset_builder.tier_def(name, installed) wants the
    bridge, Gimme Some Slack and exactly those pids; `mods__base` wants the base alone;
  - resolve_tier closes it over dependencies and all five DLC, and refuses nothing on a clean map;
  - a token no installed mod spells stays as written, so resolve_tier reports it missing (never a quieter list); a
    token two installed packageIds spell raises; a malformed or overlong name is no tier;
  - the two sides agree on prefix, base name, always-loaded mods and the length cap; the marker the round greps for
    at a build's sha is the name modset_builder defines;
  - testq.tier_problem and tier_load accept a mods__ name; --tier accepts one.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "testq"))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
import modset_builder as MB           # noqa: E402
import proof_lines as LR    # noqa: E402

FAILS = []


def ok(cond, msg):
    print(("ok    " if cond else "FAIL  ") + msg)
    if not cond:
        FAILS.append(msg)


def rec(pid, deps=()):
    return {"packageId": pid, "name": pid, "deps": list(deps), "after": [], "before": [], "dir": "/x/" + pid}


def installed():
    m = {p: rec(p) for p in ("ludeon.rimworld",) + MB.DLC_IDS + (MB.HARMONY, MB.BRIDGE)}
    m["mandrake.rm.gimmesomeslack"] = rec("mandrake.rm.gimmesomeslack", [MB.HARMONY])
    m["mandrake.rm.flowworks"] = rec("mandrake.rm.flowworks", [MB.HARMONY, "mandrake.rm.gimmesomeslack"])
    m["mandrake.rm.dep_one"] = rec("mandrake.rm.dep_one")
    m["mandrake.rut.graffiti"] = rec("mandrake.rut.graffiti", ["mandrake.rm.dep_one"])
    m["7f.alienworlds"] = rec("7f.alienworlds")
    return m


def t_round_trip():
    inst = installed()
    pids = ["mandrake.rut.graffiti", "mandrake.rm.flowworks", "7f.alienworlds", "brrainz.rimbridgeserver"]
    name, why = LR.mods_tier(pids)
    ok(name == "mods__7f_alienworlds__mandrake_rm_flowworks__mandrake_rut_graffiti" and why is None,
       "mods_tier sorts, drops the always-loaded, dots become _: %s %s" % (name, why))
    ok(LR.mods_tier(list(reversed(pids)))[0] == name, "the name does not depend on order (one train per mod set)")
    t = MB.tier_def(name, inst)
    ok(t and set(t["want"]) == set(MB.MODS_TIER_ALWAYS) | set(pids) and t["dlc"],
       "tier_def decodes it back: %s" % (t or {}).get("want"))
    ordered, missing, refusals = MB.resolve_tier(name, inst)
    ok(not missing and not refusals and all(d in ordered for d in MB.DLC_IDS) and "mandrake.rm.dep_one" in ordered
       and MB.HARMONY in ordered, "resolve_tier: closure, all five DLC, no refusal: %s %s %s" % (ordered, missing, refusals))
    base, _ = LR.mods_tier(["brrainz.rimbridgeserver", "Mandrake.RM.GimmeSomeSlack"])
    ok(base == MB.MODS_TIER_BASE == "mods__base" and set(MB.tier_def(base, inst)["want"]) == set(MB.MODS_TIER_ALWAYS),
       "only the always-loaded mods: mods__base, the base alone: %s" % base)


def t_refusals():
    inst = installed()
    ordered, missing, _r = MB.resolve_tier("mods__mandrake_rm_flowworks__mandrake_rm_nosuchmod", inst)
    ok("mandrake_rm_nosuchmod" in missing, "an unspelled token is reported missing, not dropped: %s" % missing)
    inst["a.b_c"], inst["a_b.c"] = rec("a.b_c"), rec("a_b.c")
    try:
        MB.tier_def("mods__a_b_c", inst)
        ok(False, "an ambiguous token raises")
    except ValueError as e:
        ok("2 installed" in str(e), "an ambiguous token raises: %s" % e)
    for bad in ("mods__", "mods__a___b", "mods__A_b", "mods___x", "mods__" + "x" * 200, "nope", "mods_x"):
        ok(MB.tier_def(bad) is None, "no tier: %r" % bad[:40])
    ok(LR.mods_tier(["bad pid"])[0] is None and LR.mods_tier(["a__b.c"])[0] is None,
       "a packageId with no clean token is refused by name")
    ok(LR.mods_tier(["mandrake.rm.m%03d" % i for i in range(20)])[0] is None, "an overlong name is refused")
    ok(MB.tier_def("gimmesomeslack") is MB.TIERS["gimmesomeslack"], "a TIERS key is still its own record")


def t_sides_agree():
    ok(LR.MODS_TIER == MB.MODS_TIER_PREFIX and LR.MODS_TIER_BASE == MB.MODS_TIER_BASE
       and tuple(LR.MODS_TIER_ALWAYS) == tuple(MB.MODS_TIER_ALWAYS) and LR.MODS_TIER_MAX == MB.MODS_TIER_MAX,
       "proof_lines and modset_builder agree on the mods__ form")
    ok(hasattr(MB, LR.MODS_TIER_MARK), "the marker the round reads at a build's sha (%s) is modset_builder's" % LR.MODS_TIER_MARK)
    import testq
    import tier_load
    ok(testq.tier_problem("mods__mandrake_rm_flowworks") is None and testq.tier_problem("mods__A") is not None,
       "testq accepts a mods__ tier at submit and refuses a malformed one")
    ok("tier_def(tier) is None" in open(tier_load.__file__, encoding="utf-8").read(),
       "tier_load measures a mods__ tier instead of calling it unknown")
    ok(MB.tier_arg("mods__base") == "mods__base", "--tier takes a mods__ name")


def t_cherry_picker():
    """Every tier carries Cherry Picker when it is installed, so the full list's cut beasts stay cut
    (RIMMANDRAKE_KEEP_CUT_BEASTS_OFF_TEST_TIERS); not installed is no quieter list: it is simply absent here, and
    tier_cut_creature_check.py reads the tier red."""
    inst = {p: {"packageId": p, "deps": [], "after": [], "before": [], "dir": "x"} for p in (MB.CORE, MB.HARMONY, MB.CHERRY)}
    pids, _, _ = MB.resolve_tier("mods__base", inst)
    ok(MB.CHERRY in [p.lower() for p in pids], "a tier on a map that has Cherry Picker loads it (%s)" % pids)
    del inst[MB.CHERRY]
    pids, _, _ = MB.resolve_tier("mods__base", inst)
    ok(MB.CHERRY not in [p.lower() for p in pids], "a map without Cherry Picker does not invent it")


def t_scan_read_once_per_process():
    """One process scans the install folders once: a second scan() of the same folders reads no About.xml again
    (2026-11-25: `maturation.py next FlowWorks` scanned the Windows Mods folder 5 times, about 11 s each). A scan that met
    an About.xml it could not parse is not kept, so the next scan reads again."""
    import tempfile
    import shutil
    root = tempfile.mkdtemp(prefix="mb_scan_once_")
    was = (MB.DATA, MB.WORKSHOP, MB.LOCAL_MODS, MB.read_about)
    try:
        for d, body in (("A", "<ModMetaData><packageId>t.a</packageId></ModMetaData>"),
                        ("B", "<ModMetaData><packageId>t.b</packageId></ModMetaData>")):
            os.makedirs(os.path.join(root, d, "About"))
            with open(os.path.join(root, d, "About", "About.xml"), "w") as f:
                f.write(body)
        MB.DATA, MB.WORKSHOP, MB.LOCAL_MODS = os.path.join(root, "none1"), os.path.join(root, "none2"), root
        reads = []
        real = was[3]
        MB.read_about = lambda path: (reads.append(path), real(path))[1]
        MB.SCAN_SEEN.clear() if hasattr(MB, "SCAN_SEEN") else None
        a = MB.scan(keep=True)
        n1 = len(reads)
        b = MB.scan(keep=True)
        ok(sorted(a) == ["t.a", "t.b"] == sorted(b) and n1 == 2 and len(reads) == 2,
           "scan-read-once-per-process: a second kept scan of the same folders reads no About.xml again (%d then %d)"
           % (n1, len(reads) - n1))
        b["t.zz"] = {}
        ok("t.zz" not in MB.scan(keep=True), "scan-read-once-per-process: a caller that adds to its map does not "
           "change the next")
        k0 = len(reads)
        MB.scan()
        ok(len(reads) - k0 == 2, "scan-read-once-per-process: the default scan reads the folders again (a worker that "
           "deploys and then scans sees the deploy)")
        with open(os.path.join(root, "B", "About", "About.xml"), "w") as f:
            f.write("<ModMetaData><packageId>t.b")
        MB.SCAN_SEEN.clear() if hasattr(MB, "SCAN_SEEN") else None
        MB.SCAN_BASE_SEEN.clear() if hasattr(MB, "SCAN_BASE_SEEN") else None
        MB.scan(keep=True)
        k = len(reads)
        MB.scan(keep=True)
        ok(len(reads) - k == 2, "scan-read-once-per-process: a scan that met an unparseable About.xml is read again")
    finally:
        MB.DATA, MB.WORKSHOP, MB.LOCAL_MODS, MB.read_about = was
        MB.SCAN_SEEN.clear() if hasattr(MB, "SCAN_SEEN") else None
        shutil.rmtree(root, ignore_errors=True)


def t_scan_shares_folders():
    """Two kept scans that differ only in the local Mods folder (ArchBig's and ArchSmall's) read the shared DLC and
    workshop folders once (2026-11-28: one pipeline tick read the 1,268 workshop About.xml twice, 24 s of a 60 s tick).
    The first folder that holds a packageId still wins, in the order DLC, workshop, local; a folder that met an
    unparseable About.xml is read again, and the clean folders are not."""
    import tempfile
    import shutil
    root = tempfile.mkdtemp(prefix="mb_scan_share_")
    was = (MB.DATA, MB.WORKSHOP, MB.LOCAL_MODS, MB.read_about)

    def put(base, d, pid, name=None):
        os.makedirs(os.path.join(root, base, d, "About"), exist_ok=True)
        with open(os.path.join(root, base, d, "About", "About.xml"), "w") as f:
            f.write("<ModMetaData><packageId>%s</packageId><name>%s</name>%s</ModMetaData>" % (
                pid, name or pid, "<modDependencies><li><packageId>t.core</packageId></li></modDependencies>"
                if pid == "t.w1" else ""))
    try:
        put("data", "Core", "t.core")
        put("ws", "1", "t.w1")
        put("ws", "2", "t.shared", "from workshop")
        put("big", "L1", "t.big")
        put("big", "L2", "t.shared", "from big")
        put("small", "S1", "t.small")
        MB.DATA, MB.WORKSHOP, MB.LOCAL_MODS = (os.path.join(root, x) for x in ("data", "ws", "big"))
        reads = []
        real = was[3]
        MB.read_about = lambda path: (reads.append(path), real(path))[1]
        MB.SCAN_SEEN.clear()
        MB.SCAN_BASE_SEEN.clear() if hasattr(MB, "SCAN_BASE_SEEN") else None
        a = MB.scan(keep=True)
        n1 = len(reads)
        a["t.w1"]["deps"].clear()
        ok(MB.scan(keep=True)["t.w1"]["deps"] == ["t.core"],
           "scan-read-once-per-process: mutating returned dependencies leaves the kept scan intact")
        b = MB.scan(os.path.join(root, "small"), keep=True)
        ok(b["t.w1"]["deps"] == ["t.core"],
           "scan-shares-folders: mutating returned dependencies leaves the shared workshop scan intact")
        second = [os.path.relpath(p, root).split(os.sep)[0] for p in reads[n1:]]
        ok(n1 == 5 and second == ["small"],
           "scan-shares-folders: the second install's kept scan reads only its own Mods folder (read %s)" % second)
        ok(sorted(a) == ["t.big", "t.core", "t.shared", "t.w1"] and sorted(b) == ["t.core", "t.shared", "t.small", "t.w1"],
           "scan-shares-folders: each scan holds the DLC, the workshop and its own local mods only (%s; %s)"
           % (sorted(a), sorted(b)))
        ok(a["t.shared"]["name"] == "from workshop" == b["t.shared"]["name"],
           "scan-shares-folders: the workshop's copy of a packageId still wins over a local one")
        b["t.core"]["name"] = "changed by a caller"
        ok(MB.scan(os.path.join(root, "small"), keep=True)["t.core"]["name"] == "t.core",
           "scan-shares-folders: a caller that edits its map does not change the kept one")
        with open(os.path.join(root, "small", "S1", "About", "About.xml"), "w") as f:
            f.write("<ModMetaData><packageId>t.small")
        MB.SCAN_SEEN.clear()
        MB.SCAN_BASE_SEEN.clear() if hasattr(MB, "SCAN_BASE_SEEN") else None
        MB.scan(os.path.join(root, "small"), keep=True)
        k = len(reads)
        MB.scan(os.path.join(root, "small"), keep=True)
        again = [os.path.relpath(p, root).split(os.sep)[0] for p in reads[k:]]
        ok(again == ["small"], "scan-shares-folders: only the folder that met an unparseable About.xml is read again "
           "(read %s)" % again)
    finally:
        MB.DATA, MB.WORKSHOP, MB.LOCAL_MODS, MB.read_about = was
        MB.SCAN_SEEN.clear()
        MB.SCAN_BASE_SEEN.clear() if hasattr(MB, "SCAN_BASE_SEEN") else None
        shutil.rmtree(root, ignore_errors=True)


def main():
    t_cherry_picker()
    t_scan_read_once_per_process()
    t_scan_shares_folders()
    t_round_trip()
    t_refusals()
    t_sides_agree()
    print("selftest_modset_builder_mods_tier: %s" % ("FAIL %d" % len(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
