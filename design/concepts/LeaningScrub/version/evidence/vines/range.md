# Vine contact, Walking and Weeper: range declared before code

This batch builds three observation instruments for four locked bars. Synthetic
records exercise the instruments; only a later gated live pass can decide the mod.
No shipped behavior or bar is changed.

Contact covers all sixteen named loaded forms, including both Sleeper states,
Hollow's wider free band and absent contact, and Walking/Sworn's marked-thorns
path. Each form is read at bodies 0.79, 0.8, 1, 1.5, 1.51 and just below/at/above
its effective free and block thresholds. Each size has baseline, young, armed,
smothered, immune, already airborne, contact-off, passability-off, zero multiplier
and nonlethal arms. Sworn mark exemption and Sleeper wake remain in their own
scenes; all contact actors here are unmarked. Crossing and stationary residence
are separate observations: a blocked crossing cannot prove absence of contact.
Read actual loaded components after patches, not four representative lanes.
Read real path cells, matched bare travel time, attributed scratch and immediate
venom/wound changes. Strict greater-than blocking, independent settings and young
runner safety are separate predicates. No flyer flight is driven.

Walking varies actual Gale transitions (twice), no onset, master/feature off,
map cap, trimming then regrowth, connected smother with a separate positive stand,
and roof/zone/floor/building/plant destinations. Natural/edge arms include young
front and tail cane. Observe natural MapComponent transitions, never direct Walk
or proof calls. Trace the production tail draw and eligibility, rather than
requiring every probabilistic tail to die. Caps count new runners before tail
removal. Wind directions (72 headings) and integral positions vary;
RM_LeanKernel.Step rounds both coordinates after a one- or two-cell step; serialization is not a
permitted gameplay displacement. Developed cells stay unchanged.

Weeper varies mature/young/master-off/feature-off, pollution-off, cap reached,
map edge, cumulative budget across reload and cleanup of polluted ground.
Preserve real long-tick opportunities and random draws. Pools and pollution are
independent; no pollution below cap alone does not prove output. Successful clean
opportunities consume one lifetime budget each, even if later cleaned. Read the
saved and loaded counter and output after reload. Shared contact/barrier and
actual loaded description are read separately. The Scrub master switch releases
the size barrier through RM_LeaningScrubMod.cs Register, while the shared contact
service stays independent. Pool chance 0.1, radius 2 and
cap 12 originate in RM_CompProperties_Weeper; Walking step 2, growth .05, tail
chance .5 and yield 10 originate in RM_CompProperties_Walking and its shipped def.
Contact thresholds and doses originate in the loaded comps; common block 1.5 and
half-growth safety come from the locked bar and shipped patch. Float tolerance
1e-6 permits serialization error only. A float32 challenge reads the actual
single-precision values of loaded .8/.2 thresholds and bodies. Matrix labels
round to five decimals, matching the declared 0.00001 boundary sampling; the
strict band comparison still uses the original observed numbers. The 6000-tick phase bound comes from the
existing scene contracts, not a gameplay deadline. Random opportunity windows
are declared before collection; no observed successful opportunity is UNMEASURED,
never a product PASS. Keep production-clock boundaries in the existing C# kernel
tests; this batch adds no duplicate gameplay implementation.

The finite generator varies identities, clocks, positions, winds, thresholds and
budget boundaries. Dense challenges surround strict body-size and budget edges.
It excludes actual engine jobs, rendering, RNG distribution, loaded inheritance,
third-party patches and save serialization; original game evidence and sealed
fresh looks decide these. Every reader prints worst violated predicates, limit
zero and count of arms read. Missing channels remain UNMEASURED.

The precision/boundary overlap has two regions. Loaded .8/.2 float32 metadata
can differ from decimal labels without changing a free or armed state: accept
that representation. The blocking threshold 1.5 is exactly representable; its
next float32 neighbor, 1.5000001192092896, is genuinely above it and belongs in
the blocked region. Rounded matrix labels alone let that neighbor replace the
equality witness, a false pass reproduced by the separate equality challenge.
The same substitution also hid the free-threshold equality case when replaced
by its lower neighbor. One rule covers both: the matrix requires an actual
exact-loaded-threshold observation for each free- or block-equality label. Original floats still decide bands. This resolves the two
requirements by separating case labeling from the equality witness, with no
change to the owner's strict greater-than bar or the serialization tolerance.
