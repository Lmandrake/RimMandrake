"""scene_cast.py - the fixed cast: every humanlike pawn that a scene stages is a known-good adult worker, never a random
colonist. Page: design/specs/2026-12-13-offline-stage-check/boundary.md (The fixed cast).

A random colonist's backstory, age or traits can disable the work that a scene orders. LeaningScrub visit 1 lost four
rehearsals to it (Steve1, 2026-12-13): ChildStar74 disabled Hauling, another cast pawn had Plants disabled, the ripple
observer had Hunting disabled, and a cast Colonist was a teenager. The fixed cast gives each humanlike pawn two vanilla
backstories that disable no work, an adult age, and removes each trait while any work type stays disabled. The bridge's
own read-back (jawa/set_pawn_backstory answers the pawn's disabled work types after the change) decides it.

    import scene_cast
    scene_cast.fix(lambda tool, **a: s._call(tool, **a), pawn_id)   # -> evidence dict; raises CastFault
    scene_cast.humanlike('Colonist')                                 # True / False / None (not known offline)
"""
import os

# Two vanilla backstories whose workDisables is None (def dump of 2026-11-27, stage_check facts; Hauling read back 1 after
# the swap on Steve1, 2026-12-13). selftest_stage_check.py reads both against the committed facts.
KNOWN_GOOD = dict(childhood='UrbworldUrchin61', adulthood='Colonist97')
# An adult: a body of 0.8 at 13-17 years made a cast teenager read as the free threshold of a vine (Steve1, 2026-12-13).
AGE_YEARS = 30
# Danger: a trait that disables work and cannot be removed would loop. A pawn carries at most a few traits (vanilla
# generation gives 1-3; measured on no pawn above 4); 8 is twice that.
MAX_TRAIT_REMOVALS = 8


class CastFault(RuntimeError):
    pass


def _ok(reply):
    return isinstance(reply, dict) and reply.get('success') is True and not reply.get('error')


def _read_disabled_work(call, pawn):
    story = call('jawa/set_pawn_backstory', pawn=pawn, **KNOWN_GOOD)
    if not _ok(story):
        raise CastFault('HARNESS: the fixed backstory of %s was refused: %s' % (pawn, story))
    disabled = story.get('disabledWorkTypes')
    if (story.get('disabledWorkTypesError') or not isinstance(disabled, list)
            or any(not isinstance(work, str) or not work for work in disabled)):
        raise CastFault('HARNESS: could not read disabled work types for %s: %s' % (pawn, story))
    return disabled


def fix(call, pawn):
    """Make `pawn` the fixed cast. call(tool, **args) -> reply. -> evidence {pawn, backstory, age, traits_removed,
    disabled}. Raises CastFault when a write is refused or a work type stays disabled."""
    disabled = _read_disabled_work(call, pawn)
    age = call('jawa/set_pawn_age', pawn=pawn, biologicalYears=float(AGE_YEARS), chronologicalYears=float(AGE_YEARS),
               allowBackwards=True)
    if not _ok(age):
        raise CastFault('HARNESS: the fixed age of %s was refused: %s' % (pawn, age))
    removed = []
    while disabled and len(removed) < MAX_TRAIT_REMOVALS:
        listed = call('jawa/pawn_traits', pawn=pawn, action='list')
        traits = [t.get('def') if isinstance(t, dict) else t for t in (listed.get('traits') or [])] if _ok(listed) else []
        traits = [t for t in traits if isinstance(t, str) and t]
        if not traits:
            break
        gone = call('jawa/pawn_traits', pawn=pawn, action='remove', trait=traits[0])
        if not _ok(gone):
            raise CastFault('HARNESS: trait %s of %s could not be removed: %s' % (traits[0], pawn, gone))
        removed.append(traits[0])
        disabled = _read_disabled_work(call, pawn)
    if disabled:
        raise CastFault('HARNESS: %s still has disabled work types %s after the fixed backstory and %d trait removal(s): '
                        'a gene or hediff disables them; cast another pawn' % (pawn, disabled, len(removed)))
    return dict(pawn=pawn, backstory=dict(KNOWN_GOOD), age=AGE_YEARS, traits_removed=removed, disabled=[])


_FACTS = []


def humanlike(kind):
    """-> True when the PawnKindDef's race is Humanlike, False when it is not, None when the committed facts and our
    source do not know the kind (a scene then declares story='fixed' or 'random' itself)."""
    if not _FACTS:
        try:
            import stage_check
            _FACTS.append(stage_check.load_facts(stage_check.REPO))
        except Exception:      # noqa: BLE001 - facts unreadable: the kind is not known offline
            _FACTS.append(None)
    facts = _FACTS[0]
    if not facts:
        return None
    race = facts['kinds'].get(kind)
    row = facts['races'].get(race) if race else None
    return None if row is None else row.get('intelligence') == 'Humanlike'


if __name__ == '__main__':
    print(os.path.basename(__file__), 'is a library; see its docstring')
