#!/usr/bin/env python3
"""to_ledger.py : the pictures that install.py and icons.py wrote into this clone's StarWarsRaces, entered in the art ledger (./publish refuses a picture the ledger does not know)."""
import pathlib, subprocess, sys
if '-h' in sys.argv or '--help' in sys.argv: sys.exit(print(__doc__))
MOD = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(MOD.parents[1] / "RimMandrake/Utils/art"))
import artledger as A  # noqa: E402
HERE = "script:src/RimStarWars/StarWarsRaces/_artsrc/hutt_one_body/"
T = MOD / "Textures/RimMandrakeSW"
for p, by in [(p, "install.py") for p in sorted((T / "Hutt").glob("*.png"))] + [(T / "Icons/Xenotypes/Xeno_Hutt.png", "icons.py"), (T / "Icons/Genes/Gene_HuttHead.png", "icons.py")]:
    new = p.read_bytes()
    # the ledger replaces only a picture that it knows: put the committed one back first
    subprocess.run(["git", "-C", str(MOD), "checkout", "-q", "HEAD", "--", str(p)], stderr=subprocess.DEVNULL)
    print(p.name, A.install_bytes(p, new, reason=HERE + by).get("status"))
