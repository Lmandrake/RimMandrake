# WB-pipeline-reserve-698db8fefa8af706-20261223-203603

- `RIMMANDRAKE_RESERVE_STALE_DESIGN_698DB8FEFA8AF706`: REAL. The page `design/specs/2026-12-07-one-decider/reserve_work_boundary.md` used three names that a reader could take wrongly: "the plan" for the work router's plan, "the incident table" for `alarm_routes.json`, and "a hand acts" for `rimflow shape --enter` or `list_dispatch.py clear`. Each is corrected at 932801ac75b3. Every other statement of the page was read against current code and holds; no code changed.
- Reading for a later run: 18 of the 27 stale-design reserve jobs read a page revision that the previous reserve job on the same page had written. 10 of those 18 landed a further correction and 8 closed with no commit. The repeat reads therefore stay as they are.
