"""Class and pack ready Workshop tickets using the settings justified in bundle-options/evaluation.md."""
import re
from collections import defaultdict

from list_home import is_art_work, is_tweak_work

MOVES = {"RESEAT", "RESCALE", "SPLIT", "RETIRE", "WAIVE"}
PICTURE_WORK = re.compile(r"redraw|regenerat|generate|new (front|back)|pick picture|draw", re.I)
INSTALL = re.compile(r"\bart\.py\s+install\b")
LIMITS = {"INSTALL": "N_INSTALL", "MECH": "N_MECH", "HEAVY": "heavy", "T2": "N_T2", "T3": "N_T3"}


def install_route(route):
    return (isinstance(route, dict) and route.get("who") == "owner"
            and bool(INSTALL.search(str(route.get("resumes") or ""))))


def ledger_stamp(event):
    """The chronological fields of the ledger order. Legacy events have no nanosecond stamp."""
    nanos = event.get("tsn")
    return str(event.get("ts") or ""), nanos if type(nanos) is int else 0


def art_class(iid, shape, owner_at, shape_at=None):
    """Class from the newest shape and the stamp of the newest OWNER event on this ticket."""
    if not isinstance(shape, dict):
        return "HEAVY"
    parts = shape.get("parts")
    if (not isinstance(parts, list) or not parts or
            any(not isinstance(p, dict) or not isinstance(p.get("name"), str) or not p["name"].strip() for p in parts)):
        return "HEAVY"
    from list_shape import route_ok
    from model import epoch

    if any(p.get("route") is not None and (not isinstance(p["route"], dict) or not route_ok(p["route"])) for p in parts):
        return "HEAVY"
    if epoch(shape.get("at")) is None:
        return "HEAVY"
    shaped_at = shape_at or ledger_stamp({"ts": shape["at"]})
    if owner_at is not None and owner_at > shaped_at and any(install_route(p.get("route")) for p in parts):
        return "INSTALL"
    texts = [p["name"] for p in parts]
    texts.extend(str(p["route"].get("ask") or "") for p in parts if isinstance(p.get("route"), dict))
    if MOVES.intersection(iid.split("_")) and not any(PICTURE_WORK.search(text) for text in texts):
        return "MECH"
    return "HEAVY"


def ticket(item, owner_at, shape_at=None):
    """Folded ledger item and the last OWNER stamp after its shape. None for ordinary tickets."""
    home = item.home
    if not (is_art_work(home) or is_tweak_work(home)):
        return None
    destination = home.get("home") or ""
    mod = destination[4:] if destination.startswith("mod:") else None
    if is_tweak_work(home):
        return {"kind": "TWEAK", "mod": mod}
    return {"kind": art_class(item.id, item.shape, owner_at, shape_at), "mod": mod}


def threshold(settings, key):
    setting = settings.get(key) if isinstance(settings, dict) else None
    value = setting.get("value") if isinstance(setting, dict) else None
    if key == "hold_hours":
        good = type(value) in (int, float) and 0 <= value < float("inf")
    else:
        good = type(value) is int and value > 0
    if not good:
        raise ValueError(f"kind_bundles.{key}.value is not a valid threshold")
    return value


def pack(ready, settings):
    """Partition ordered (ticket ID, kind facts) pairs. Within a class, the oldest ready ticket picks the next mod."""
    groups = {}
    for iid, facts in ready:
        groups.setdefault(facts["kind"], []).append((iid, facts["mod"]))
    planned = []
    order = {iid: at for at, (iid, _) in enumerate(ready)}

    def add(kind, members):
        planned.append((min(order[i] for i in members), kind, members))

    def chunks(kind, ids):
        cap = threshold(settings, LIMITS[kind])
        for start in range(0, len(ids), cap):
            add(kind, ids[start:start + cap])

    chunks("INSTALL", [i for i, _ in sorted(groups.get("INSTALL", []), key=lambda row: row[1] or "")])
    chunks("HEAVY", [i for i, _ in groups.get("HEAVY", [])])

    def by_mod(kind):
        homes = defaultdict(list)
        for iid, mod in groups.get(kind, []):
            # An art home with no mod gives no basis for preferring another ticket's home.
            homes[mod or iid].append(iid)
        return homes

    chunks("MECH", [i for ids in by_mod("MECH").values() for i in ids])
    single = []
    for ids in by_mod("TWEAK").values():
        if len(ids) > 1:
            chunks("T2", ids)
        else:
            single.extend(ids)
    cap = threshold(settings, LIMITS["T3"])
    for start in range(0, len(single), cap):
        members = single[start:start + cap]
        add("T3" if len(members) > 1 else "T1", members)
    return [(kind, members) for _, kind, members in sorted(planned)]


def system(kind, lead):
    """Different runs of one class can start in the same tick and get different records."""
    return f"kind:{kind}:{lead}"


def run_kind(system_name):
    fields = str(system_name).split(":", 2)
    if len(fields) == 3 and fields[0] == "kind":
        return fields[1]
    return None
