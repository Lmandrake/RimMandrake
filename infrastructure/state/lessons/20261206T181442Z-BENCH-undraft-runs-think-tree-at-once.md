Undrafting a pawn through the bridge (jawa/set_draft drafted=false) runs its think tree at once, before any tick: a job giver can hand it a job and change state in that instant (Graffiti: the answer giver postponed a grudge by 2500 ticks, so a probe asking the giver next read 'job none'). Read a giver's answer with its own state due, or before the undraft; never re-draft to refresh a hold.
item: RIMMANDRAKE_DRIVE_GRAFFITI_IN_GAME_ACCEPTANCE_VISIT_ONE
home: skills/rimbridge
