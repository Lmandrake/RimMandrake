# Gimme Some Slack 0.3.0 in-game plan

Read-only plan for visit 1. Both runs used build `402091b312`, its test table and the real carried rows.
The second run substituted the fixed relation in `maturation.ingame_to_run`. See every check's decision
before and after and one reason for each check in the plan. [Per-check results](gss-030-plan.tsv)

| Reading | Before | After |
| --- | ---: | ---: |
| Touched by the recorded change | 213 | 212 |
| No prior row | 13 | 13 |
| Unreadable relation | 0 | 0 |
| Prior PASS carried | 0 | 1 |
| Stage 6 checks planned | 226 | 225 |

`sc_statics_new_game` carries its site-checked PASS from `b77e4e3144`. The older reading counted the
module docstring edit in the validation scripts as shared setup. The scene's own code and C# declarations do
not give another reason to rerun it.

The real version comparison includes 188 carried rows from `1e22ca37eb` and 19 from `b77e4e3144`.
Most remaining checks declare a changed C# file whole. Those declarations cover cord building and drawing,
the shock switch and aerial wire behavior among other changes made since the rows were recorded.
Two checks exercise the whole mod. The 13 checks with no prior row still need their first reading.
The earlier planted C# evidence also found that `CordSlacken.Unbend` and `AerialMath.UnkinkFallen` run in
many scenes. [Earlier planted C# comparisons](../../2026-11-21-rerun-only-related/evidence/gss_030_plant_reach.out.json)

The shared-file certificate fixture carries the sibling Python entry's old red-seen record. Edits to the
selected assertion, its helper or their shared dispatcher require new evidence. On the real 0.3.0 table the
stale red-seen records still give 10 refusals across bars under the existing content rule. The relevant tests
do not declare a Python entry the command can be traced to. Green certification still uses declared input
content. The change provides no basis to lift the `stage:in_game` stop.

The first-version fixture has no rows. Stage 6 plans `sc_a`, `sc_b`, `sc_c`, `sc_blank`, `sc_whole`,
and `sc_full`. Every in-game check is scheduled and no rows carry. All evidence here was gathered offline.

Gemini returned no significant findings in the blind read of the patch. The final regression checks also cover
an opaque registry rebinding and a compound certificate command, both of which require fresh evidence.
