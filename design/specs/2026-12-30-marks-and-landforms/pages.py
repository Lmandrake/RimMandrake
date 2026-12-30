"""pages.py - write one hand-over page for each biome into biomes/, from ideas.py and the counts of build.py.

    python3 design/specs/2026-12-30-marks-and-landforms/build.py      (first: it writes counts.json)
    python3 design/specs/2026-12-30-marks-and-landforms/pages.py

A page says what folds into the biome's own map generator, how often, what it looks like there, what leaves the biome's
tiles, what a rule sets there, and which nature pass or ecosystem report exists for the biome.
"""
import json
import os

import ideas as I

HERE = os.path.dirname(os.path.abspath(__file__))
HANSOLO = "~/hansolo/concepts"

# the nature pass or ecosystem report of a biome, by path (found on Archmagi on 2026-12-30), and its class in NaturePass/BIOMES.md
REPORT = {
    I.CAU: ("nature pass, the first run of the prompt", HANSOLO + "/Cauldron/NATURE_PASS_RESULT.md; diagnosis " + HANSOLO + "/NaturePass/CAULDRON_DIAGNOSIS.md; livings " + HANSOLO + "/NaturePass/livings/RM_Cauldron.csv"),
    I.GT: ("ecosystem pass of 2026-12-25", HANSOLO + "/Greentide/ECOSYSTEM_PASS.md; pictures D:\\ClaudeWork\\art\\greentide-ecosystem-2026-12-25"),
    I.ROT: ("ecosystem pass of 2026-12-25", HANSOLO + "/TheRot/ECOSYSTEM_PASS.md; pictures D:\\ClaudeWork\\art\\therot-ecosystem-2026-12-25"),
    I.CON: ("ecosystem pass of 2026-12-25", HANSOLO + "/Contagion/ECOSYSTEM_PASS.md; pictures D:\\ClaudeWork\\art\\contagion-ecosystem-2026-12-25"),
    I.SCALD: ("sea floor repair of 2026-12-29, no nature pass", HANSOLO + "/NaturePass/SEAS_2026-12-29.md"),
    I.GREY: ("sea floor repair of 2026-12-29, no nature pass", HANSOLO + "/NaturePass/SEAS_2026-12-29.md"),
    I.TWI: ("sea floor repair of 2026-12-29, no nature pass", HANSOLO + "/NaturePass/SEAS_2026-12-29.md"),
    I.CHILL: ("sea floor repair of 2026-12-29, no nature pass", HANSOLO + "/NaturePass/SEAS_2026-12-29.md"),
}
PASS_CLASS = {I.CAU: "FULL PASS, first", I.ROT: "FULL PASS, second", I.SCR: "FULL PASS, third", I.WS: "FULL PASS", I.LS: "FULL PASS", I.CR: "FULL PASS",
              I.MI: "FULL PASS", I.FW: "FULL PASS", I.GT: "FULL PASS (livings and numbers are left)", I.CON: "FULL PASS (livings, numbers, more cover)",
              I.WEB: "LIGHT PASS", I.W: "FULL PASS, after the last paint", I.AB: "FULL PASS", I.S: "LIGHT PASS", I.FORGE: "LIGHT PASS", I.SL: "LIGHT PASS",
              I.GREY: "LIGHT PASS", I.SCALD: "LIGHT PASS", I.TWI: "LIGHT PASS", I.CHILL: "LIGHT PASS", I.SUMP: "ROSTER FIRST", I.BD: "ROSTER FIRST",
              I.UM: "ROSTER FIRST", I.PY: "LEAVE", I.WAR: "LEAVE", I.RC: "LEAVE", I.ICE: "LEAVE"}
# the folds that are the place itself: every map of the biome has them
ALWAYS = {("sand_forms", I.S), ("no_ore", I.S), ("dry_water", I.W), ("rot_ground", I.ROT), ("wet_ground", I.MI), ("wet_ground", I.FW),
          ("machine_city", I.RC), ("machine_city", I.WAR), ("fire_ground", I.FORGE), ("tar", I.SUMP), ("broken_rock", I.CR), ("swarm_country", I.FW), ("toxic_gas", I.CAU)}
# the called-out kinds that a biome's own generator makes (ideas.py says why, and NOTES below tells the builder)
FOLDED_HERE = {("Junkyard", I.RC), ("Junkyard", I.WAR), ("AncientHeatVent", I.RC), ("Oasis", I.WS)}
LOOKS = {
    "sand_forms": "Open dune fields with little growth; on rarer maps round pebbles, red iron sand, or soft pits that slow a walker. Junk, ruins and old structures still come: only the sand changes.",
    "dry_water": "A flat white pan of salt or a cracked lake bed in the low part of the map; a dry river bed that crosses it; a fan of old channels near a sea.",
    "no_ore": "Open ground with no ore veins and nothing under a deep drill; rock islands keep their ore.",
    "desert_plants": "A few food plants of ours in the lee of rocks, by the biome's roster.",
    "living_variety": "The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range.",
    "rot_ground": "Round sinkhole pools in the mat, a mould haze over the map, patches of glowing mycelium, and spores that a collector can gather.",
    "wet_ground": "Open pools and a lake among the trees, marsh and mud between firm ground, a river that spreads over its banks or slows to a chain of pools, an island in the river.",
    "swarm_country": "Nests of swarming insects, locusts that come for the grass, a great hive under high ground, foul air and more sickness.",
    "caves": "Small caves in the rock; on some maps water stands in them.",
    "broken_rock": "A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater.",
    "fire_ground": "Where heat below meets water: steam geysers and hot springs near that water, never spread evenly over the map. Lava in pools and flows and vents that throw fire only in a volcanic crater (the Forge). The Truestore page `design/truestore/geysers_and_vents.md` has this biome's row.",
    "toxic_gas": "A few geysers that breathe toxic gas, at the dead machines.",
    "machine_city": "Dead machine clusters, chunks of a fallen ship, old parts in the rock, and water that is sour or poisoned.",
    "tar": "Shallow and deep tar that nobody crosses or bridges.",
    "radiation": "A weak radiation over the whole map.",
    "shore_kind": "The beach is gravel and round stones, not sand.",
    "old_flesh": "Openings in the ground that lead to a cave of flesh; what lives there dies in strong sun.",
}


# what a table cannot say: the hand notes of a biome
NOTES = {
    I.WS: ["Water is this biome: every map has its pools, made by the biome's own oasis maker (`RM_TileMutatorWorker_Oasis`). No oasis mark stands on the world map here; 105 of the 107 tiles carry one today.",
           "Fire ground here is the hot seep oasis: near a volcano, on open flat ground, the pool is warmed from below and steam geysers may stand by it. No other water here steams (Truestore)."],
    I.RC: ["Heat vents are the breath of the machine city: the generator makes them on its maps (today 164 of 236 tiles carry `AncientHeatVent`). Outside this biome a heat vent is a called-out Old vent: a ruin in the cold country past the terminator.",
           "Junk is the place: `Junkyard` (77 tiles today) folds in here and is a called-out Junk field everywhere else.",
           "His word of 2026-12-28 makes this biome much less toxic. Keep toxic geysers rare, and put no radiation here."],
    I.WAR: ["Junk is the place: `Junkyard` folds in here and is a called-out Junk field everywhere else."],
    I.GT: ["His words of 2026-12-29: the oases in the jungle stood for open pools. Make open pools on some maps, with the life of a pool. The Conductor's proposal, not yet his ruling: some maps have a pool and some have none.",
           "Fire ground here is a rare geyser on the bank of the river, where the volcanic range is near: PROPOSED in the Truestore (geysers and vents), not his ruling."],
    I.FW: ["Open pools as in the Greentide: his words of 2026-12-29 on the oases of the jungle. The Conductor took the oasis marks off this biome on that day."],
    I.WEB: ["Open pools as in the Greentide: his words of 2026-12-29 on the oases of the jungle.",
            "Fire ground here is a few warm pools and no geyser: PROPOSED in the Truestore (geysers and vents), not his ruling."],
    I.CON: ["No steam and no hot spring here, though it stands on the volcanic peaks: its water is rain that runs off them (PROPOSED in the Truestore, geysers and vents). The 7 hot springs of today leave."],
    I.FORGE: ["The densest steam on the planet, and the only biome with magma vents and open lava (Truestore, geysers and vents)."],
    I.GREY: ["A sea is its floor: no coast, island, ice or beach mark belongs on a sea tile. 172 tiles carry `AnimalHabitat`. Check whether the Brine Elders (one on each tile, Truestore) stand on that mark before it leaves a tile.",
             "The small pools of brine round this sea are bodies of fewer than 10 tiles: the land beside them gets the shape pool shore."],
    I.TWI: ["A sea is its floor: no coast, island, ice or beach mark belongs on a sea tile."],
    I.SCALD: ["The sour and toxic lakes and the steam are the floor's own vent fields (world definition 13.5): the floor's generator makes them by the distance to the shore and to the Forge."],
    I.S: ["The rare rock with its cave is this biome's fortune (Truestore): a called-out Great cavern or Old quarry stands only on a mountain tile, and the small caves of a rock island stay the generator's own."],
    I.CR: ["Canyons are this biome: its generator makes them on every map; the rock walls of the canyon floor are cover (his card of 2026-11-19)."],
    I.CAU: ["Vents order this biome (the nature pass). A called-out Old vent here is one of the great ducts of the buried machine, not one of the biome's own small vents."],
}


def often(share, always):
    if always or share >= 0.6:
        return "every map"
    if share <= 0:
        return "1 map in 20 (new here)"
    return "1 map in %d" % max(2, min(50, round(1 / share)))


def main():
    with open(os.path.join(HERE, "counts.json"), encoding="utf-8") as fh:
        counts = json.load(fh)
    idea_of = {m: i for i in I.IDEAS for m in i["mutators"]}
    lm_idea = {m: i for i in I.IDEAS for m in i["landmarks"]}
    os.makedirs(os.path.join(HERE, "biomes"), exist_ok=True)
    index = []
    for b, name in I.NAMES.items():
        pb = counts["per_biome"].get(b)
        if not pb:
            continue
        n = pb["tiles"]
        out = ["# %s (`%s`): what folds into its map generator" % (name[0].upper() + name[1:], b), ""]
        out.append("A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.")
        out.append("")
        out.append("- Tiles of this biome on the planet: %d." % n)
        rep = REPORT.get(b)
        out.append("- Nature pass or ecosystem report: %s." % ("%s: `%s`" % rep if rep else "none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order"))
        out.append("- Its class in the nature pass: %s." % PASS_CLASS.get(b, "not in the table"))
        out.append("")
        out.append("## What the generator makes, on some maps")
        out.append("")
        out.append("The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).")
        out.append("")
        folds = []
        for i in I.IDEAS:
            if i["cls"] != "FOLD" or b not in i["homes"]:
                continue
            kinds = [(m, pb["kinds"].get(m, 0)) for m in i["mutators"] if pb["kinds"].get(m, 0)]
            always = (i["key"], b) in ALWAYS
            if not kinds and len(i["homes"]) > 6 and not always:
                continue                                    # an idea of every biome that this biome never had
            share = pb["fold_tiles"].get(i["key"], 0) / float(n)     # tiles, not marks: one tile may carry two kinds
            folds.append((i, kinds, often(share, always)))
        if folds:
            out.append("| what folds in | how often | what it looks like here | the kinds, with their tiles of today |")
            out.append("|---|---|---|---|")
            for i, kinds, how in folds:
                out.append("| %s | %s | %s | %s |" % (i["title"], how, LOOKS[i["key"]], ", ".join("`%s` %d" % k for k in kinds) or "none today"))
        else:
            out.append("Nothing folds into this biome.")
        out.append("")
        out.append("How often is today's share of the biome's tiles, so the planet keeps the variety that it has; \"every map\" is set by hand where the thing is the place itself. A builder may change a number with a reason.")
        out.append("")
        gone = []
        for m, c in sorted(pb["kinds"].items(), key=lambda x: -x[1]):
            i = idea_of[m]
            if i["cls"] == "DROP":
                gone.append("`%s` %d: dropped. %s" % (m, c, i["why"]))
            elif i["cls"] == "FOLD" and b not in i["homes"]:
                gone.append("`%s` %d: it is not at home here (its homes: %s)." % (m, c, ", ".join(I.NAMES[h] for h in i["homes"])))
            elif i["cls"] == "CALLED OUT" and pb["called_kinds"].get(m, 0) < c:
                if (m, b) in FOLDED_HERE:
                    gone.append("`%s` %d: it folds into this biome: the generator makes it, and the world map shows no mark of it." % (m, c))
                else:
                    gone.append("`%s` %d: a called-out mark; the plan places %d on this biome's tiles (`called_out_tiles.csv`)." % (m, c, pb["called_kinds"].get(m, 0)))
        if NOTES.get(b):
            out.append("## Notes for the builder")
            out.append("")
            out.extend("- " + x for x in NOTES[b])
            out.append("")
        out.append("## What leaves this biome's tiles")
        out.append("")
        out.extend(["- " + g for g in gone] or ["Nothing."])
        out.append("")
        out.append("## What a rule sets here")
        out.append("")
        rules = []
        if pb["coast"]:
            rules.append("Sea coast, by the real neighbours: " + ", ".join("%s %d" % kv for kv in sorted(pb["coast"].items())) + ".")
        if pb["relief"]:
            rules.append("High ground, by the heights of the neighbours: " + ", ".join("%s %d" % kv for kv in sorted(pb["relief"].items())) + ".")
        if pb["river"]:
            rules.append("River marks, by the river links: " + ", ".join("%s %d" % kv for kv in sorted(pb["river"].items())) + ".")
        rules.append("Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.")
        out.extend("- " + r for r in rules)
        out.append("")
        out.append("## Called-out marks that the plan puts on this biome's tiles")
        out.append("")
        out.append(", ".join("%s %d" % kv for kv in sorted(pb["called"].items())) + "." if pb["called"] else "None.")
        marks_now = sum(pb["landmarks"].values())
        out.append("")
        out.append("Today %d tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`." % marks_now)
        out.append("")
        fname = b.replace("RM_", "").replace("RUT_", "") + ".md"
        with open(os.path.join(HERE, "biomes", fname), "w", encoding="utf-8") as fh:
            fh.write("\n".join(out))
        index.append((name, fname, n, len(folds), rep[0] if rep else "none yet"))
    with open(os.path.join(HERE, "biomes", "README.md"), "w", encoding="utf-8") as fh:
        fh.write("# The biome pages\n\nOne page for each biome of the planet. They go to the biome builders after the user's answer; the Conductor sends them.\n\n")
        fh.write("| biome | page | tiles | folds | nature pass or ecosystem report |\n|---|---|---|---|---|\n")
        for row in index:
            fh.write("| %s | `%s` | %d | %d | %s |\n" % row)
    print("%d pages" % len(index))


if __name__ == "__main__":
    main()
