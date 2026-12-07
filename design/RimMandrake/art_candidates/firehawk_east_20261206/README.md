# FireHawk east flip-book candidate (2026-12-06)

Item: RIMMANDRAKE_ASK_FIREHAWK_EAST_KEPT_CHEST_RISES_ON_UPSTROKE. The kept flip-book S is unchanged; nothing is installed.

Rebuild: `python3 design/RimMandrake/art_candidates/firehawk_east_20261206/compose.py <outdir> design/RimMandrake/art_candidates/firehawk_east_20261206/cfg.json`
(reads the kept east frames 1-5 from the FireHawk texture folder; needs the full media checkout).

Why a script and not `flyer_cutout.py build`: master frame 2 has the wing folded over the back, so the cut-out plate is hollow;
the tool turns one wing layer by poses and cannot take the kept frame 1, 3 and 5 wings. Here frame 2 is the body in every
frame and each frame takes its wing region (cfg: replace / over / under polygons) from the kept frame of the same number.

Readings on the output (L0, offline): `flier_body_stabilize.py --set FireHawk --facing east --src <outdir>` exits 0:
LOCKED, exported-PNG body IDENTICAL, wings FLAPS. `--lines`: LEVEL (eye 0.0 px, chest 0.24 px; kept S: MOVING, 5-7 px).
A fresh Opus judge (not the maker) read the frames against `art_judge_brief.md`: PASS, no blocking Problem. Open polish, not blocking:
a 2-3 px step in the back line at x about 104 in frame 3, and a 4x2 px transparent gap at x 192-195, y 128-129 in frames 1 and 5.
Install is the user's act: `art install`.
