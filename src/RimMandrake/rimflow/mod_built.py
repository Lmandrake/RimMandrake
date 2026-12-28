#!/usr/bin/env python3
"""mod_built.py: which folders hold a mod's code (design/concepts/<Mod>/code_home.json, else src/<tier>/<Mod>).

Used by build_match.py and range_live.py, for a mod built inside other mods' folders (DirectSun in Creature Behaviors and
four more)."""
import json
import os
import re

SRC_TIERS = ("RimMandrake", "RimStarWars", "RimUtinni")
CODE_HOME = "code_home.json"
_HOME_RX = re.compile(r"^src/(?:%s)/[A-Za-z0-9_]+$" % "|".join(SRC_TIERS))


def code_homes(mod, read, isdir):
    """-> (homes, problem). homes: [{"folder": "src/<tier>/<Name>", "only": [repo-relative paths] or None}], the
    folders that hold the mod's code. A mod built inside other mods' folders (DirectSun in Creature Behaviors and four
    more) names them in design/concepts/<Mod>/code_home.json: {"homes": [{"folder": ..., "only": [...]}]}; `only`, when
    given, names the paths under the folder that are this mod's (whole files or folders, never a part of a name). With no
    such file, the one folder src/<tier>/<Mod> that exists, or [] when none does. problem: why the file cannot be
    used (it does not parse, a folder is not a shipping folder or is absent, an `only` path lies outside its folder),
    else None. read(rel) -> text or None; isdir(rel) -> bool (item RIMMANDRAKE_READ_MOD_CODE_HOME_DIRECTSUN_HAS_NO_FOLDER)."""
    rel = "design/concepts/%s/%s" % (mod, CODE_HOME)
    text = read(rel)
    if text is None:
        for t in SRC_TIERS:
            if isdir("src/%s/%s" % (t, mod)):
                return [{"folder": "src/%s/%s" % (t, mod), "only": None}], None
        return [], None
    try:
        homes = json.loads(text).get("homes")
    except (ValueError, AttributeError) as e:
        return [], "%s does not parse as an object: %s" % (rel, e)
    if not isinstance(homes, list) or not homes:
        return [], "%s names no homes" % rel
    out = []
    for h in homes:
        f = h.get("folder") if isinstance(h, dict) else None
        if not isinstance(f, str) or not _HOME_RX.match(f.rstrip("/")):
            return [], "%s: %r is not a shipping folder src/<%s>/<Name>" % (rel, f, "|".join(SRC_TIERS))
        f = f.rstrip("/")
        if not isdir(f):
            return [], "%s names %s, which is absent" % (rel, f)
        only = h.get("only")
        if only is not None:
            if not isinstance(only, list) or not only or not all(isinstance(x, str) for x in only):
                return [], "%s: the only of %s is not a list of paths" % (rel, f)
            only = [x.rstrip("/") for x in only]
            astray = [x for x in only if not (x + "/").startswith(f + "/")]
            if astray:
                return [], "%s: the only of %s names %s, outside that folder" % (rel, f, ", ".join(astray))
        out.append({"folder": f, "only": only})
    return out, None


def named_homes(root, mod):
    """-> the homes that the mod's code_home.json names, or None when it has none that can be used."""
    def read(rel):
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as f:
                return f.read()
        except (OSError, UnicodeDecodeError):
            return None
    if read("design/concepts/%s/%s" % (mod, CODE_HOME)) is None:
        return None
    got, problem = code_homes(mod, read, lambda rel: os.path.isdir(os.path.join(root, rel)))
    return got if got and not problem else None
