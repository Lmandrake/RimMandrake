# Native form deadline representability

Before repair, the shipped Forms kernel adds duration to an `int` game tick
without checking representability. Near `Int32.MaxValue`, a valid6000-tick
quench duration wraps into an already-due negative deadline. Lash, rearing and
scratch clocks share this defect. Float-to-int duration conversion also accepts
nonfinite or out-of-range inputs through unchecked casts.

Range: retain existing finite normal timing, midpoint rounding, float arithmetic
order and the existing1-tick scratch,60-tick lash,0.05-hour rear and0.1-day quench
floors. Vary integer clocks over ordinary, negative/sentinel and dense final8192
ticks; vary durations below their floor, at zero, ordinary defaults, threshold
neighbors, huge finite values, NaN and both infinities. For rearing vary current
deadline and Stall scaling independently, including zero scaling and repeated
extension. The oracle uses a widened mathematical sum; no wrapping or silent
clamping can represent a future tick beyond the native integer clock.

An impossible duration or deadline is refused before scratch damage, lash
damage, quench explosion/message or rear-state mutation. A rejected rear does
not send an alert or newly reveal a pawn, and a rejected burst is not counted.
An independently still-active original rear deadline continues to reveal pawns
even when an attempted extension cannot be represented. The
public method names remain available for native observers; their result must
distinguish refusal. Actual leaf caller bodies compile into controlled offline
edge stubs to prove side-effect ordering, while the shipped pure kernel supplies
the real decisions. Existing walking, hoard and normal timing fuzz remain
separate challenge cases. Geometry, seeds, graphics, damage scaling and loaded
game callbacks are not varied: this change decides clock representability only.

Command: `python3 src/RimMandrake/LeaningScrub/selftest_forms_timing.py`.
No game, bridge, deploy, real `Find` or native callback runs in this instrument.
