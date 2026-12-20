#!/usr/bin/env python3
"""Swap RimWorld's live mod list between the owner's full list and a minimal test set.

CHECK owns this. The point is that a cold load on the owner's list is ~25 minutes, and
the worldmap bridge work needs many reloads. A minimal list makes a reload cheap.
⚠️ The active count is not written here on purpose — `--status` measures it. Every doc
that hardcoded it (583, 578, 585) was wrong within days of being written.

The owner's stored full list is infrastructure/state/modlists/ModsConfig.FULL.LATEST.xml; --restore puts it back.
Development runs on small lists (owner 2026-11-24: the full list is no longer needed), so a game may stay on one.
--restore --apply refuses a FULL.LATEST that loads Workshop mods that lost the game's RimWorld version
(game_version.list_refusal; --despite-lost "<why>" writes it anyway).

    modlist_swap.py --status
    modlist_swap.py --minimal          # plan only
    modlist_swap.py --minimal --apply
    modlist_swap.py --restore --apply
    modlist_swap.py --enable Graffiti UtinniPatches --apply   # add mods (and their deps) to the live list
    modlist_swap.py --disable oblitus.mylittleplanet --apply  # take mods (and the active mods needing them) off it

--enable is how Relentless's game phase makes the NEXT load hold an item's mods before it spends a game slot
(LIVE_MODLIST_ENFORCE_BEFORE_SLOT: 6 of 28 live runs read "not enabled in ModsConfig" / "not in the running load").
Owner 2026-10-24: the mod list is ours to change. Exit 2 names every mod or dependency it cannot resolve.
--disable is its inverse for a proof that must run on a load LACKING a mod (`live-without:`, a live-toggle's without
side; STAGING_REMOVAL_FIX_ONLY_KNOWS_ADDITION: with only --enable, GENERATOR_MODS_PROVE_INERT_AFTER_CREATION A2 read
UNMEASURED four times on whatever list was up). Core and the DLC never leave (every DLC is assumed).
"""
import argparse, hashlib, os, sys, datetime
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from game_paths import MODS_CONFIG, GAME_DIR  # noqa: E402
from atomic_copy import atomic_copy  # noqa: E402  temp+os.replace; never a bare copy2
import zoom_guard  # noqa: E402  every list we write carries a zoom mod (ZOOM_MOD_ENFORCE_NOT_JUST_ONE_DOOR)

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
LIVE = MODS_CONFIG
STORE = os.path.join(REPO, "infrastructure", "state", "modlists")
FULL = os.path.join(STORE, "ModsConfig.FULL.LATEST.xml")
MINIMAL = os.path.join(STORE, "ModsConfig.MINIMAL.xml")


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 16), b""):
            h.update(b)
    return h.hexdigest()


def mods(p):
    """The active mod ids, in order, or None if the file is missing or unreadable.

    ⚠️ A HALF-WRITTEN OR EMPTY `<li/>` MUST NOT BE A TRACEBACK. RimWorld, RimSort and
    Steam all rewrite this file and none of them tells the others; a torn read used to
    come out of here as `ParseError` or `AttributeError: 'NoneType' has no 'strip'`,
    which reads as a broken tool rather than as "look at your config". None means
    unreadable, and every caller already has a path for that.
    """
    if not os.path.exists(p):
        return None
    try:
        root = ET.parse(p).getroot()
    except (OSError, ET.ParseError):
        return None
    am = root.find("activeMods")
    if am is None:
        return []
    return [li.text.strip() for li in am.findall("li") if li.text and li.text.strip()]


def describe(p, label):
    if not os.path.exists(p):
        return "%-9s MISSING  %s" % (label, p)
    m = mods(p)
    if m is None:
        # Present but unparseable is a different fact from absent, and the difference
        # decides whether you go looking for a deleted file or a truncated one.
        return "%-9s UNREADABLE (present, will not parse)  %s" % (label, p)
    return "%-9s %4d active  md5 %s" % (label, len(m), md5(p))


def body_md5(p):
    """md5 of the list with its <version> text blanked: a stored list and its copy stamped for the game that reads it
    (stamp_live) are the same list, so a swap back archives no new PRESWAP copy of it."""
    import re
    with open(p, "rb") as f:
        return hashlib.md5(re.sub(rb"<version>[^<]*</version>", b"<version></version>", f.read(), count=1)).hexdigest()


def stamp_live(path, have=None):
    """Give the list at `path` the <version> of the game that reads it when its major.minor differs (modset_builder
    .game_version and _major_minor, the rule write_config follows): RimWorld resets a list of another major.minor to
    Core + DLC ("Mods config data is from version 1.6.4871 rev590 while we are running 1.7.5028 rev893. Resetting.",
    Steve1 2026-12-04), and the stored lists (MINIMAL, FULL.LATEST) read 1.6. An unreadable game version keeps the
    stamp. `have` is that game's Version.txt line when the caller has read it (game_instance.launch of a named game);
    else the current game's. -> the version written, or None."""
    import re
    try:
        import modset_builder as MB
        have = have or MB.game_version()
    except Exception as e:  # noqa: BLE001 - the list is written; say loudly that its stamp could not be checked
        print("  version  : COULD NOT LOOK at the game's version (%s: %s): the list keeps its stamp, and a game of "
              "another major.minor resets it" % (type(e).__name__, e))
        return None
    if not have or MB._major_minor(have) is None:
        return None
    with open(path, "rb") as f:
        raw = f.read()
    text = raw.decode("utf-8")
    m = re.search(r"<version>([^<]*)</version>", text)
    if m and MB._major_minor(m.group(1)) == MB._major_minor(have):
        return None
    if m:
        text = text[:m.start(1)] + have + text[m.end(1):]
    else:
        text = re.sub(r"(\s*)<activeMods>", lambda g: "%s<version>%s</version>%s<activeMods>" % (
            g.group(1), have, g.group(1)), text, count=1)
    tmp = path + ".stamp.tmp"
    with open(tmp, "wb") as f:
        f.write(text.encode("utf-8"))
    os.replace(tmp, path)
    return have


def which_is_live():
    """
    Which stored list the live file IS -- by the MOD LIST, not by the bytes.

    🔴 It used to compare md5 of the whole file, and that cried wolf. RimSort
    rewrites ModsConfig.xml with its own formatting every time it saves, so on
    2026-08-20 the live file and FULL.LATEST held the SAME 578 mods in the SAME
    order and still reported "someone edited it" -- measured: same set True,
    order differences 0, different md5. A status line that says the owner's list
    has been tampered with when nothing has changed is worse than no status line,
    because the next real tampering reads as more of the same.

    So: compare activeMods, in order. Byte-identical is reported too, because
    "identical" and "same mods, reformatted" are different facts and the second
    one is the one somebody will want to know about.
    """
    if not os.path.exists(LIVE):
        return "NO LIVE FILE"
    live_ids = mods(LIVE)
    if live_ids is None:
        return "LIVE FILE UNREADABLE"
    for path, name in ((FULL, "FULL"), (MINIMAL, "MINIMAL")):
        if not os.path.exists(path):
            continue
        if mods(path) == live_ids:
            if md5(path) == md5(LIVE):
                return name
            return "%s (same mods and order; file reformatted, e.g. by RimSort)" % name
    return "UNRECOGNISED (neither FULL nor MINIMAL - the MOD LIST differs, not just the bytes)"


def snapshot():
    """
    Archive whatever is live right now before overwriting it -- but only if we
    are not already keeping an identical copy.

    A backup identical to a file we already hold is not a backup. Before this
    check, every single swap stamped a new PRESWAP file unconditionally; five had
    accumulated by 2026-08-20 and md5 proved all five were byte-identical to the
    FULL.LATEST / MINIMAL sitting beside them. They were pure noise, one per swap,
    forever.

    ⚠️ The check is against EVERY .xml already in the store, not just FULL and
    MINIMAL, so a genuinely distinct earlier snapshot still counts as kept. That
    matters: `ModsConfig.FULL.20260819_201527.xml` looked like a duplicate for a
    day and is in fact the only surviving copy of the 578-mod list.
    """
    os.makedirs(STORE, exist_ok=True)
    live_hash = body_md5(LIVE)
    for name in sorted(os.listdir(STORE)):
        if not name.lower().endswith(".xml"):
            continue
        existing = os.path.join(STORE, name)
        if os.path.isfile(existing) and body_md5(existing) == live_hash:
            print("  snapshot : skipped, identical to %s" % name)
            return existing
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = os.path.join(STORE, "ModsConfig.PRESWAP.%s.xml" % stamp)
    n = 1
    while os.path.exists(dst):      # two distinct snapshots in one second must not overwrite each other
        n += 1
        dst = os.path.join(STORE, "ModsConfig.PRESWAP.%s_%d.xml" % (stamp, n))
    # Atomic even here: a half-written archive would be counted as a kept copy by the
    # md5 sweep above on the next swap, and the real backup would then be skipped.
    atomic_copy(LIVE, dst)
    print("  snapshot : %s" % os.path.basename(dst))
    return dst


def swap(src, apply_it):
    if not os.path.exists(src):
        sys.exit("REFUSING: %s does not exist. Build it first." % src)
    src_ids = mods(src)
    if src_ids is None:
        sys.exit("REFUSING: %s will not parse. Do not write it over the live list." % src)
    n_src, n_live = len(src_ids), len(mods(LIVE) or [])
    print("  live now : %d active (%s)" % (n_live, which_is_live()))
    print("  would be : %d active  <- %s" % (n_src, src))
    if not apply_it:
        print("\nplan only. re-run with --apply")
        return
    # ⚠️ `md5(LIVE)` used to be called with no existence check, so a missing config
    # turned --apply into a FileNotFoundError traceback instead of doing the one thing
    # that is obviously right: write the list, with nothing to snapshot.
    if not os.path.exists(LIVE):
        print("\n  no live file to archive — writing %s fresh." % os.path.basename(src))
        arch = "(nothing — there was no live file)"
    elif body_md5(src) == body_md5(LIVE):
        if stamp_live(LIVE):
            print("\nalready the same list. its version stamp now reads the game's.")
        else:
            print("\nalready identical. nothing written.")
        return
    else:
        arch = snapshot()
    atomic_copy(src, LIVE)
    have = stamp_live(LIVE)
    if have:
        print("  version  : %s, the version of the game that reads it (the stored list's stamp would be reset)" % have)
    if zoom_guard.enforce_file(LIVE):
        print("  zoom     : %s added (neither zoom mod was in %s)" % (zoom_guard.ZOOM, os.path.basename(src)))
    print("\n  archived live -> %s" % arch)
    print("  WROTE %s -> live  (%d active)" % (os.path.basename(src), n_src))
    print("  verify: md5 %s" % md5(LIVE))


def restore(apply_it, despite=None):
    """--restore: swap FULL.LATEST in. With --apply, refuses (exit naming the lost mods, nothing written) when FULL.LATEST
    loads a Workshop mod that lost the game's RimWorld version (game_version.list_refusal_here) and no `despite` reason
    is given."""
    if apply_it:
        import game_version
        why = game_version.list_refusal_here(FULL, act="restore")
        if why and not despite:
            sys.exit("REFUSING --restore: %s" % why)
        if why:
            print("  writing FULL.LATEST despite its lost mods (--despite-lost %r): %s" % (despite, why))
    swap(FULL, apply_it)


def about(folder):
    """A mod folder name -> (packageId, [dependency packageIds]) from its About.xml: the deployed copy in the game's Mods
    folder, else the repo source, else (a folder folded into a composed mod) the composed mod's. None when none reads."""
    import deploy_custom_mods as D
    cands = [os.path.join(GAME_DIR, "Mods", folder)]
    try:
        cands.append(D.mod_dirs().get(folder) or "")
        target = (D.folded().get(folder) or (None,))[0]
        if target:
            cands.append(os.path.join(GAME_DIR, "Mods", target))
    except SystemExit:
        pass
    for d in cands:
        try:
            root = ET.parse(os.path.join(d, "About", "About.xml")).getroot()
        except (OSError, ET.ParseError):
            continue
        pid = (root.findtext("packageId") or "").strip()
        if pid:
            deps = [(e.text or "").strip() for e in root.iter("packageId") if e is not root.find("packageId")]
            return pid.lower(), [x.lower() for x in deps if x]
    return None


def merged(live_ids, add, full_ids):
    """live_ids plus each id in `add` it lacks, each placed where the owner's FULL.LATEST order puts it (after the
    nearest live id that precedes it there). An id FULL.LATEST lacks goes before the first id that follows it in `add`
    (enable lists each dependency before the mod needing it), else at the end: placed last, a deployed dependency such
    as Ignition loaded after the RimMandrake.Biomes that needs it (selftest_modlist_enable_deps). Pure; ids compared
    lower-case, live spelling kept."""
    out = list(live_ids)
    have = {m.lower() for m in out}
    rank = {m.lower(): i for i, m in enumerate(full_ids or [])}
    for m in [x for x in add if x.lower() in rank]:
        if m.lower() in have:
            continue
        before = [j for j, x in enumerate(out) if rank.get(x.lower(), -1) != -1 and rank[x.lower()] < rank[m.lower()]]
        after = [j for j, x in enumerate(out) if rank.get(x.lower(), -1) > rank[m.lower()]]
        out.insert((before[-1] + 1) if before else (after[0] if after else len(out)), m)
        have.add(m.lower())
    old = {m.lower() for m in live_ids}
    for i, m in enumerate(add):
        if m.lower() in have:
            continue
        earlier = {x.lower() for x in add[:i]}
        later = {x.lower() for x in add[i + 1:]} - old
        lo = max([j + 1 for j, x in enumerate(out) if x.lower() in earlier] or [0])
        idx = [j for j, x in enumerate(out) if x.lower() in later and j >= lo]
        out.insert(idx[0] if idx else len(out), m)
        have.add(m.lower())
    return out


def is_mod_folder(name):
    """A mod folder this machine has by that exact name: the game's Mods folder, a repo mod, a folded source or a
    compose target. Asked of the one resolver, rimflow/mod_names.py (LIVE_MODS_ENFORCE_ROLL_CALL_BEFORE_BOARDING);
    a folder deployed after it listed the Mods folder is still seen here."""
    if os.path.isfile(os.path.join(GAME_DIR, "Mods", name, "About", "About.xml")):
        return True
    rimflow = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rimflow")
    if rimflow not in sys.path:
        sys.path.insert(0, rimflow)
    import mod_names
    return mod_names.default_index().is_folder(name)


def split_names(names, folder=None):
    """`--enable` names -> ([packageIds lower-case], [mod folders]). A dotted name is a packageId (a workshop mod a
    `live-mods:` line names) UNLESS a mod folder holds that exact name: the composed RimMandrake.Biomes is a folder,
    and OPS_CHURN_DIAGNOSE_TITANIC_WYZE_DMPL found a dotted folder read as packageId 'rimmandrake.biomes' refusing a
    whole batch load. `folder` (default is_mod_folder) is injectable for the selftest."""
    folder = folder or is_mod_folder
    pkgs, dirs = [], []
    for n in names:
        if "." in n and not folder(n):
            pkgs.append(n.lower())
        else:
            dirs.append(n)
    return pkgs, dirs


def enable(names, apply_it):
    """Add mod folders (or packageIds) and their About.xml dependencies to the live list. -> exit code: 0 written or
    nothing to do, 2 a name or dependency that resolves nowhere (nothing written)."""
    live_ids = mods(LIVE)
    if live_ids is None:
        print("REFUSING: the live list cannot be read: %s" % LIVE)
        return 2
    full_ids = mods(FULL) or []
    known = {m.lower() for m in live_ids + full_ids}
    add, lost = [], []
    pkgs, folders = split_names(names)
    if pkgs:    # a packageId (a workshop mod a `live-mods:` line names): its dependency closure across the Steam workshop
        import modset_builder   # folder, the game's Mods folder and the DLC; a mod installed in none is refused by name
        closure, missing = modset_builder.package_closure(pkgs)
        lost += ["%s (installed in neither the Steam workshop folder nor the game's Mods folder)" % m for m in missing]
        add += [p for p in closure if not p.startswith("ludeon.rimworld")]
    for n in folders:
        got = about(n)
        if got is None:
            lost.append("%s (no About.xml with a packageId in the game folder or the repo)" % n)
            continue
        pid, deps = got
        for d in deps:
            if d.startswith("ludeon.rimworld"):
                continue
            if d in known:  # on the live list or the owner's list: it brings no new dependency of its own
                need = [d]
            else:           # else an installed mod (the game's Mods folder, the Workshop), with its own closure
                import modset_builder   # selftest_modlist_enable_deps: Ignition, deployed, was refused for this
                need, missing = modset_builder.package_closure([d])
                if missing:
                    lost.append("%s needs %s, which neither the live list, FULL.LATEST nor any installed mod holds"
                                " (missing: %s)" % (n, d, ", ".join(missing)))
                    continue
            add += [x for x in need if x not in add and not x.startswith("ludeon.rimworld")]
        if pid not in add:
            add.append(pid)
    if lost:
        print("REFUSING: cannot enable %s" % "; ".join(lost))
        return 2
    new = zoom_guard.with_zoom(merged(live_ids, add, full_ids))
    gained = [m for m in new if m.lower() not in {x.lower() for x in live_ids}]
    print("  live now : %d active" % len(live_ids))
    print("  enable   : %s" % (", ".join(gained) or "nothing: every one is already active"))
    if not gained:
        return 0
    if not apply_it:
        print("\nplan only. re-run with --apply")
        return 0
    arch = write_live(new, "enable")
    print("  archived live -> %s" % arch)
    print("  WROTE live (%d active, +%d)" % (len(new), len(gained)))
    return 0


def write_live(ids, tag):
    """Replace the live list's activeMods with `ids`, atomically, after a snapshot -> the snapshot path."""
    tree = ET.parse(LIVE)
    am = tree.getroot().find("activeMods")
    if am is None:
        am = ET.SubElement(tree.getroot(), "activeMods")
    for li in list(am):
        am.remove(li)
    for m in ids:
        ET.SubElement(am, "li").text = m
    arch = snapshot()
    tmp = LIVE + ".%s.tmp" % tag
    tree.write(tmp, encoding="utf-8", xml_declaration=True)
    have = stamp_live(tmp)
    if have:
        print("  version  : %s, the version of the game that reads it" % have)
    os.replace(tmp, LIVE)
    return arch


def without(live_ids, off, deps_of):
    """live_ids minus every id in `off` and every active id that needs one of them, transitively (a mod whose
    modDependencies are not loaded is broken, so a load without X is a load without what hangs on X). Pure.
    deps_of: lower-case packageId -> its lower-case dependency packageIds ([] when unknown).
    -> (kept ids in live order and spelling, [(removed id, the id that took it off or None when named)])."""
    gone = {}
    for m in live_ids:
        if m.lower() in off:
            gone[m.lower()] = None
    for m in off:
        gone.setdefault(m, None)
    grew = True
    while grew:
        grew = False
        for m in live_ids:
            low = m.lower()
            if low in gone:
                continue
            hit = [d for d in deps_of(low) if d in gone]
            if hit:
                gone[low] = hit[0]
                grew = True
    kept = [m for m in live_ids if m.lower() not in gone]
    removed = [(m, gone[m.lower()]) for m in live_ids if m.lower() in gone]
    return kept, removed


def disable(names, apply_it, installed=None):
    """Take mod folders (or packageIds) off the live list, with every active mod that depends on one of them. -> exit
    code: 0 written or nothing to take off, 2 refused (nothing written): a name that resolves nowhere, Core or a DLC,
    or a named mod the list would still hold (the zoom guard puts its mod back). installed: modset_builder.scan() result
    (injectable for the selftest); read only when the list holds a mod to take off."""
    live_ids = mods(LIVE)
    if live_ids is None:
        print("REFUSING: the live list cannot be read: %s" % LIVE)
        return 2
    pkgs, folders = split_names(names)
    off, lost = set(pkgs), []
    for n in folders:
        got = about(n)
        if got is None:
            lost.append("%s (no About.xml with a packageId in the game folder or the repo)" % n)
        else:
            off.add(got[0])
    core = sorted(m for m in off if m.startswith("ludeon.rimworld"))
    if core:
        lost.append("%s (Core and every DLC stay on: every DLC is assumed)" % ", ".join(core))
    if lost:
        print("REFUSING: cannot disable %s" % "; ".join(lost))
        return 2
    live_low = {m.lower() for m in live_ids}
    if not off & live_low:
        print("  live now : %d active" % len(live_ids))
        print("  disable  : nothing: none of %s is active" % ", ".join(sorted(off)))
        return 0
    if installed is None:
        import modset_builder
        installed = modset_builder.scan()
    kept, removed = without(live_ids, off, lambda p: (installed.get(p) or {}).get("deps") or [])
    hung = sorted(m for m, r in removed if m.lower().startswith("ludeon.rimworld"))
    if hung:
        print("REFUSING: disabling %s would take Core or a DLC off: %s" % (", ".join(sorted(off)), ", ".join(hung)))
        return 2
    new = zoom_guard.with_zoom(kept)
    still = sorted(m for m in new if m.lower() in off)
    if still:
        print("REFUSING: %s would stay on the list (every list carries a zoom mod)" % ", ".join(still))
        return 2
    print("  live now : %d active" % len(live_ids))
    print("  disable  : %s" % ", ".join(m if r is None else "%s (needs %s)" % (m, r) for m, r in removed))
    if not apply_it:
        print("\nplan only. re-run with --apply")
        return 0
    arch = write_live(new, "disable")
    print("  archived live -> %s" % arch)
    print("  WROTE live (%d active, -%d)" % (len(new), len(removed)))
    return 0


def capture_full(apply_it):
    """Adopt the live list as FULL.LATEST — the restore point must track deliberate changes.

    🔴 WHY THIS EXISTS. FULL.LATEST is what `--restore` writes back, so every mod
    add/removal made directly against the live file silently rots it, and `--restore`
    then UNDOES that decision. Measured 2026-09-02: STARWARS_DONOR_SUNSET_1 retired
    `starwars.themedsounds`, `m3.continued.jangodsoul.starwars.tsda` and `lumi.swlights`
    from the live file with the owner's green light (ee675203) and left FULL.LATEST
    holding all three — a `--restore` would have resurrected three deliberately
    retired mods, and nothing anywhere would have said so.

    ⚠️ This is deliberately NOT automatic. FULL.LATEST is the owner's list, and a
    temporary debug mod pulled in for one investigation does not belong in it. Look at
    the diff this prints and decide; that is the whole point of the command existing
    separately from the swap.
    """
    live_ids, full_ids = mods(LIVE), mods(FULL) or []
    if live_ids is None:
        sys.exit("REFUSING: cannot read the live list at\n  %s" % LIVE)
    added = [m for m in live_ids if m not in set(full_ids)]
    dropped = [m for m in full_ids if m not in set(live_ids)]
    print("  FULL.LATEST : %d active" % len(full_ids))
    print("  live        : %d active" % len(live_ids))
    for m in dropped:
        print("    - %s   (in FULL.LATEST, NOT live — would be forgotten)" % m)
    for m in added:
        print("    + %s   (live only — would become part of the owner's list)" % m)
    if not added and not dropped:
        print("\n  identical mod sets. nothing to capture.")
        return
    # 🔴 REFUSE WHILE MINIMAL IS LIVE. Capturing then would replace the owner's real
    # restore point with the 13-mod test list, and `--restore` — the one command that
    # is supposed to undo that — would put the test list back. Recovery would be git
    # alone. Found in review 2026-09-02; `cherrypicker_swap.capture_ship` had the
    # analogous guard from the start and this did not.
    if which_is_live().startswith("MINIMAL"):
        sys.exit("REFUSING: the MINIMAL test list is live. Capturing it as FULL.LATEST "
                 "would destroy\nthe owner's real restore point and make --restore "
                 "restore the test list.\n\n  put his list back first:  "
                 "modlist_swap.py --restore --apply")
    if not apply_it:
        print("\nplan only. Read those lines — a debug mod does not belong in the "
              "owner's list.\nre-run with --apply")
        return
    # ⚠️ ARCHIVE **FULL**, NOT LIVE. This used to call snapshot(), which archives the
    # LIVE file — then overwrote FULL with that same live content and printed
    # "archived old FULL.LATEST". The old restore point was never copied anywhere and
    # the message said it had been. A backup that is a copy of the NEW content is
    # worse than no backup, because it stops you reaching for git.
    arch = None
    if os.path.exists(FULL):
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        arch = os.path.join(STORE, "ModsConfig.FULL.PRECAPTURE.%s.xml" % stamp)
        if not any(md5(os.path.join(STORE, n)) == md5(FULL)
                   for n in os.listdir(STORE)
                   if n.lower().endswith(".xml") and n != os.path.basename(FULL)
                   and os.path.isfile(os.path.join(STORE, n))):
            atomic_copy(FULL, arch)
        else:
            arch = None
            print("  archive : skipped, the old FULL.LATEST is already kept elsewhere")
    atomic_copy(LIVE, FULL)
    if arch:
        print("\n  archived the OLD FULL.LATEST -> %s" % os.path.basename(arch))
    print("  WROTE live -> FULL.LATEST (%d active)" % len(live_ids))


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--status", action="store_true")
    g.add_argument("--minimal", action="store_true", help="swap to the minimal test list")
    g.add_argument("--restore", action="store_true", help="put the owner's full list back")
    g.add_argument("--capture-full", action="store_true",
                   help="adopt the live list as FULL.LATEST, after a deliberate mod change")
    g.add_argument("--enable", nargs="+", metavar="MOD", help="add mod folders/packageIds (and deps) to the live list")
    g.add_argument("--disable", nargs="+", metavar="MOD",
                   help="take mod folders/packageIds (and the active mods needing them) off the live list")
    ap.add_argument("--apply", action="store_true", help="actually write; default is plan only")
    ap.add_argument("--despite-lost", metavar="WHY",
                    help="with --restore --apply: write FULL.LATEST although it loads Workshop mods that lost the "
                         "game's RimWorld version (game_version.list_refusal); the reason is printed")
    a = ap.parse_args()

    # `--apply` is a modifier, not a mode. On its own it used to print the status page
    # and exit 0 — a command that looks like it did something and did nothing.
    if a.enable:
        print("ENABLE ON THE LIVE LIST")
        sys.exit(enable(a.enable, a.apply))
    if a.disable:
        print("DISABLE ON THE LIVE LIST")
        sys.exit(disable(a.disable, a.apply))
    if a.apply and not (a.minimal or a.restore or a.capture_full):
        sys.exit("REFUSING: --apply on its own has nothing to apply. Say which:\n"
                 "  --minimal --apply       swap to the minimal test list\n"
                 "  --restore --apply       put the owner's full list back\n"
                 "  --capture-full --apply  adopt the live list as FULL.LATEST")

    if a.capture_full:
        print("CAPTURE THE LIVE LIST AS FULL.LATEST")
        capture_full(a.apply)
    elif a.minimal:
        print("SWAP TO MINIMAL")
        swap(MINIMAL, a.apply)
    elif a.restore:
        print("RESTORE THE OWNER'S LIST")
        restore(a.apply, a.despite_lost)
    else:
        print(describe(LIVE, "LIVE"))
        print(describe(FULL, "FULL"))
        print(describe(MINIMAL, "MINIMAL"))
        live = which_is_live()
        print("\nlive currently matches: %s" % live)
        # 🔴 startswith, NEVER ==. `which_is_live` returns "MINIMAL (same mods and
        # order; file reformatted, e.g. by RimSort)" for the case its own docstring
        # says is the COMMON one, and an `==` test silently withheld this alarm in
        # exactly that case — the test list live, and nothing on screen saying so
        # (review finding, 2026-09-02). `capture_full` already used startswith.
        if live.startswith("MINIMAL"):
            print("⚠️ The FULL list is not loaded. --restore --apply for a look or a check that needs it.")
        elif live.startswith("UNRECOGNISED"):
            print("⚠️ The live list is neither stored list. If that change was deliberate:\n"
                  "   modlist_swap.py --capture-full --apply")


if __name__ == "__main__":
    main()
