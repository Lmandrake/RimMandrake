"""Plan topic columns along one west-to-east walk; no bridge or game state."""
from copy import deepcopy


def plan(config):
    cfg = deepcopy(config)
    layout = cfg.get("layout")
    if not layout:
        return cfg
    x0, z0 = layout["origin"]
    sx, sz = layout["size"]
    gap = layout.get("gap", 24)  # more than Slack's longest automatic mast link (20 cells)
    if any(type(cells) is not int for cells in (x0, z0, sx, sz, gap)):
        raise ValueError("layout origin, size and gap must use integer cell counts")
    if min(x0, z0, gap) < 0 or gap < 1:
        raise ValueError("layout origin and gap do not describe a walk")
    topics = {}
    for station in cfg["stations"]:
        if not (station.get("bars") or station.get("open")):
            continue
        if not station.get("topic") or not station.get("question"):
            raise ValueError("station %s needs a topic and a question" % station.get("name"))
        topics.setdefault(station["topic"], []).append(station)
    ordered, groups = [], []
    x = x0
    for topic, stations in topics.items():
        z = z0
        first = len(ordered) + 1
        width = max(s["rect"][2] for s in stations)
        for station in stations:
            _, _, w, h = station["rect"]
            if w <= 0 or h <= 0 or x + w >= sx or z + h + 3 >= sz:
                raise ValueError("station %s does not fit layout size %s" % (station["name"], layout["size"]))
            station["rect"] = [x, z, w, h]
            station["number"] = len(ordered) + 1
            ordered.append(station)
            z += h + gap
        groups.append(dict(topic=topic, first=first, last=len(ordered)))
        x += width + gap
    cfg.update(stations=ordered, groups=groups)
    return cfg


def signpost(mod, cfg):
    if not cfg.get("groups"):
        return None
    x, z = cfg["layout"]["origin"]
    return dict(mod=mod, n=0, name="start", x=x, z=max(0, z - 6), title="START: %s" % mod,
                sub="Walk north within each group, then east to the next group. " + " ~ ".join(
                    "%s %d-%d" % (g["topic"], g["first"], g["last"]) for g in cfg["groups"]), size="small")
