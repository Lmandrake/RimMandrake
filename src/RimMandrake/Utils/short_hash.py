"""short_hash.py - the number that a save holds in place of a def's name (Verse.ShortHashGiver). Nothing else, so that a program
carried to another machine can have it without the tools around it."""


def short_hash_raw(name):
    """(ushort)(GenText.StableStringHash(defName) % 65535), C# truncating modulo (Verse.ShortHashGiver)."""
    h = 23
    for ch in name:
        h = (h * 31 + ord(ch)) & 0xFFFFFFFF
    if h >= 0x80000000:
        h -= 0x100000000
    r = abs(h) % 65535
    return (-r if h < 0 else r) & 0xFFFF


def assign_short_hashes(names):
    """Verse.ShortHashGiver for one def type: sort by defName, bump on 0 or collision."""
    taken, out = set(), {}
    for n in sorted(names):  # List.SortBy(defName): ordinal for these ASCII names
        v = short_hash_raw(n)
        while v == 0 or v in taken:
            v = (v + 1) & 0xFFFF
        taken.add(v)
        out[n] = v
    return out
