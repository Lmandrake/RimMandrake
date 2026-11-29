# Polish: lane stops name their end, beside `boundary.md`

- `src/RimMandrake/Utils/testq/steward.py` (about line 299) not handled: if `LS.stopped` changes between the `steve_lanes()` call and the build of the `stops` list, `min()` gets an empty list and raises `ValueError`.
