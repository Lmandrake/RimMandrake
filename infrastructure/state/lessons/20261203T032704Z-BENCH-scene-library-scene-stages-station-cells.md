A scene-library scene stages in STATION cells, but map-sized field indexes [x,z], read_many and shot rects, s.act.job cell and s.act.place at, and positionInt readings are MAP cells. 19 Ignition scenes written by 5 authors all mixed the two; an offline fake that stages at corner (0,0) hides the mistake, so stage the fake at a non-zero corner and refuse any cell outside the station. Ignition's scenes/common.py (stage, Reader.at, Reader.pos) is one working frame.
item: RIMMANDRAKE_AUTOBUILD_IGNITION_EIGHTEEN_BARS_LEFT
home: src/RimMandrake/Utils/scene_contracts/stage.md
