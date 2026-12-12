"""Offline challenge stream for the economy observation instrument; no live state."""
def fixture():
    """A clean stream over the held kinds the scene names: a smother claim (due tick), a sweetline coat (fraction), a
    vissler arm stack and the felt bank (fraction). Between the snapshots the coat grows 0.15 and pays one felt (payout
    W1, debiting 1.0), the bank accrues 0.5, one arm is eaten and the claim passes to the colony's other faction
    holder by a transfer; the reload copy is identical."""
    before = {"tick": 120000, "objects": [
        {"id": "Claim_H1", "def": "RM_HollowVenomvine", "count": 1, "owner": "Colony", "due": 240000, "fraction": None,
         "fields": ["claimTick", "dueTick", "blanket"]},
        {"id": "Coat_T1", "def": "RM_SweetlineTree", "count": 1, "owner": None, "due": None, "fraction": 0.85,
         "fields": ["coat"]},
        {"id": "Arm_7", "def": "RM_VisslerArm", "count": 3, "owner": None, "due": None, "fraction": None,
         "fields": ["stackCount"]},
        {"id": "Bank_M", "def": "RM_SweetlineFeltBank", "count": 1, "owner": "Colony", "due": None, "fraction": 2.5,
         "fields": ["banked"]}]}
    after = {"tick": 126000, "objects": [dict(o) for o in before["objects"]]}
    after["objects"][0] = dict(after["objects"][0], owner="Colony2")
    after["objects"][1] = dict(after["objects"][1], fraction=0.0)
    after["objects"][2] = dict(after["objects"][2], count=2)
    after["objects"][3] = dict(after["objects"][3], fraction=3.0)
    after["objects"].append({"id": "W1", "def": "RM_SweetlineWool", "count": 1, "owner": None, "due": None,
                             "fraction": None, "fields": ["stackCount"]})
    events = [{"kind": "accrue", "id": "Coat_T1", "delta": 0.15}, {"kind": "accrue", "id": "Bank_M", "delta": 0.5},
              {"kind": "consume", "id": "Arm_7", "count": 1},
              {"kind": "pay", "id": "W1", "count": 1, "from": "Coat_T1", "debit": 1.0},
              {"kind": "transfer", "id": "Claim_H1", "owner": "Colony2"}]
    return before, after, events

