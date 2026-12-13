# Code integration validation

Ticket: RIMMANDRAKE_REDRAW_DRAWBRIDGE_WINCHES_BARE_AND_PEGS_BY_STYLE. Art acceptance remains the visual judge; these checks cover coordinate consumption and runtime selection.

Runtime now uses the dedicated five ring-peg files. Each full 256 x 384 canvas draws at .225 x .3375 cells. The print subtracts RingRight and uses RingUp to place the measured ring on the line endpoint. Unstyled steel uses the Industrial steel peg; timber uses the Timber peg regardless of stored look.

The drum table contains all 27 picture/facing measurements in top-left pixels. Across-axis barrels and the three obstructed timber east views use explicit measured visible points. Clear end-on views keep the higher tangent. West mirrors the corresponding east contact.

## First red readings

- `python3 src/RimMandrake/FlowWorks/selftest_flowworks_drawbridge_frame.py`: FAIL with 29 faults before implementation, including the old 18-entry drum table and stale picture coordinates.
- The new C# case `Drawbridge_Ends_styled_peg_rings_use_the_measured_pixels`: FAIL before implementation because Timber still selected the suspension-anchor crop. Full output: [rings_red.log](code_validation/rings_red.log).

## Green readings

- `python3 src/RimMandrake/FlowWorks/selftest_flowworks_drawbridge_frame.py`: PASS.
- `python3 src/RimMandrake/FlowWorks/selftest_flowworks_drawbridge_frame.py --canfail all`: all seven planted faults caught.
- `DOTNET_ROLL_FORWARD=Major DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1 RM_NATIVE_DOTNET=/home/mandrake/.dotnet/dotnet python3 src/RimMandrake/FlowWorks/selftest_flowworks_stock.py --only "Drawbridge_Ends_*,DrawbridgeLook_*"`: 7/7 PASS. Full output: [rings_green.log](code_validation/rings_green.log). The harness compiled net8.0 and ran on the installed .NET 10 runtime; invariant globalization avoids the absent Linux ICU package.
- `python3 src/RimMandrake/FlowWorks/selftest_flowworks_drawbridge_art.py`: all material/look requests resolve, zero owed art. The sole expected fallback is Steel/Scrapper to its Timber_Scrapper winch.
- `python3 src/RimMandrake/FlowWorks/selftest_flowworks_drawbridge_art.py --canfail`: empty Textures root produces 93 faults.
- `python3 src/RimMandrake/Utils/winbuild.py FlowWorks`: production Windows build succeeded with zero warnings and zero errors. Full output: [build.log](code_validation/build.log).
- Source stamp checked against the current clone: all 416 compiled source inputs match; zero differing hashes.
- `git diff --check`: clean.

The art resolver check now scopes its PostTopPx case-label parser to that method. A global parser read the newly added peg ring Y values as post heights and falsely rejected correct gate art.

No game was driven, focused or brought to fullscreen. The completed geometry is checked offline; visual alignment in a running game was not observed.

## Files at completion after the fresh code read

- `src/RimMandrake/FlowWorks/Source/RM_DrawbridgeMath.cs` — SHA256 `85bc68f2fdf06beb73077dc09780047abbadeddd9761699bfe08659ffe92d515`.
- `src/RimMandrake/FlowWorks/Source/Pits/Drawbridge/RM_DrawbridgeArt.cs` — SHA256 `c83add5c73e73795ee4f1c3963e65504dcdf8a60f577b92d7a4acd638c0b7794`.
- `src/RimMandrake/FlowWorks/Source/SelfTest/DrawbridgeChecks.cs` — SHA256 `64c536e7f04ffb5850a251ac2f7aaf839278c60654bfb347623059593f5c30f2`.
- `src/RimMandrake/FlowWorks/Source/SelfTest/DrawbridgeLookChecks.cs` — SHA256 `ecff13249159559fcfcb73ab985b83e4975482059243561cfce2ea62dc5e928e`.
- `src/RimMandrake/FlowWorks/art_source/Drawbridge/frame_geometry.py` — SHA256 `5d63ccb07656f0601addf377094807b9f3bc71ace51133b03ef8ccd41e420bcc`.
- `src/RimMandrake/FlowWorks/selftest_flowworks_drawbridge_frame.py` — SHA256 `06d3544c83e4a51d7b3419c861e865a58093903381985cf040ec9df46e54ff2a`.
- `src/RimMandrake/FlowWorks/selftest_flowworks_drawbridge_art.py` — SHA256 `75c69ed49c4c8982519c87715a2cad56557561e73aed96d81af34871b6a7a025`.
- `src/RimMandrake/FlowWorks/Assemblies/RimMandrakeFlowWorks.dll` — SHA256 `41bf4aa27acfb670ac870d3ff78e66b823da09d1e7b79576f0fa68dab07cd446`.
- `src/RimMandrake/FlowWorks/Assemblies/RimMandrakeFlowWorks.dll.srchash` — SHA256 `2b98820a17fa6274a8a8f177da11165df5fdb03edf442f3ba5277ce894d315b3`.

The independent code read found four test gaps and repaired them at `c6fdf033df68bb1d55993aaf846dcda85c5aec05`. The final targeted C# run is [final_geometry.log](code_validation/final_geometry.log), 7/7 passed. The Python frame faults and installed-art resolution checks passed again after the repair. The sealed records are in [fresh_code_reads.json](fresh_code_reads.json).
