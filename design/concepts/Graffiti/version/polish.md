# Graffiti polish list

Lines from code reads that found no Problem. The next run that changes the named file takes the line and removes it.

- `src/RimMandrake/Graffiti/Source/RaiderPressure.cs` (`SendLetter`, bar `raider_pressure`): the Sooner letter's "expect them back within N days" takes N by integer division of the return ticks, so it rounds down. At the default push (x1.5) the return is exactly 10 days and the line is true; at push x2.0 the letter says 7 days and the raid comes at 7.5 days. Round up (`Mathf.CeilToInt`), so "within" stays true. Quiet-scan read of 2026-12-16.
