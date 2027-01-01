The first bill, and the first lord, of a RimWorld game have loadID 0, and a save omits a field equal to its default: a tool that shifts load ids of a save must add the missing <loadID> to bills and lords, or two bills read the same id and DoBill throws (tour_merge.py, Dec 31 2026).
distinct: about load ids in a save, not about the bill limit of a bench
home: rimworld-modding
