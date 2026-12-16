#!/usr/bin/env python3
"""mod_work.py: is this ticket the work of one mod? The one rule that keeps mod tickets off the Workshop Pipeline.

Item RIMMANDRAKE_KEEP_MOD_TICKETS_OFF_LIST_PIPELINE_HUGETHINGS_WENT_TO_CODEX; page
design/specs/2026-11-23-list-dispatch/boundary.md (promise a-mod-ticket-is-not-the-list-pipelines); selftest
selftest_list_dispatch.py. Why: measured 2026-11-24, the Codex lane built two HugeThings tickets (home mod:HugeThings),
because HugeThings has no version folder and the page counted its tickets as work that is not mod work. CLAUDE.md
§Mods keep their own state: the open work of a mod stays with that mod, and the Maturation Pipeline works it.

    of(item, mods, prose="") -> {"mod": <folder> or None, "why": <words>, "unreadable": <cause> or None}
    When the answer is based on paths, "names" lists the mod folders those paths name.

The rule, in order:
  1. unreadable prose or a home that cannot be read (not a {home: "<kind>:<name>"} record)  -> could not look: the ticket is not launched;
  2. a home mod:<folder>                                              -> the work of that mod;
  3. any other home (pipeline:, game:, machine:)                      -> not mod work (the home is the decision);
  4. no home, or unplaced: the repo paths in its title, check and prose. Each one inside one mod's folder
     (src/<Tier>/<Mod>/ or design/concepts/<Mod>/), and no path outside it -> the work of that mod. A path outside
     every mod (rimflow, Utils, design/specs, ...) or paths in two mods -> not mod work: a pipeline ticket that names a
     mod as its example stays in the Workshop Pipeline. A mod named only by a word, with no path, stays too.
"names" lists every mod whose folder one of its paths lies in, whatever the rule decided: a host on pipeline work only
(list_dispatch.switch_refuses) gives such a ticket no room, since it may build or fix that mod.
"heading" (rule 4 only) lists the one mod whose heading opens the title (`LeaningScrub (held, locked): ...`,
heading_mod), when no path names a mod. It never makes the ticket a mod's ("mod" stays None); a hold and the one-mod
rule read it as that mod's game work (hold_reading, list_dispatch.game_work; page
design/specs/2026-12-02-noon-holds-off/boundary.md, promise a-single-mod-heading-is-game-work).
"parent" (rule 4 only, no heading, and no repo path in its title or prose) is the home of its nearest caused_by ancestor
with a placed home (model.link_parent_homes): {"id", "home", "mods"}. Like the heading, it never makes the ticket a
mod's; a hold and the game work pause read it (promise a-homeless-child-reads-its-parents-home).
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TIERS = ("RimMandrake", "RimStarWars", "RimUtinni")
# a repo path in prose, either slash; the first two segments after the root are enough to place it
PATH_RX = re.compile(r"(?<![\w.-])(src|design|infrastructure|skills|world|observed|tools)[/\\]([\w.-]+)(?:[/\\]([\w.-]+))?")


def mods():
    """-> the set of mod folder names: every shipping folder (control.mod_folders) and every concept folder
    (control.known_mods). Raises when neither can be read: an empty set would class every ticket as list work."""
    import control as C
    out = set(C.mod_folders()) | set(C.known_mods())
    if not out:
        raise RuntimeError("no mod folder could be read (control.mod_folders and control.known_mods are empty)")
    return out


def prose_of(iid, items_dir=None):
    """-> (the item's prose text or "", None) or (None, the cause). The prose is read where it is, items/<ID>.md first,
    then items/closed/<ID>.md (as model.item_path): a reopened item keeps its prose in closed/ until someone moves it,
    and reading none there let the Workshop dispatcher launch RIMMANDRAKE_BUILD_COLDSTORAGE_SCENES_ON_THE_LIBRARY under
    `pipe off ColdStorage` (2026-12-10). A file in neither place is no prose, not a fault."""
    if not iid:
        return "", None
    if items_dir is None:
        import model as M
        items_dir = M.ITEMS
    p = os.path.join(items_dir, str(iid) + ".md")
    closed = os.path.join(items_dir, "closed", str(iid) + ".md")
    if not os.path.exists(p) and os.path.exists(closed):
        p = closed
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            return f.read(), None
    except FileNotFoundError:
        return "", None
    except OSError as e:
        return None, "its prose %s could not be read (%s: %s)" % (p, type(e).__name__, e)


def _g(o, k):
    return o.get(k) if isinstance(o, dict) else getattr(o, k, None)


def place(path_match, modset):
    """-> the mod a path is inside, or None when it is outside every mod."""
    root, a, b = path_match
    if root == "src" and a in TIERS and b in modset:
        return b
    if root == "design" and a == "concepts" and b in modset:
        return b
    return None


def of(item, modset, prose=""):
    """Read the mod, why and unreadable fields for a ledger item (model.Item or dict).

    A path-based answer also includes names, the sorted mod folders named by its paths.
    The prose argument is the item's text, "" for no prose, or None when it could not be read.
    """
    home = _g(item, "home")
    if home is not None:
        h = home.get("home") if isinstance(home, dict) else None
        kind, _c, name = str(h).partition(":") if isinstance(h, str) else (None, None, None)
        if not isinstance(h, str) or (h != "unplaced" and (not kind or not name)):
            return {"mod": None, "why": "could not look: its home %r cannot be read" % (home,),
                    "unreadable": "its home %r is not a {home: <kind>:<name>} record" % (home,)}
    if prose is None:
        return {"mod": None, "why": "could not look: its prose could not be read",
                "unreadable": "its prose could not be read"}
    if home is not None:
        from list_home import is_art_work, is_tweak_work

        if is_art_work(home):
            return {"mod": None, "why": "its ledger home group is art", "unreadable": None}
        if kind == "mod" and is_tweak_work(home):
            return {"mod": None, "names": [name], "why": "its ledger home group is tweak", "unreadable": None}
        if kind == "mod":
            return {"mod": name, "why": "its home is mod:%s" % name, "unreadable": None}
        if h != "unplaced":
            return {"mod": None, "why": "its home is %s" % h, "unreadable": None}
    text = " ".join(str(x or "") for x in (_g(item, "title"), _g(item, "effect"), prose))
    inside, outside = set(), []
    for m in PATH_RX.findall(text):
        mod = place(m, modset)
        if mod:
            inside.add(mod)
        else:
            outside.append("/".join(x for x in m if x))
    if len(inside) == 1 and not outside:
        mod = next(iter(inside))
        return {"mod": mod, "why": "every repo path it names is inside the mod folder %s" % mod, "unreadable": None,
                "names": [mod]}
    if inside and outside:
        why = "it names %s and a path outside the mod (%s)" % (", ".join(sorted(inside)), outside[0])
    elif len(inside) > 1:
        why = "its paths lie in %d mods (%s)" % (len(inside), ", ".join(sorted(inside)))
    else:
        why = "no home and no path inside one mod"
    out = {"mod": None, "why": why, "unreadable": None, "names": sorted(inside)}
    if not inside:
        out["heading"] = heading_mod(_g(item, "title"), modset)
        own = " ".join(str(x or "") for x in (_g(item, "title"), prose))     # a check's tool path is not the work
        if not out["heading"] and not PATH_RX.search(own):
            par = parent_reading(_g(item, "parent_home"))
            if par:
                out["parent"] = par
    return out


def parent_reading(ph):
    """`parent_home` ({id, home, group}, model.link_parent_homes) -> {"id", "home", "mods"} when the parent's home tells
    the hold and the game work pause what a homeless child is: mod:<X> and fix:<X> name X; game:<need> is game work of
    no one mod. None for no parent home, an art parent (art runs on its own schedule), or a pipeline:/machine: home
    (the child stays list work, as with no parent)."""
    if not isinstance(ph, dict) or not isinstance(ph.get("home"), str) or ph.get("group") == "art":
        return None
    kind, _c, name = ph["home"].partition(":")
    if not name or kind not in ("mod", "fix", "game"):
        return None
    return {"id": ph.get("id"), "home": ph["home"], "mods": [name] if kind in ("mod", "fix") else []}


def _spaced_mod_name(mod):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", str(mod or ""))


# A mod heading at the start of a title: `Mod:`, `Mod (words):` or up to four spaced words `Wrecked Machines:`.
_HEADING_RE = re.compile(r"[ \t]*([A-Za-z0-9]+(?:[ \t]+[A-Za-z0-9]+){0,3})(?:[ \t]+\([^()\n]+\))?[ \t]*:")


# A heading that a mod's name opens, for the hold reading: up to six words, a word may hold `_` or `-`
# (`FlowWorks walk_look arrival 4:`).
_HEAD_LEAD_RE = re.compile(r"[ \t]*([A-Za-z0-9][\w-]*(?:[ \t]+[\w-]+){0,5})(?:[ \t]+\([^()\n]+\))?[ \t]*:")


def heading_mod(title, modset):
    """-> [the one mod whose heading opens `title`] or []: `Mod:`, `Mod (words):`, or spaced CamelCase `Wrecked Machines:`
    at the start, and that mod is the only mod the title names as a whole word (or spaced form). A title that only
    mentions a mod (`When the hold on Mod lifts: ...`) or names two (`Mod: script scenes with Other`) gives [] (the
    detection of abf5f90f3101, extended for spaced CamelCase headings)."""
    text = str(title or "")
    heading = _HEADING_RE.match(text)
    if not heading:
        return []
    head_key = re.sub(r"\s+", "", heading[1]).upper()
    words = {word.upper() for word in re.findall(r"[A-Za-z0-9]+", text)}
    matches = []
    for mod in modset:
        if not mod:
            continue
        if mod.upper() in words:
            matches.append(mod)
            continue
        spaced = _spaced_mod_name(mod)
        if " " in spaced and re.search(
                r"(?<![A-Za-z0-9])" + re.escape(spaced).replace(r"\ ", r"[ \t]+") + r"(?![A-Za-z0-9])", text, re.I):
            matches.append(mod)
    if len(matches) == 1 and matches[0].upper() == head_key:
        return matches
    return []


def heading_head(title, modset):
    """-> [the mod whose name opens `title`'s heading] or [], whatever other mods the title mentions: `Mod: ... Other
    ...` and `Mod walk_look arrival 4: ...` give [Mod]. The hold reading uses it, because a stop on the heading's mod
    holds that mod's ticket (item RIMMANDRAKE_SHOW_UTILITYCREATURES_SCENE_REPAIRS_BOTH_WAYS_LIVE was launched under
    `pipe off UtilityCreatures` because its title also named FlowWorks; item
    RIMMANDRAKE_REDRAW_FLOWWORKS_WALK_LOOK_ART_FAULTS_WITH_CODEX was launched under `pipe off FlowWorks` because its
    heading went on past the mod's name). game_work keeps heading_mod, where a title that names two mods stays
    eligible."""
    heading = _HEAD_LEAD_RE.match(str(title or ""))
    if not heading:
        return []
    for mod in sorted((m for m in modset if m), key=lambda m: (-len(m), m)):
        for form in dict.fromkeys((mod, _spaced_mod_name(mod))):
            if re.match(re.escape(form).replace(r"\ ", r"[ \t]+") + r"(?!\w)", heading[1], re.I):
                return [mod]
    return []


def reading(item, modset, items_dir=None):
    """-> of(item) with its prose read from disk."""
    prose, cause = prose_of(_g(item, "id"), items_dir)
    r = of(item, modset, prose)
    if prose is None and cause and r.get("unreadable"):
        r["unreadable"] = cause
    return r


def hold_reading(item, modset, items_dir=None):
    """Read hold targets from the home and paths, with a mod heading as a fallback for unplaced work."""
    prose, cause = prose_of(_g(item, "id"), items_dir)
    title = _g(item, "title")
    paths = of({"title": title, "effect": _g(item, "effect"), "parent_home": _g(item, "parent_home")}, modset, prose)
    home = _g(item, "home")
    # Read the install destination independently of the ticket's work class.
    destination = {"home": home.get("home")} if isinstance(home, dict) else home
    reading = of({"home": destination}, modset, "")
    names = paths.get("names", ())
    if not names and not cause and (destination is None or destination == {"home": "unplaced"}):
        names = heading_head(title, modset) or list((paths.get("parent") or {}).get("mods") or [])
    return {"mod": reading["mod"], "names": names,
            "unreadable": reading["unreadable"] or cause}
