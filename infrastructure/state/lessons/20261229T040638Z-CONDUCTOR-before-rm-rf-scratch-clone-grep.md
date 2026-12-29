Before rm -rf of a scratch clone, grep the other clones' .git/objects/info/alternates for it: clones made with --shared or --reference borrow its objects and break (2026-12-28: removing hansolo-old-designs broke hansolo-land..land4; repaired from ~/hansolo).
home: skills/clone-landing-commits
