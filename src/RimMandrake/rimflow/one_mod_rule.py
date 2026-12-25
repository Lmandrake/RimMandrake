"""one_mod_rule.py: the one reader of "may game work of this mod start now" (his ruling of 9:28 AM PST 2026-12-02).

His words: "ONLY one mod first (Ignition), no other game content (art exempted). But all pipeline work, all platforms,
including game access." A mod's game work starts only while the mod is on the advancing list (the control store's
mod_pipeline.advancing, in `pipe queue` order and membership). Every door already calls control's switch read:
control.blocking_run (admit, the start check, blocked: a judge look, a bundle's mod gate, a resume, a hand launch)
reads not_advancing here, and the test queue's doors read advancing_why. Page:
design/specs/2026-12-02-noon-holds-off/boundary.md, promise the-control-read-refuses-game-work-of-a-waiting-mod.

A run is game work of the mods its spec names (mod, mods) unless its spec says its work is art, design text or
pipeline work (`work`, from RM_CONTROL_WORK), or it is the Designer or a designer cleanse (design text), or a selftest
probe (family probe), or the fresh read of a fix (family role, role fresh_reader): the read's commit is already on
origin/main, so it starts no game work and changes no plan of a mod. Kept out of control.py's import:
`game_lock query` imports control.py on every call and counts its work (selftest_game_lock.py).
"""
NOT_GAME_WORK = ("art", "design", "pipeline")
READ_ROLE = "fresh_reader"      # the reader of a published fix; his hold and every switch still bind it
ADVANCING_LIFT = "./pipe set mod_pipeline.advancing '[...]' --why \"...\" (the owner or the Conductor)"


def game_mods(spec):
    """-> the mods whose game work the run `spec` is (key form, in order), or [] when it is not game work. Pure."""
    import control as C
    spec = spec or {}
    if spec.get("work") in NOT_GAME_WORK or spec.get("family") in ("designer_cleanse", "probe") or (
            spec.get("family") == "role" and spec.get("role") in C.DESIGNER_ROLES + (READ_ROLE,)):
        return []
    out = []
    for m in [spec.get("mod")] + list(spec.get("mods") or []):
        k = C.key(m) if m else ""
        if k and k.lower() != "none" and k not in out:
            out.append(k)
    return out


def not_advancing(c, spec):
    """-> a rule row {layer: "rule", scope, why} when the run `spec` is game work of a mod that is not on the advancing
    list, read on the caller's connection `c` (in its transaction); else None. A list that cannot be read refuses the
    game work, named. An unreadable copy raises control.Unreadable with its cause."""
    mods = game_mods(spec)
    if not mods:
        return None
    import control as C
    import control_settings as S
    if C.on_copy(c):        # SteveDesktop: Archmagi's copy, never the local store's old list
        import control_snapshot as SNAP
        listed = SNAP.snapshot_advancing()  # SettingUnreadable is a control.Unreadable
    else:
        try:
            base = [C.key(m) for m in S.setting("mod_pipeline.advancing", conn=c)]
            rows = C._queue_rows(c)
            listed = C._queue_order(rows, base) if rows else base
        except Exception as e:  # noqa: BLE001 - could not look: the game work waits, and says why
            why = ("could not look at the advancing list (%s: %s), so no game work of %s starts; repair the store's "
                   "mod_pipeline.advancing" % (type(e).__name__, e, ", ".join(mods)))
            return {"layer": "rule", "scope": "mod:" + mods[0], "why": why}
    waiting = [m for m in mods if m not in listed]
    if not waiting:
        return None
    why = ("NOT ADVANCING: %s is not on the advancing list (mod_pipeline.advancing: %s), so its game work does not "
           "start (his ruling of 9:28 AM PST 2026-12-02: only the mods on that list advance; art, design text and "
           "pipeline work pass). To add it: %s" % (", ".join(waiting), ", ".join(listed) or "none", ADVANCING_LIFT))
    return {"layer": "rule", "scope": "mod:" + waiting[0], "why": why}


def advancing_why(spec, p=None):
    """-> why the one-mod rule keeps the run `spec` from starting (not_advancing on its own read of the store `p`), or
    None. For a reader that is not a launch (the test queue's doors): no switch is read here. Raises control.Unreadable
    when the store cannot be opened or its copy cannot be read."""
    import control as C
    c = C.read(p)
    try:
        row = not_advancing(c, spec)
    finally:
        c.close()
    return row["why"] if row else None
