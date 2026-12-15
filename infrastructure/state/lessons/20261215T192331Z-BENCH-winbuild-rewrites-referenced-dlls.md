python3 src/RimMandrake/Utils/winbuild.py <Mod> also rebuilds the mods it references, and a rebuild of unchanged source can still write different DLL bytes and a different .srchash (RimProperty, Steve3 clone 2026-12-15, after winbuild LeaningScrub). Before a deploy or a commit, run git status and put back each DLL you did not mean to change (git show HEAD:<path> > <path>); otherwise the look's WrongBuild check, or the next reader, sees a change no one made.
distinct: a build side effect, not the deploy drift lessons
item: RIMMANDRAKE_WALK_EVERY_LIVE_SCENE_OF_LEANING_SCRUB_AS_THE
