# Graffiti polish list

Lines from code reads that found no Problem. The next run that changes the named file takes the line and removes it.

- `src/RimMandrake/Graffiti/Source/RaiderPressure.cs` (`SendLetter`, bar `raider_pressure`): the Sooner letter's "expect them back within N days" takes N by integer division of the return ticks, so it rounds down. At the default push (x1.5) the return is exactly 10 days and the line is true; at push x2.0 the letter says 7 days and the raid comes at 7.5 days. Round up (`Mathf.CeilToInt`), so "within" stays true. Quiet-scan read of 2026-12-16.
- `src/RimMandrake/Graffiti/Source/ThoughtDescriptionPatch.cs` (`Postfix`): when a memory has no other pawn (a fine-work memory whose painter `m.maker` is null), "{0}" becomes "someone" with no capital, so a description that starts with {0} (`RM_Graffiti_FineArt` stages 2 to 4) reads "someone has real skill." Apply `CapitalizeFirst()` to the result. Quiet-scan read of 2026-12-16.
