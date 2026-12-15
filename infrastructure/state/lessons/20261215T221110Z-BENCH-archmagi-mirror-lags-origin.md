A scratch clone on Archmagi whose origin is ~/rm/mirror.git can fetch a main OLDER than the commit it is on (2026-12-15: origin/main there was 97c62fa214 at 03:38, the clone sat on 9a4399713a at 07:56), so 'git checkout --detach origin/main' before building the bridge companion deployed an older companion. Check with git merge-base --is-ancestor HEAD origin/main before you build; to get the real origin/main, make a git bundle on SteveDesktop and fetch refs/remotes/origin/main from it.
item: RIMMANDRAKE_NIGHT_ORDER_OF_2026_12_14_LAUNCH_THE_IGNITION
home: skills/clone-landing-commits
