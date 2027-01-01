When a HanSolo run's mod folder lands on src, keep src's net472 csproj with its linked _Shared settings kit and take only the run's compile list and version: a run builds net10 with decompiled copies of _Shared, which the Windows SDK of winbuild.py cannot build and which fork the shared code. Under net472 ConditionalWeakTable has no Clear(): replace the table instead.
item: NONE
home: src/RimMandrake/rimflow/roles/conductor_cards/hansolo.md
