"""ancient_litter.py - the base game's "ancient" buildings that the Wreckage part takes off every new map, read offline.

The one copy of the rule outside the game: Source/Kernel/RM_WreckageKernel.cs `IsAncientLitter` over the rows of
Defs/RM_AncientLitterDefs/RM_AncientLitter.xml. selftest_ancient_litter.py holds the two against each other's words, and
prove_no_ancient_litter_live.py against a running game.

    litter(root)   -> {defName: label} of the buildings that no map of ours shows
    game(root)     -> Game: the def files of the base game and its five expansions
    data_root()    -> the game's Data folder on this machine, or None: then nothing here was read, which is not "no litter"
"""
import glob
import os
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
RULE = os.path.join(HERE, "Defs", "RM_AncientLitterDefs", "RM_AncientLitter.xml")
OFFICIAL = ("Core", "Royalty", "Ideology", "Biotech", "Anomaly", "Odyssey")
ROOTS = (os.environ.get("RIMWORLD_DATA") or "", "/mnt/c/Program Files (x86)/Steam/steamapps/common/RimWorld/Data",
         "/mnt/d/SteamLibrary/steamapps/common/RimWorld/Data")


def data_root():
    return next((r for r in ROOTS if r and os.path.isdir(os.path.join(r, "Core", "Defs"))), None)


class Game:
    def __init__(self, root):
        self.things, self.parents, self.steps, self.mutators = {}, {}, {}, {}
        for part in OFFICIAL:
            for f in glob.glob(os.path.join(root, part, "Defs", "**", "*.xml"), recursive=True):
                for d in ET.parse(f).getroot():
                    name = (d.findtext("defName") or "").strip()
                    if d.tag == "ThingDef":
                        if d.get("Name"):
                            self.parents[d.get("Name")] = d
                        if name and (d.get("Abstract") or "").lower() != "true":
                            self.things[name] = d
                    elif name and d.tag in ("GenStepDef", "TileMutatorDef"):
                        (self.steps if d.tag == "GenStepDef" else self.mutators)[name] = d

    def field(self, name, path):
        """The text of a ThingDef's field, its own or the nearest parent's."""
        d = self.things.get(name)
        while d is not None:
            v = d.findtext(path)
            if v is not None:
                return v.strip()
            d = self.parents.get(d.get("ParentName"))
        return None

    def buildings(self):
        return [n for n in self.things if self.field(n, "category") == "Building"]


def rule(path=RULE):
    """-> {"kept": {thing: why}, and each other list of the def by its name}."""
    d = ET.parse(path).getroot()[0]
    out = {k: [li.text.strip() for li in d.findall(k + "/li")] for k in ("skipSteps", "dangerSteps", "wallSteps", "relicSteps", "relicThings", "alsoLitter")}
    out["kept"] = {li.findtext("thing"): li.findtext("why") for li in d.findall("kept/li")}
    out["salvagePlaces"] = {li.findtext("mutator"): li.findtext("step") for li in d.findall("salvagePlaces/li")}
    return out


def is_litter(name, r):
    return name not in r["kept"] and ("Ancient" in name or name in r["alsoLitter"])


def litter(root, r=None, game=None):
    g, r = game or Game(root), r or rule()
    return {n: g.field(n, "label") or n for n in g.buildings() if is_litter(n, r)}
