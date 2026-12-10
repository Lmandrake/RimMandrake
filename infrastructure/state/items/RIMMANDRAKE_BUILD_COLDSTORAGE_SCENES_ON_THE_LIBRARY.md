# RIMMANDRAKE_BUILD_COLDSTORAGE_SCENES_ON_THE_LIBRARY

Cold Storage 0.1.0 instrument work, written at Designer stage 3 (run rm-role-designer-1796925312, 2026-12-10). The
twelve acceptance scenes of `design/concepts/ColdStorage/scenes.json` name entry points
`src/RimStarWars/ColdStorage/coldstorage_scenes.py::scene_<id>` (the path after
RIMMANDRAKE_MOVE_COLDSTORAGE_INTO_STAR_WARS_TIER). None exists.

## What changes

- One Python module on the scene library (`python3 src/RimMandrake/Utils/scene.py help`) with one function per scene:
  its contract, its asserted start, its action, its expected reads, its control and its restore, as `scenes.json`
  writes them.
- The live proof's C# probe (`Source/RM_ColdStorageProof.cs`, clauses A1 to A6 of `coldstorage_live_proof.py`) leaves
  the shipped DLL; what Python cannot reach goes into the bridge's C# (`design/RimMandrake/standing_rulings.md` §What
  Python cannot reach goes into the bridge's C#). Item `COLD_STORAGE_PROOF_VERIFY_ROT_RATES_LIVE` closes when these
  scenes decide its claims (`design/concepts/ColdStorage/version/bundle_0_1_0.md`).
- Reads the bars need: rot progress and frozen state per stack, the temperature a unit reports for its cells, inspect
  strings, room ids and cell counts, encased contents (def, count, rot, ingredients), sealed days to aging, each def's
  owning package, research tab positions.

## Acceptance test

Offline, deterministic (fails before the work, 2026-12-10: 12 missing):

    python3 -c "import re,sys,json,os; d=json.load(open('design/concepts/ColdStorage/scenes.json')); p='src/RimStarWars/ColdStorage/coldstorage_scenes.py'; s=open(p).read() if os.path.exists(p) else ''; miss=[x['entry_point'].split('::')[1] for x in d['scenes'] if not re.search(r'(?m)^def %s\b'%x['entry_point'].split('::')[1],s)]; print('FAIL' if miss else 'PASS', len(miss),'missing'); sys.exit(1 if miss else 0)"

Then each scene's `scene.contract` runs offline without error; the live run is the version's live pass.
