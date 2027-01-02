# Deploy field guard: boundary page

Code: `src/RimMandrake/Utils/deploy_field_guard.py`, used by `deploy_custom_mods.py` (`_field_guard`) and by the deploy script of the HanSolo starter
kit. Tests: `src/RimMandrake/Utils/selftest_deploy_field_guard.py` (offline).

Why: the game drops an XML field that the loaded DLL does not have, with one red line, and the mod goes on without it. On 2027-01-01 a new Droidworks
gave `<elsewhereAway>` to a def of an old Inhabited in four games. Each of the two deploys was right by itself.

## DOES NOT SURVIVE (not handled)

- **a-field-below-the-first-level.** Only the children of a def and of an element with `Class=` are judged.
- **a-name-that-stands-in-the-dll-for-another-reason.** `<tile>` of the same case was not seen: names are looked for, not members of one class.
- **a-game-without-its-assembly.** Without `Assembly-CSharp.dll` the guard says COULD NOT LOOK, and the deploy goes on.

## PROMISES

- **a-missing-field-is-named.** A mod whose XML gives a field that the DLL of the type does not have is named with its file, the type and the DLL, also
  when the DLL is the side that is deployed.
- **a-deploy-is-refused-for-its-own-mods-only.** A missing field that touches no mod of the deploy is not reported.
- **what-the-game-accepts-is-clean.** Fields of the game, of another mod's DLL that ours uses, and fields that a deployed patch takes off are clean. DLLs
  and patches are found at any depth of a joined mod. A leftover folder of ours that no list names is not judged.
- **a-type-that-is-not-deployed-is-not-judged.**
- **could-not-look-is-not-clean.** The command ends with 2, and the deploy prints COULD NOT LOOK.
