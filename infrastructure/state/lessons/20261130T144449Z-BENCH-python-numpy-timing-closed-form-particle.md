A Python (numpy) timing of a closed-form particle renderer ranks the algorithms by call count, not by draw cost: the fountain's pieces-only geometry ran 2-3x faster in Python (0.6-0.8 ms against 1.2-2.3 ms a frame) while it draws 2-4.5x more quads. Rank a render algorithm for a C# port by its quads a frame; report Python ms only as a ceiling.
item: RIMMANDRAKE_PROVE_FOUNTAIN_JET_OFFLINE_READS_AS_FOUNTAIN
home: NONE
