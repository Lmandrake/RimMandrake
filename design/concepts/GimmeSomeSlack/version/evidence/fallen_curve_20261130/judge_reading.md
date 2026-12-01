# sc_fallen_wire_curve_look: blind judge reading, 2026-11-30 (rm-judge, Opus, agent a8a921497f3d3ef92)

The judge did not make the change and was not told which captures came from the planted build (no UnkinkFallen).
Captures (kept on the Archmagi storage root, over 1 MB each): D:\ClaudeWork\rimmandrake\scratch\gss_s3\fw_shots_real\ and \fw_shots_planted\.

- Real, wall (picture 1): PASS. Turns tight only at the wall's two ends; one soft 45-degree elbow on open ground (polish, rounded).
- Real, open ground (picture 2): PASS. Each wire drops from its insulator and bends into the ground run in a round arc; no corner.
- Planted, wall (picture 3): PASS, with a narrow rounded V near the mast as the weakest spot of the four.
- Planted, open ground (picture 4): PASS.

Reading: on this one scene the look does not tell the planted build from the fix (the planted kink here was 50.4 deg against the 50 limit,
and each run lays the wires differently). The scene's measured row FW_open_ground_no_kink went red under the plant; the offline sweep
T_FALLEN_CURVE_OFFLINE (12672 lays) decides the bar and went red under the same plant (red_seen.json).
