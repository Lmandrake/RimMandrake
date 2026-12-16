{
  "overall": "FIX",
  "rows": [
    {
      "id": "RSW_Blarth",
      "verdict": "FIX",
      "evidence": "Recognizable facings and canon present; source hashes match. Human-scale panel shows the adult context, with no new swimming facings beside a human.",
      "repairs": ["Add NEW ACCEPTED swimming east/south/north panels at drawSize 1×1."]
    },
    {
      "id": "RSW_Bursa",
      "verdict": "FIX",
      "evidence": "Recognizable facings and canon present; source hashes match. Scale panels include adult context and swimming originals, but omit all new swimming facings.",
      "repairs": ["Add NEW ACCEPTED swimming east/south/north panels beside a human at drawSize 3×3."]
    },
    {
      "id": "RM_CrimsonOpee",
      "verdict": "FIX",
      "evidence": "Recognizable; base opee canon and crimson departure explained. Original east/south/north/west hashes match. Only new east appears beside a human.",
      "repairs": ["Add explicitly labeled NEW ACCEPTED south/north scale panels at drawSize 9×9."]
    },
    {
      "id": "RSW_Dragonsnake",
      "verdict": "FIX",
      "evidence": "All four walking sets are recognizable; canon and twelve originals present; hashes match. Human-scale comparison shows only new A east.",
      "repairs": ["Show every new walking A/B/C/D facing beside a human at drawSize 4×4, clearly labeled by variant."]
    },
    {
      "id": "RSW_Falumpaset",
      "verdict": "FIX",
      "evidence": "Recognizable alternate E and canon present; hashes match. Human-scale panels show the base adult and E originals, omitting the new E set.",
      "repairs": ["Add NEW ACCEPTED alternate E east/south/north panels beside a human at drawSize 4×4."]
    },
    {
      "id": "RSW_Gullipud",
      "verdict": "FIX",
      "evidence": "Recognizable swimming set and canon present; hashes match. Human-scale panels show land context and swimming originals, omitting new swimming facings.",
      "repairs": ["Add NEW ACCEPTED swimming east/south/north panels beside a human at drawSize 1×1."]
    },
    {
      "id": "RM_Huldu",
      "verdict": "FIX",
      "evidence": "Recognizable; no-canon status explicit; hashes match. Only new east appears beside a human; south/north are thumbnail comparisons.",
      "repairs": ["Add NEW ACCEPTED south/north panels beside a human at drawSize 0.8×0.8."]
    },
    {
      "id": "RM_Irqit",
      "verdict": "FIX",
      "evidence": "Dried originals and all three new facings appear beside a human at 0.5×0.5; no-canon explicit; hashes match. The protected sibling strip labels new redraw bytes 'already approved (your keep)'.",
      "repairs": ["Relabel that strip as newly installed, pipeline-accepted art without attributing an owner keep."]
    },
    {
      "id": "RM_Siezer",
      "verdict": "FIX",
      "evidence": "Recognizable; no-canon explicit; hashes match. Only new east appears beside a human.",
      "repairs": ["Add NEW ACCEPTED south/north panels beside a human at drawSize 3.75×3.75."]
    },
    {
      "id": "RM_Sytheclaw",
      "verdict": "FIX",
      "evidence": "Dried originals and all three new facings appear beside a human at 3×3; no-canon explicit; hashes match. The protected sibling strip labels new redraw bytes 'already approved (your keep)'.",
      "repairs": ["Relabel that strip as newly installed, pipeline-accepted art without attributing an owner keep."]
    }
  ],
  "caught": [
    "Eight rows omit 33 declared NEW ACCEPTED scale-reference entries from the embedded sheet data; existing main panels cover only some east facings.",
    "Two dried-creature sibling strips misattribute new candidate images to an owner keep."
  ],
  "limitations": [
    "Headless Chromium could not launch: the read-only sandbox rejected Playwright's temporary directory creation with EROFS. Actual panel images were inspected directly; browser layout and interaction remain unverified.",
    "The row generator executed in memory without row errors or 'needs you' obligations. Whole-set KEEP/REVERT is independent of unrelated choices; all 40 restore commands match the original hashes. Provider labels match the records, and no claim of observed gameplay was found.",
    "No files changed, decisions written, or human picks inferred."
  ]
}