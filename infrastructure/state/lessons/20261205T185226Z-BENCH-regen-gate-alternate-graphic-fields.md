The art regen gate (regen_eligibility.py TEXTAGS) read only graphicData texPath fields, so a path that only an AlternateGraphic stationaryTexPath or swimmingTexPath draws was refused as 'no def of ours draws this path'. Fixed by adding the AlternateGraphic picture fields; a new picture slot type in vanilla needs a row in TEXTAGS (and in bulk_accept_renders.py's own copy).
distinct: a gate defect in which def fields count, not how to file art for an unlanded def
item: RIMMANDRAKE_REMAKE_ODDU_OPEN_CLOSED_NO_FACINGS_HYDROCARBON_INEDIBLE
home: src/RimMandrake/Utils/art/regen_eligibility.py
