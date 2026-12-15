A mod's range port cannot be partial: range_live.py read_gate refuses a range.json whose scenes or bars differ from live_plan.md, so porting only the spoiled scenes leaves the live gate shut. Scope a port as the whole live plan.

The same gate shuts when a new bar adds a live-plan scenario later: DirectSun's drawn_shade_is_real_shade (2026-12-15) added ds_drawn_shade to live_plan.md only, so maturation.py live-row refused every PASS row ('range scene bars differ from the live plan'). Add the range.json scene and the range module's SCENES entry in the same commit as the scenario.
item: RIMMANDRAKE_ROUTE_EXPLOSIVEKNOCKBACK_VISIT_ONE_FAILURES_BACK
