# Independent sheet usability review

Verdict: PASS for the final offline sheet. Reviewer: Codex sheet-route child, which drew no picture and edited no renderer. This report checks delivery, decision wording and scale presentation. The separate art judgments are `judge_water.md`, `judge_monitor.md` and `judge_pit.md`.

Inspected HTML SHA-256: `f46b61a931e90f74151248b50dd57650a606e9647b538efa56c54937c5fd34af`.

- Exactly four main headings cover fountain water, the monitor, the pit crossing and the underground collar. No old rejected A/B/C water or console alternatives are offered. The monitor asks for one decision covering all four styles. The collar row preserves the earlier yes and asks for remaining alignment faults.
- Fountain labels match the six shown states: 10%, 45%, 100%, 400%, wind and strong wind. Calm, strong-wind and very-high-supply animations have matching captions. The added comparison is labelled dry carved rim versus the same rim with full ribbon flow. The high-supply text correctly describes higher bowl/pillar plumes and more cairn water/foam, with no relief-nozzle claim.
- The monitor state board is labelled normal, undersupply, oversupply and warning. Those labels match the displayed screen states. The page calls these offline animation sketches and claims no installation or live-game result.
- Final pit and collar pictures cover all four styles, labelled consistently. The pit crossing is at source screen y420, below the collar ground entry at y371 and the surface arm at y322. The scale captions describe that relationship. Standalone collars use the actual scene pipe diameter rather than fitting raw quadrant art to a cell.
- Scale panels include an actual vanilla Core colonist at 128 and 32 pixels per cell; all style and state labels are complete. Fountain scaling retains the full fixed 444 by 560 coordinate bounds divided by 256 pixels per cell, so padding and the high plume do not shrink the fountain body. Final fountain, monitor, pit-entry and collar scale panels were opened for inspection.
- Portability PASS: all 22 visible embedded PNG/GIF payloads were decoded and matched byte for byte, including SHA-256, against the stable offered files in `round_two/pictures/`. The original image order and alternate text match the source page. All image links target the local `#detail` dialog; no file-path resource dependency remains. The viewer opens the selected embedded image at native dimensions in a scrolling dialog and has a working Close handler.

Final picture inspection included `fountain_R2_rim_geometry.png`, `scale_fountain.png`, `scale_monitor.png`, `scale_pit_sleeves.png`, `scale_pit_end.png` and `pit_end.png`. Earlier inspection also covered the full fountain and monitor state boards.

Limitations: this was an HTML-source and picture inspection, not a browser-layout or live-game run. No canonical art-sheet gate or server stamp was inspected or claimed.
