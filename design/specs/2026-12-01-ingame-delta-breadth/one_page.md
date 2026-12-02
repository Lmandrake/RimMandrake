# How broad are the in-game reruns?

The plan (MEASURED) for Gimme Some Slack 0.3.0 schedules 225 of 226 checks. This page asks how much of that plan
comes from the change and how much comes from the size of each check's declared inputs.
[Source plan](../2026-12-01-slender-pipeline/ingame-delta/proof.md)

## 1. Census of test-table declarations

Count checks, their declared inputs, and the files shared by most checks in a mod.

## 2. What the Slack change reaches

Compare the target build with the build behind each prior result. Read planted faults, scene scripts, and
bridge calls for evidence of reach.

## 3. Ways to narrow the plan

Price each way to get a finer relation and account for missed regressions.

## 4. FlowWorks 0.2.0

Count the checks that would rerun if its most-declared C# files changed.

## Rule text owed

An unreadable relation keeps its own check due. Use this page to assess the existing in-game stop.
