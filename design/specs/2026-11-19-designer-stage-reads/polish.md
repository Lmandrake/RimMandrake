# Polish: designer stage (fresh read of designer_stage.py, 2026-11-28; none reached by ordinary operation)

- designer_stage.py close_run: `isinstance(to, int)` admits a bool; `{"outcome":"return","to":true}` at stages 2-5
  makes stage.json's stage JSON `true`.
- designer_stage.py unblock_closed: one unparseable stage.json mid-sweep raises Refused (exit 126) after `--apply`
  already wrote the earlier lifts, unreported; an absent `--root` raises FileNotFoundError (exit 1), not 126.
- designer_stage.py owner_uncited: returns None for an item-less concept even when the shard is readable (the page
  says [] when read).
- designer_stage.py conversion_owed: a version/VERSION.json that holds a JSON non-object raises AttributeError in
  packet.
- designer_stage.py scene_errors: a tree.json leaf whose id is a dict raises TypeError; close_run rejects it (promise
  kept) but `designer_stage.py check` prints a traceback.
- designer_stage.py repin(dry=True) makes and removes `.repin-head` in the concept folder.
