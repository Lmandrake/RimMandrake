# BOUNDARY: the camera on each automated test site

Code: `src/RimMandrake/Utils/test_camera.py` (all of it), and the four lines that call it:
`src/RimMandrake/Utils/scene_names.py` (`stage`, `shot`), `src/RimMandrake/Utils/validation_core.py` (`prepare_site`),
`src/RimMandrake/FlowWorks/northstar/concept_scenes.py` (`_Stage.call`, `_Stage.ticks`, `_Stage.after_load`) and
`src/RimMandrake/Utils/modcheck/runner.py` (`run_suite`, after each chain's `TestContext`). Line:
`RIMMANDRAKE_POINT_CAMERA_AT_EACH_AUTOMATED_TEST_SITE`. Each promise has a check of its name in
`src/RimMandrake/Utils/selftest_test_camera.py`, on fakes. The scene library's own promise
(**the-camera-goes-to-the-staged-site**) is on its page, `design/specs/2026-11-23-scene-library/boundary.md` §THE FIVE
NAMES, with its check in `src/RimMandrake/Utils/selftest_scene_conversion.py`.

The owner, 2026-12-07: "May I ask that the automated tests simply point the camera where the tests are, just for my
sanity, so that when I glance over at what's happening I can see what's being tested? It's helpful, and I may even catch
something one day by looking. Hopefully that will add a minimal load to each test." He had watched the FlowWorks in-game
visit on ArchBig reload a save again and again with the camera on the start location, never on the staged scene.

Offline simulation: yes. The checks run the real staging code against fake bridges that log every call; the jump's
place in the call order is the reading. What a fake cannot show (the game's camera really moving) is one look on a live
run; no live load is owed for it.

## ACCEPTS

- A site as a cell `(x, z)`, a rect `(x, z, w, h)`, a text `"x,z[,w,h]"` (one or many, as staging tools take `rect`,
  `rects` and `ops`), or a list of these. A rect wider or taller than `SITE_MAX` cells, or of zero size, is a map-wide
  sweep, not a site, and is left out.
- A bridge call `call(tool, **args)`: the caller's own (a scene session's `_call`, a proof `Bridge.call`, a modcheck
  session's `call`).

## LIMITS

- `SITE_MAX = 60` cells. Danger: a map-wide clean or census would pull the camera to the map's middle, away from the test.
  The game's default view at normal zoom shows about 60 x 35 cells.
- `MOVED = 12` cells. Danger: a scene that stages a second place after its first clock would keep the camera on the first;
  below 12 cells the view already shows the new cells, and a jump on every small move would add calls for nothing.
- One bridge call per jump. A jump is made at most once per load, plus once per move of `MOVED` cells or more (the
  owner's "minimal load").

## DOES NOT SURVIVE (not promised)

- A staging script that does not go through one of the four staging points (an old proof that stages with raw bridge
  calls and its own clock). Its camera stays where the load put it.
- The zoom. The courtesy never sets it: a site larger than the view at the save's zoom is shown at its centre only.
- A scene that moves the camera with a tool this module does not know as a framing tool (`FRAMES`): the courtesy may move
  the camera away from that framing before the next clock of a concept scene.
- A modcheck chain that loads another map inside its own body: its camera stays on that map's start until the next chain.

## PROMISES (each one is owed a test of the same name)

- **a-jump-never-raises.** `point` goes to the centre of the box around every cell and rect it is given, in one call to
  `rimworld/jump_camera_to_cell`. A bridge that raises, a reply that refuses, or a site with no cell gives
  `(False, "camera not pointed ...")`, never an exception (`t_a_jump_never_raises`).
- **a-prepared-site-gets-the-camera.** `validation_core.prepare_site` puts the camera on its rect after the last staging
  call of the prep. A jump that raises or is refused leaves the site's verdict, its rows and the open scope's
  preconditions as they were, and writes one SITE note `<rid>_camera` (`t_a_prepared_site_gets_the_camera`).
- **a-concept-scene-aims-before-its-clock.** A FlowWorks concept scene's `_Stage` puts the camera on the cells that its
  staging calls named, before its first clock, once. After a load (a snapshot reload, a mid-way load, the river site) it
  aims again, at the cells staged after the load, else at the site before it. It aims again when the site's centre moves
  `MOVED` cells or more. It never moves a camera that the scene framed itself, until the next load. A jump that raises
  leaves the scene's rows as they were; each note goes to the receipt's `camera` list
  (`t_a_concept_scene_aims_before_its_clock`).
- **a-modcheck-chain-gets-the-camera-on-its-anchor.** `runner.run_suite` puts the camera on the anchor before each live
  chain's body, once per chain, and never for an offline chain. A jump that raises leaves every verdict as it was; the
  note goes to the chain's setup records (`t_a_modcheck_chain_gets_the_camera_on_its_anchor`).
