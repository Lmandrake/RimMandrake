# Twitcher and Thornhold: range declared before implementation

This Stage 3 batch builds observation instruments for twitcher, thornhold_quills,
thornhold_den_stand, thornhold_quill and thornhold_den. Product behavior remains
subject to the independent census and the later gated live pass.

Twitcher varies growth below/at/above the shipped threshold, settings master/lash
switches, damage/recovery factors, eligibility (standing, downed, dead, airborne),
inside/edge/outside contact, competing victims, initial/spent/recovered clocks and
mid-recovery reload. Positive cycles read two attributed strikes separated by the
saved recovery clock, spent exclusion, inspect and visible pose. Airborne is an
existing state read only; no flight is driven. Generator varies clock origin,
growth, recovery factors, damage factors and identities. The UI ranges are damage
0.25..3 and recovery 0.25..4 (RM_LeaningScrubMod.cs sliders). Upper recovery
uses consecutive bounded phases; the zero-damage kernel challenge is outside the UI. Challenge cases include
random art passing correct inspect, repeated spent strike and a reset saved clock.

Quill varies real quill combat versus food hunting and ordinary non-quill tools,
armor blocking versus penetrated damage, target body size and exact source/target
identity. Read the real melee event and wound together with immediate venom delta;
exclude nearby vine contact. The DamageDef adds venom through vanilla additional
hediffs, with no shared-contact-venom switch on that path. Therefore a hypothetical
shared-contact toggle is not a quill exclusion. Shipped rate 0.015 per damage and
inverse body size come from RM_LeaningScrub_FaunaDamage.xml; this instrument reads
that file's rate. Positive and fully blocked strikes are separate cases.

Den varies nearest/reachable vine choice including ties, blocked and absent vines,
stand/master/den switches, wild/tamed/downed animal, peaceful passerby versus actual
external violence, inside/on/outside the den radius, attacker departure/downing/
despawn, reload and den removal. Positive observations trace the damage hook,
scoped target, bounded recovery and return to the den; a direct ProofStand or
StartStand call cannot establish the trigger. The range tests nearest reachable
selection without inheriting the implementation's forty-candidate cap.

Limits derive from shipped fields (growth/recovery/radii), engine integer clocks,
and the scene contract's 6000-tick phase. Floating comparisons allow 1e-6 relative
or absolute serialization error, not gameplay variance. The finite generator is
not every game: it excludes engine rendering, real pathfinding, combat probability,
loaded-def construction, arbitrary third-party patches, map generation and sound.
Those require the actual small-list live pass and sealed fresh look. Synthetic
records prove only the instruments, never the current mod. Every result prints
worst violated predicates, limit zero and the number of observation arms read.

2026-12-12 native-record repair range, before edits: den boundary uses actual integer den/defender cells across translations and all four rotations; inside displacement(2,0), boundary(6,0), first lattice point beyond the radius(6,1), distance sqrt(37). Vary reported defender distance independently to reject invented non-lattice readings. Master-off and den-off are switched after an original den was selected; both release it and restore the original tether, while stand-only off retains its den. Challenge a retained master-off den and mismatched cells/distance. Limits6/30 remain shipped fields. No live behavior follows from these instrument fixtures.

Native WhyNotStand reads defending pawn.Position minus den; the independently captured adjacent attacker cell is retained but never substituted for that radius. Challenge inside and outside adjacent attackers at an exact-boundary defender.
