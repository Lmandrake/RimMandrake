#!/usr/bin/env python3
"""game_defs.py - the one answer to "is this def in the game": typed, and AFTER Cherry Picker. No AI.

Owner, 2026-12-03: "whenever we search for ThingDef, it should be done through an ACCESSOR that takes CherryPicker into
account so that nobody gets confused again. If they ask for "is this in the game" they are told the POST cherrypicker
answer." Page: design/specs/2026-12-03-one-def-list-after-cherry-picker/boundary.md.

    import game_defs
    a = game_defs.in_game("ThingDef", "Apparel_GasMask")    # Answer(verdict='CUT', why='...'); a.yes is False
    game_defs.in_game("ThingDef", "Apparel_VacsuitHelmet").yes   # True

    python3 game_defs.py ThingDef/Apparel_GasMask ResearchProjectDef/GhoulInfusion ...   one line each; exit 0
    python3 game_defs.py census                     the cut keys whose def no full-list mod defines; exit 1 if any

The verdicts:
  IN_GAME     a mod of the full list (ModsConfig.FULL.LATEST.xml), or our source, defines it, and Cherry Picker keeps it
  CUT         the SHIP Cherry Picker list cuts it (every mod list loads that list: the game does not have it)
  RETIRED     only a mod that is off the full list defines it
  ABSENT      no mod of the full list and no source of ours defines it
  UNMEASURED  the cut list or the def index could not be read, or a full-list mod is new to the index: nothing is said

The sources: cherrypicker.load("ship") for the cuts; the def index infrastructure/state/dumps/def_index/full_list_defs.tsv.gz
(def_index_build.py: the frozen official capture, the newest full-list capture and the full-list mods' XML) for what the
other mods define; our own src/ XML, read at the call, for ours. Never read the dump to ask "is it in the game": the dump
holds a cut ThingDef (infrastructure/state/facts/dump-is-pre-cherrypicker.md). lint_def_existence.py refuses a new
direct lookup.
"""
import collections
import gzip
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
INDEX = os.path.join(REPO, "infrastructure", "state", "dumps", "def_index", "full_list_defs.tsv.gz")
FULL = os.path.join(REPO, "infrastructure", "state", "modlists", "ModsConfig.FULL.LATEST.xml")
SRC = os.path.join(REPO, "src")
VERDICTS = ("IN_GAME", "CUT", "RETIRED", "ABSENT", "UNMEASURED")
SKIP_DIRS = {"bin", "obj", "review", "diag", "About", "Textures", "Languages", "Sounds", "Assemblies", "Source"}
# The 13 types whose def Cherry Picker DELETES when it cuts it (CherryPicker.dll read 2026-11-23; fact page
# dump-is-pre-cherrypicker.md). A cut def of these types is in no capture of a load that cut it.
DELETED_TYPES = {"GeneDef", "XenotypeDef", "BackstoryDef", "ResearchProjectDef", "RecipeDef", "TraitDef", "HairDef",
                 "BeardDef", "TattooDef", "MemeDef", "PreceptDef", "RitualPatternDef", "DesignationCategoryDef"}
# A def that C# makes, of a deleted type, cannot be seen in the full-list capture when it is cut. Its generator makes it
# from a sibling; the sibling defined on the full list proves the generator makes it there (measured 2026-12-03:
# AbilityDef Outland_XenotypeImplanter_BS_FrostJotunInBlue is in the 2026-11-27 capture while XenotypeDef
# BS_FrostJotunInBlue is cut, so Outland makes its defs before Cherry Picker runs). Any other such def reads UNMEASURED.
GENERATED_SIBLINGS = (
    (re.compile(r"^Outland_Xenotype(?:Ascension|Implanter)_(?P<x>.+)$"), "AbilityDef", "Outland_XenotypeImplanter_%s"),
    (re.compile(r"^(?P<x>.+)_(?:Metamorphosis|Retromorphosis)$"), "AbilityDef", "Outland_XenotypeImplanter_%s"),
    # A ThingDef's recipeMaker makes its Make_<thing> RecipeDef (vanilla ThingDefGenerator_Recipes...; measured
    # 2026-12-03: RecipeDef/Make_AM_LassoCloth is in the frozen capture only, ThingDef/AM_LassoCloth in its mod's XML).
    (re.compile(r"^Make_(?P<x>.+)$"), "ThingDef", "%s"),
)


class Answer(collections.namedtuple("Answer", "verdict why")):
    """verdict: one of VERDICTS; why: one sentence. `yes` is True only for IN_GAME."""
    __slots__ = ()

    @property
    def yes(self):
        return self.verdict == "IN_GAME"

    def __str__(self):
        return "%s  %s" % (self.verdict, self.why)


def _norm(p):
    p = str(p or "").strip().lower()
    return p[:-len("_steam")] if p.endswith("_steam") else p


def _type_matches(row_type, want):
    """A row's type is the DefDatabase type (captures) or the XML element, namespace removed (mod XML), which may be a
    subclass named for its base: ThingDef_AlienRace holds ThingDefs."""
    return row_type == want or row_type.startswith(want + "_") or row_type == "?"


def read_index(path):
    """-> (head {key: value}, {defName: [(type, packageId, sources)]}). Raises OSError/ValueError when unreadable."""
    head, by_name = {}, {}
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if line.startswith("# "):
                k, _, v = line[2:].partition(": ")
                head[k] = v
                continue
            parts = line.split("\t")
            if len(parts) != 4:
                raise ValueError("%s: a row is not type, defName, packageId, sources: %r" % (path, line))
            by_name.setdefault(parts[1], []).append((parts[0], _norm(parts[2]), parts[3]))
    if not by_name or "full_list" not in head:
        raise ValueError("%s holds no rows or no full_list line" % path)
    return head, by_name


def read_full_list(path):
    a = ET.parse(path).getroot().find("activeMods")
    ids = {_norm(li.text) for li in a.findall("li") if (li.text or "").strip()} if a is not None else set()
    if not ids:
        raise ValueError("%s lists no mod" % path)
    return ids


def long_path(p, nt=None):
    """-> p as a Windows extended-length path (\\\\?\\ or \\\\?\\UNC\\) when nt (default: this is Windows), else p. Under
    python.exe a clone reached as \\\\wsl.localhost\\... passes the 260-character limit on a deep def file (Ignition visit
    1, 2026-12-04: a RimStarWars Armoury def at 268 characters made every scene's def lookup raise FileNotFoundError)."""
    if not (os.name == "nt" if nt is None else nt) or p.startswith("\\\\?\\"):
        return p
    return "\\\\?\\UNC\\" + p[2:] if p.startswith("\\\\") else "\\\\?\\" + p


def read_ours(src):
    """-> ({defName: [(element, mod folder)]}, {packageId}) for every mod under src/<tier>/<Mod>/ (Defs and Patches XML)."""
    import def_index_build as B
    by_name, pids = {}, set()
    src = long_path(src)
    for tier in sorted(os.listdir(src)):
        tdir = os.path.join(src, tier)
        if not os.path.isdir(tdir):
            continue
        for mod in sorted(os.listdir(tdir)):
            mdir = os.path.join(tdir, mod)
            about = os.path.join(mdir, "About", "About.xml")
            if not os.path.isfile(about):
                continue
            try:
                pid = _norm(ET.parse(about).getroot().findtext("packageId"))
            except ET.ParseError:
                pid = ""
            if pid:
                pids.add(pid)
            for dp, dn, fn in os.walk(mdir):
                dn[:] = [d for d in dn if d not in SKIP_DIRS]
                rel = os.path.relpath(dp, mdir).replace(os.sep, "/").split("/")
                if not ({"Defs", "Patches"} & set(rel)):
                    continue
                for f in fn:
                    if f.lower().endswith(".xml"):
                        for t, n in B.file_defs(os.path.join(dp, f)):
                            by_name.setdefault(n, []).append((t, "%s/%s" % (tier, mod)))
    return by_name, pids


class GameDefs(object):
    """The accessor over one cut list, one def index, one full list and one source tree. The index, full list and cuts are read once.
    Post-cut lookups and censuses read our source once per operation."""

    def __init__(self, index=INDEX, cuts=None, full_list=FULL, src=SRC):
        self.index_path, self.full_path, self.src = index, full_list, src
        self._cuts = cuts                    # a cherrypicker.Cuts, or None: cherrypicker.load("ship") when first needed
        self._cuts_err = None
        self._index = self._index_err = None
        self._full = self._full_err = None
        self._ours = None

    # ---------------------------------------------------------------- the parts
    def cuts(self):
        if self._cuts is None and self._cuts_err is None:
            try:
                import cherrypicker
                self._cuts = cherrypicker.load("ship")
            except (OSError, IOError, ET.ParseError) as e:
                self._cuts_err = "the SHIP Cherry Picker list could not be read: %s" % e
        return self._cuts

    def index(self):
        if self._index is None and self._index_err is None:
            try:
                self._index = read_index(self.index_path)
            except (OSError, ValueError, EOFError) as e:
                self._index_err = "the def index %s could not be read: %s" % (self.index_path, e)
        return self._index

    def full(self):
        if self._full is None and self._full_err is None:
            try:
                self._full = read_full_list(self.full_path)
            except (OSError, ValueError, ET.ParseError, AttributeError) as e:
                self._full_err = "the full list %s could not be read: %s" % (self.full_path, e)
        return self._full

    def ours(self):
        if self._ours is None:
            self._ours = read_ours(self.src) if os.path.isdir(self.src) else ({}, set())
        return self._ours

    def uncovered(self):
        """-> the full-list mods that are not ours and that the index was not built on (sorted)."""
        head = self.index()[0]
        seen = set(head.get("full_list", "").split(","))
        return sorted(p for p in self.full() - seen - self.ours()[1] if not p.startswith("mandrake."))

    # ---------------------------------------------------------------- the questions
    def defined(self, def_type, def_name):
        """-> (verdict, why) BEFORE Cherry Picker: IN_GAME (a full-list mod or ours defines it), RETIRED, ABSENT or
        UNMEASURED. The census asks this of each cut key; ask() asks it after the cut check."""
        for t, mod in self.ours()[0].get(def_name, ()):
            if _type_matches(t, def_type):
                return "IN_GAME", "our source %s defines %s %s" % (mod, def_type, def_name)
        if self.index() is None:
            return "UNMEASURED", self._index_err
        if self.full() is None:
            return "UNMEASURED", self._full_err
        full = self.full()
        rows = [r for r in self.index()[1].get(def_name, ()) if _type_matches(r[0], def_type)]
        on = lambda r: not r[1] or r[1] in full  # noqa: E731  (no packageId: made in C# by the load that saw it)
        live = [r for r in rows if ("X" in r[2] and r[1] in full) or ("C" in r[2] and on(r))]
        if live:
            return "IN_GAME", "%s defines %s %s" % (live[0][1] or "a full-list load (made in C#)", def_type, def_name)
        made = [r for r in rows if "F" in r[2] and on(r)]
        if made:
            # In the frozen load only, and in no full-list mod's XML: C# made it then. A kept type the full-list capture
            # would hold; a deleted type it cannot show when cut, so its generator's sibling decides.
            if def_type not in DELETED_TYPES:
                return "RETIRED", "%s %s was made in C# by the frozen load only: no full-list XML or capture holds it" % (
                    def_type, def_name)
            for pat, st, sname in GENERATED_SIBLINGS:
                m = pat.match(def_name)
                if m:
                    sib = sname % m.group("x")
                    if self.defined(st, sib)[0] == "IN_GAME":
                        return "IN_GAME", "C# of a full-list load makes %s %s: its sibling %s %s is defined" % (
                            def_type, def_name, st, sib)
                    return "RETIRED", "C# made %s %s in the frozen load only: no full-list mod defines its sibling %s %s" % (
                        def_type, def_name, st, sib)
            return "UNMEASURED", "C# makes %s %s, a type that Cherry Picker deletes when it cuts it, so no capture can " \
                "show it; read a full-list Player.log" % (def_type, def_name)
        if rows:
            pids = sorted({r[1] or "C# of the frozen load only" for r in rows})
            return "RETIRED", "%s %s is defined only by %s, which is not on the full list" % (
                def_type, def_name, ", ".join(pids[:3]))
        other = sorted({r[0] for r in self.index()[1].get(def_name, ())} |
                       {t for t, _m in self.ours()[0].get(def_name, ())})
        gap = self.uncovered()
        if gap:
            return "UNMEASURED", "no %s %s in the def index, and the index has not seen %d full-list mod(s): %s; " \
                "build it again (def_index_build.py)" % (def_type, def_name, len(gap), ", ".join(gap[:4]))
        return "ABSENT", "no mod of the full list and no source of ours defines %s %s%s" % (
            def_type, def_name, " (it exists as %s)" % ", ".join(other) if other else "")

    def ask(self, def_type, def_name, reuse_source=False):
        """-> Answer: is `def_type` `def_name` in the game, after Cherry Picker. Our source is read again at each call, except
        when `reuse_source`: the caller's asks are one operation (the scene library in one scene process), which reads our
        source once (one read walks every mod folder: about 25 s from Windows python.exe over the WSL share)."""
        if not def_type or not def_name:
            return Answer("UNMEASURED", "a def is asked by its type and its defName, not %r/%r" % (def_type, def_name))
        cuts = self.cuts()
        if cuts is None:
            return Answer("UNMEASURED", self._cuts_err)
        if cuts.cut(def_type, def_name):
            return Answer("CUT", "the SHIP Cherry Picker list cuts %s/%s, and every mod list loads it: the game does not "
                                 "have it" % (def_type, def_name))
        if not reuse_source:
            self._ours = None
        return Answer(*self.defined(def_type, def_name))

    def census(self):
        """-> {"keys": n, "orphans": [key], "by_package": {pid: n}, "unmeasured": [key], "not_in_frozen": n}: each cut key
        of the SHIP list whose def no mod of the full list (or ours) defines. The sweep's acceptance reads 0 orphans."""
        cuts = self.cuts()
        if cuts is None:
            raise IOError(self._cuts_err)
        self._ours = None
        orphans, unmeasured, by_pkg, not_frozen = [], [], collections.Counter(), 0
        for key in sorted(cuts.keys):
            t, n = key.split("/", 1)
            v, why = self.defined(t, n)
            rows = [r for r in (self.index() or ({}, {}))[1].get(n, ()) if _type_matches(r[0], t)]
            if not any("F" in r[2] for r in rows):
                not_frozen += 1
            if v == "UNMEASURED":
                unmeasured.append(key)
            elif v != "IN_GAME":
                orphans.append(key)
                by_pkg[(sorted({r[1] for r in rows}) or ["(no mod defines it)"])[0] or "(made in C#)"] += 1
        return {"keys": len(cuts.keys), "orphans": orphans, "by_package": dict(by_pkg), "unmeasured": unmeasured,
                "not_in_frozen": not_frozen}


_DEFAULT = []


def default():
    if not _DEFAULT:
        _DEFAULT.append(GameDefs())
    return _DEFAULT[0]


def in_game(def_type, def_name, reuse_source=False):
    """-> Answer for `def_type` `def_name`, after Cherry Picker, from the default accessor (`reuse_source`: GameDefs.ask)."""
    return default().ask(def_type, def_name, reuse_source=reuse_source)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    g = default()
    if argv[0] == "census":
        try:
            c = g.census()
        except IOError as e:
            print("COULD NOT LOOK: %s" % e)
            return 2
        print("cut keys: %d (MEASURED, SHIP list); whose def no full-list mod defines: %d; unmeasured: %d; not in the "
              "frozen dump: %d" % (c["keys"], len(c["orphans"]), len(c["unmeasured"]), c["not_in_frozen"]))
        for pid, n in sorted(c["by_package"].items(), key=lambda kv: -kv[1]):
            print("  %5d  %s" % (n, pid))
        for k in c["orphans"][:20] + c["unmeasured"][:20]:
            print("  %s  %s" % (k, g.defined(*k.split("/", 1))[1]))
        return 2 if c["unmeasured"] and not c["orphans"] else (1 if c["orphans"] else 0)
    rc = 0
    for q in argv:
        t, _, n = q.partition("/")
        a = g.ask(t, n)
        print("%s  %s" % (q, a))
        rc = max(rc, 2 if a.verdict == "UNMEASURED" else 0)
    return rc


if __name__ == "__main__":
    sys.exit(main())
