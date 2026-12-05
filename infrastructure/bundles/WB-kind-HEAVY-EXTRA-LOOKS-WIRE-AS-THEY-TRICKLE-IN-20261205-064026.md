# Work bundle WB-kind-HEAVY-EXTRA-LOOKS-WIRE-AS-THEY-TRICKLE-IN-20261205-064026, state

Machine: Archmagi. Clone shaped `--full` (the art guards and the recolour read PNGs). Group 1 of 1 done.

| ticket | class | outcome | commits |
|---|---|---|---|
| `EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN` | REAL | 34 more looks wired (92 -> 62 unwired); the rest waits for the Conductor's method call | c64b78a262 (code), 6932d1552f (art), fresh-reader repair 9ae666813e |

## What this run did

- The Conductor's note of 2026-11-27: no fourth drawn round when round 3 rejects over half. Round 3 (Codex judge,
  2026-12-02, after the view fit) rejected about 70 percent. So no redraw was filed.
- New method, colour variants only: `src/RimMandrake/Utils/art/xart_recolour.py` recolours the adult's kept east,
  south and north with one Lab colour map read from the drawn variant east. `xart_drive.py recolour` makes them;
  status `RECOLOURED`; `spec` uses them (candidate `rc<ver>`); `refile --failed` skips a look whose pictures exist.
- 72 open variants: 56 made, 9 NOALIGN (drawn variant east is another form), 7 TOOCLOSE (pattern-only variant).
- Judge (art_eval runs `xart_20261205_rc0..rc3`): 34 ACCEPT (installed, wired), 22 REGEN.
- Fresh reader of c64b78a262: xart_recolour PASS; selftest east-alpha gap repaired by the reader (9ae666813e); its
  xart_drive finding withdrawn (filing a redraw for a rejected recolour would restart the forbidden round).

## What is left (62 unwired texture paths), for the Conductor

- 22 recoloured variants REGEN. Their blocking codes describe the creature's design, which a recolour copies from the
  adult unchanged: DEPARTURE_MISSING, CANON_MISS, STYLE_OFF, F_SIZE_JUMP (Sootgrazer, Thurrock), F_NORTH_FACE
  (Dhuvvox, Screecher), X_CROP (Visceral). Options: demote a finding the adult's kept views share on a program
  recolour (like `polish_when_kept_facing_shares`, a judge-policy change), or fix the adult art first.
- 23 young looks: drawn three rounds, still rejected (anatomy, canon, scale). Needs a method choice, not round 4.
- 16 refused variants (NOALIGN: Sipper, Ossivel, SumpMouse, Ullai, Vennick, FeralNerf, Pufferpig, Qormot,
  ScrapNestBird; TOOCLOSE: CanopySwinger, Krizzak, Noolim, SootGristleswarm, Krykna, Pikobis, Silooth).
- Known blockers: Vellak young (pack overlay), the female INSTALLED pack look, Hesuun's one-picture variant.

## Not run

- Live L1 load of the 33 edited def files. Offline: every def parses; xart_wired.py reads each wired look's three
  textures installed. Command: deploy each touched mod on a free game's small list, then
  `modcheck run <Mod> --chains defs_resolve,core_species_spawn`.
