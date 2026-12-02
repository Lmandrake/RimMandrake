"""The furnace-beast's roof exemption must load whenever Huge Things is active."""
import xml.etree.ElementTree as ET

READS = [
    "src/RimMandrake/Pyrelands/Defs/ThingDefs_Races/RM_PyrelandsFauna.xml",
    "src/RimMandrake/HugeThings/About/About.xml",
]


if __name__ == "__main__":
    fauna, huge_things = (ET.parse(path) for path in READS)
    package = huge_things.findtext("packageId", "").strip().casefold()
    extension = fauna.find(
        "./ThingDef[defName='RM_FurnaceBeast']/modExtensions/"
        "li[@Class='RimMandrake.TitanicCreatures.RM_TitanicExtension']"
    )
    assert extension is not None, "RM_FurnaceBeast lacks its Huge Things extension"
    requires = extension.get("MayRequire", "").strip().casefold()
    assert package and requires == package, f"Furnace-beast roof exemption needs MayRequire={package!r}, got {requires!r}"
    print(f"PASS: furnace-beast roof exemption is guarded by {package}")
