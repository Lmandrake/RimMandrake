A restore-check fix in a mod's range harness (src/<Mod>/*_range.py) is refused by ./tweak as 'test logic'; land it by ./publish. A write that an enclosing settings context manager restores takes a '# restore-check: ok <why>' line above the write, not a second finally.
home: skills/rimworld-modding
