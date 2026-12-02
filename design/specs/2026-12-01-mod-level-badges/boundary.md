# BOUNDARY: mod level badges on MATURATION_NOW, Design Version 0.1.0

Code: `src/RimMandrake/Utils/maturation_now.py`.
Tests: `src/RimMandrake/Utils/selftest_maturation_now.py`.
Item: `RIMMANDRAKE_SWAP_LEVEL_BADGES_TO_ONE_ICON_PER_VERSION`.
Written 2026-12-01.

A mod's level is the count of its passed Design Versions, read from `design/concepts/<Mod>/version/passes/<version>.json`
(each passed version writes one `<major>.<minor>.<patch>.json` record there; the git tags `mod/<Mod>/v<version>` are the
cross-check). The badge is one icon (or two/three night skies at levels 11–12) placed before the mod's name wherever the
page prints the name as a label of that mod (overview rows, SVG pipeline rows, mod detail section headings, and phone
overview/mod headings), never inside running prose.

## ACCEPTS (the only inputs this part is built for)

- **a-mod-concept-folder.** `design/concepts/<Mod>/` holding an optional `version/passes/` directory whose pass records
  are JSON objects named `<major>.<minor>.<patch>.json` (patch versions count as levels too).
- **one-ladder-table.** `LEVEL_LADDER` (indices 0..N for levels 0..N) in `maturation_now.py`. Changing it requires no
  other edit.

## DOES NOT SURVIVE (not promised; where the page notices, it says so)

- **unreadable-pass-folder-or-corrupt-pass-json.** If `version/`, `version/passes/`, or any `<version>.json` pass file
  cannot be read or parsed as a JSON object, the mod's level is `UNMEASURED`, its badge prints `level: could not look`
  (never `🥚`), and the cause is listed under `Could not read`.
- **missing-emoji-font-on-phone-host.** Phone PNGs render ladder emojis in color when a local emoji font is installed;
  if absent, PIL falls back to the regular font without failing the page build.

## PROMISES (each one is owed a test of the same name)

- **level-ladder-maps-passed-counts-to-badges.** `level_badge` maps each passed-version count directly to its entry in
  `LEVEL_LADDER`: 0 `🥚` (unhatched), 1 `🌱` (seedling), 2 `🔥` (flame), 3 `⭐` (star), 4 `🌙` (moon), 5 `☀️` (sun),
  6 `🔮` (orb), 7 `💎` (gem), 8 `👑` (crown), 9 `🐉` (dragon), 10 `🌌` (night sky), 11 `🌌🌌` (two night skies),
  12 `🌌🌌🌌` (three night skies). Above level 12, the badge stays `🌌🌌🌌` followed by the numeric level (for example
  level 13 `🌌🌌🌌 13`, level 14 `🌌🌌🌌 14`, level 20 `🌌🌌🌌 20`). An unreadable or invalid level prints
  `level: could not look`, never `🥚`. `LEVEL_LADDER` is one table of data in one place whose edits govern
  `level_badge`, `level_hover`, and `level_legend` with no other change. The badge and legend carry no spend or token
  figures.
- **level-count-from-version-passes-folder.** `read_level(root, folder)` counts readable `<major>.<minor>.<patch>.json`
  records in `design/concepts/<Mod>/version/passes/` (including patch versions); an absent or empty `passes/` folder
  under a readable concept folder is a measured 0 (`🥚`); an unreadable directory, non-directory `passes`, or malformed
  pass JSON returns `UNMEASURED` with the reason, never 0.
- **badges-appear-before-mod-names-not-in-prose.** On `MATURATION_NOW.md`, `MATURATION_NOW.html`, `MATURATION_DETAIL.md`,
  `MATURATION_DETAIL.html`, and the phone pictures (`00_overview.png`, `<Mod>.png`), each mod's badge appears before its
  name in its overview row, its pipeline row, and the heading of its own section, with HTML table columns aligned via a
  narrow badge column and hover text plus a legend line under the overview stating "one badge for each passed version"
  with the ladder in order. Running prose (such as Needs Mandrake / Needs Conductor lines) carries no level badge.

## LIMITS

- **PH_NOTO_STRIKE = 109.** Fixed pixel strike size of the system `NotoColorEmoji.ttf` bitmap font used when scaling
  phone badge glyphs (not a policy limit). Above the end of `LEVEL_LADDER`, `level_badge` caps at the final badge and
  appends the numeric level.

## LIFE CYCLES

- **per-mod level read:** inspect `design/concepts/<Mod>/version/passes/` → count valid `<semver>.json` records (or
  measured 0 if absent, or `UNMEASURED` on read/parse error) → format badge via `level_badge` → render before mod label
  in overview, SVG map, detail card heading, and phone headings, with legend under overview.
