---
id: RIMMANDRAKE_STOP_GMAIL_ADDRESS_ON_PUBLIC_COMMITS_OUTSIDE_UNITS
title: Public RimMandrake commits from Archmagi clones outside pipeline units still carry the Gmail address
project: rimmaster
type: bug
status: open
owner: lukas
created: 2026-12-17T16:32:36-08:00
updated: 2026-12-17T16:32:36-08:00
effort: 30m
source: manual
check: "{\"reason\":\"needs a reading of origin after a day of commits\",\"review_by\":\"2026-12-31\",\"type\":\"gap\"}"
---

Measured 2026-12-17: origin/main of the PUBLIC Lmandrake/RimMandrake carries 26,979 commits authored lukas.mandrake@gmail.com (2026-09-01 .. today; 2,976 in the last 7 days), from Archmagi clones with no repo-local user.email (~/rm/dispatch, roles/Operations, roles/Conductor, roles/artpiped, nightly, pulse-deploy, archrunner, reds-proof) that fall back to the global Gmail identity. RimMandrake b3074d60 (RimFlow drop-ins) fixes every commit made inside an rm-*/testq-*/timer-guard/account-plan unit; a commit made in those clones outside a unit still carries Gmail. Fix: give each Archmagi clone repo-local user.email 313496996+Lmandrake@users.noreply.github.com (scratch_clone.set_identity does this for scratch clones only), or have role_clones.ensure and the dispatch/deploy setup call set_identity. History is not rewritten (never rewrite). Acceptance test: on Archmagi, for d in ~/rm/*/ ~/rm/roles/*/; do git -C $d config --local user.email; done prints the noreply address for every clone (fails today on 8 clones), and git log --since=1.day --author=lukas.mandrake@gmail.com origin/main is empty a day after the fix.

## Log
- 2026-12-17T16:32 mt-515497/ticket: new (manual)
