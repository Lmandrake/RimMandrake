# Polish

- `src/RimMandrake/Utils/boundary_pages.d/saved_family_hooks.json`, `saved_family_look.json`, `saved_range.json`: rename to the `shared_lists.row_name` filenames (`LeaningScrub.saved_family_hooks_ranges.md.json`, `LeaningScrub.saved_family_look_ranges.md.json`, `LeaningScrub.saved_range_ranges.md.json`) (risk: `shared_lists.py add-page` writes `row_name(page)`, so a later registration on another branch would create a twin row refused by `shared_lists.read_boundary_pages` under `DOES NOT SURVIVE: a-hand-renamed-row`).
