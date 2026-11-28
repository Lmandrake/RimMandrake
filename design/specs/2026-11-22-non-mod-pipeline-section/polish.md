# Polish beside design/specs/2026-11-22-non-mod-pipeline-section/boundary.md

## (fresh read, WB-pipeline-read-rimflow-20261128-232156, 2026-11-28)

- `boundary.md` open-tickets-in-groups-by-why-not-started: `group_of` puts a live run ("running") before the lane tick's row; the code comment says why, and the page wording puts the tick's decision first.
- `boundary.md` DOES NOT SURVIVE: not handled: a ticket the lane launched stays non-mod in `page_class`; when `mod_work` later reads it as one mod's work, `stage_of` shows "waits for the Maturation Pipeline run of X".
- `boundary.md` DOES NOT SURVIVE: not handled: when the red dispatcher's reading is stale, `red_items` is empty, so the items that dispatcher marked stopped drop out of "Escalated".
