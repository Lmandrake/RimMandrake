# Where the claims come from

"Code" is the decompiled source of RimWorld 1.7.5028 on Archmagi, read for this skill in December 2026: `Widgets`,
`Listing_Standard`, `Text`, `TextBlock`, `GenUI`, `Window`, `WindowStack`, `MainTabWindow`, `Dialog_Trade`,
`Dialog_ModSettings`, `TooltipHandler`, `PortraitsCache`, `ReorderableWidget`, `TabDrawer`, `QuickSearchWidget`,
`MouseoverSounds`, `ResolutionUtility`, `Root`, and `UnityStubs` (GUI, Time). It never enters this repo.

| claim | source |
|---|---|
| all of `drawing.md` | code. Measured on our own screenshots: the 16 of a wrapped line, and Arial at 14.2 and 21.3 as the look of Small and Medium |
| hover about 100 ms, panels 200 to 300 ms, closing shorter, often seen means shorter | nngroup.com/articles/animation-duration; the limits 0.1 s and 1 s: nngroup.com/articles/response-times-3-important-limits |
| fast at first, then slow; no motion on what is done a hundred times a day | emilkowal.ski/ui/7-practical-animation-tips |
| readable default size, contrast, no colour alone, targets that stand still | Xbox Accessibility Guideline 101; gameaccessibilityguidelines.com |
| a portrait may be expressive, its text stands on a calm even ground | artstyle.games/guides/game-dialogue-ui (the menus of Hades) |
| a short English text can double or triple, a long one grows about 30 in 100 | w3.org/International/articles/article-text-size |
| contrast figures | computed with the WCAG formula from the colours |
| pin one thing and compare every other with it, search in every menu, favourites (ideas not used yet) | Dubs Mint Menus: its Workshop page and rimmods.com |
| motion as a function of the real clock that can turn round halfway | public source of RimWorld Reframed (MIT); the idea only |
| fall back to the plain window when a renderer fails; remember scroll and choice for each tab | public source of Research Reframed (MIT); the idea only |
| gear as pictures, not lines | RPG Style Inventory: its preview picture |
| some players find the game's own look "already great" | a Steam forum thread on menu mods |
| the RimWorld wiki has about 70 modding tutorials and none on windows; its page on Mod Settings is marked outdated | rimworldwiki.com/wiki/Modding_Tutorials |
| three of five trait pictures misread; rising bars and upright marks mixed up | the fresh reader of our mock pictures, and our own first draft |

No code and no art of a mod was copied.

## Our own windows, counted when this skill was made

The count takes the newest copy of each file under `~/hansolo/runs/*/mod`, with the reviews left out. 121 files draw a window
or a settings page. Of these, 101 use `CheckboxLabeled`, 98 a scroll view, 95 have English words in the code, 84 a search,
82 the SettingsKit. 11 draw a picture or a portrait, 7 answer the mouse, 4 play a sound, 4 move by time, 6 use Tiny. The
longest settings page had 133 switches and 78 sliders.
