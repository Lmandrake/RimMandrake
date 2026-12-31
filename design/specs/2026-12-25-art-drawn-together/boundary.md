# BOUNDARY: art pictures are drawn several to a Codex request, and a program finishes each one

Code: `src/RimMandrake/Utils/artpipe/drawtogether.py` (who goes with whom, the switches), `art_finish.py` (render to picture),
`imagecall.call_many`, `awaydraw.call_many` and `draw_many` (the same on Guardian), and `process_codex_job` in `artpiped.py`.
Tests: `src/RimMandrake/Utils/artpipe/selftest_drawtogether.py`. The request itself and the tie between a render and its image call:
Dispatch's `door_images.py` (`~/dev/Dispatch/design/specs/2026-11-23-one-codex-door/boundary.md`). Numbers: `measured.md` beside this page.

The split: the agent of a request runs one script that makes the image calls, and ends. It copies, resizes and looks at nothing.
The prompt of a job goes to the image tool word for word. A turned view of a master and a picture that only follows a canon
reference are the exception: there the agent looks at the attached picture and writes the image prompt, two to a request at most.
The daemon keeps the queue, the claim, the gates, the retries and the registry.

Offline simulation: yes. The tests run real daemons with a mock worker, and the away service through a fake `ssh`.

## SWITCHES

Read from the control store while the daemon runs, every `REREAD_S`; no restart.

- `./pipe set art.program_finishes false --why "..."`: the Codex agent finishes each picture itself, one to a request, as before.
- `./pipe set art.pictures_per_request 1 --why "..."`: one picture to a request; a program still finishes it.
- `artpiped.py --way N` sets both for one daemon (0: the agent finishes; N: a program does, N to a request).

## PROMISES

Finishing (`art_finish.py`). A job can name its rule in the field `finish`; else its own words decide.

- **an_object_is_centred_and_keeps_its_margin.** The longer side fills 94% of the canvas, a head half of it. A small render is not enlarged.
- **a_strip_meets_both_edges.** The feathered ends of the render are cut off, so copies side by side join.
- **a_change_of_a_picture_keeps_its_frame.** A state of a thing lies where its master lies.
- A sheet of parts keeps its frame too, with no margin: `design/specs/2026-12-31-check-of-a-drawing/boundary.md`.
- **a_turned_view_is_as_tall_as_its_master**, when it is within `SNAP` of that height. A view that is really lower stays lower.
- **a_ground_covers_its_canvas_and_tinted_art_is_grey.** A picture on a key colour keeps its hue, because a later step cuts by it.
- **dust_goes_and_a_useless_render_is_refused.** An empty render, a solid ground where a clear one was ordered, or a grey fog round a solid subject out to the edge of the canvas is a failed attempt.

Drawing together (`drawtogether.py`).

- **every_job_gets_its_own_picture_from_few_requests.** The render stays beside the picture as `<id>_source_<W>x<H>.png`.
- **a_request_is_made_of_like_pictures.** The oldest waiting job leads; then the views of the same master, the same kind, the same family.
- **each_order_is_answered_whatever_the_drawing_does.** A thread never waits for a request that ended.
- **a_failed_picture_fails_alone.** **a_worker_that_dies_loses_one_attempt_of_one_picture.**
- **a_limit_in_a_request_costs_the_pictures_after_it_nothing.** They go back to `pending/`, and the Codex channel stays on.
- **a_request_that_could_not_start_spends_no_attempt.** **a_lost_machine_costs_its_pictures_nothing.**
- **an_order_that_waits_can_be_given_back.** **a_stop_waits_only_for_what_is_being_drawn.** So does a pause, a dead login and the leave line.
- **the_detectors_cut_holds_for_all_machines_together.** The cut counts requests, not jobs.
- **a_turned_view_is_left_to_the_agent_and_a_change_is_not.** **the_words_for_the_image_tool_hold_nothing_for_an_agent.**
- **guardian_draws_several_to_a_request_too.**
- **one_to_a_request_is_a_switch_of_its_own.** **with_the_switch_off_the_agent_finishes_as_before.**
- **the_two_switches_are_read_while_the_daemon_runs.** A store that cannot be read changes nothing in a running daemon.
  **the_switches_are_declared.**

## LIMITS

- `MAX_TOGETHER` 8: danger: a request that dies early sends all its later pictures back.
- `VIEWS_TOGETHER` 2: danger: an agent that writes the prompts of many views mixes them. Two is what was measured.
- `REREAD_S` 30 s: danger: a store read before each picture.
- `SNAP` 25%: danger: a crouching or lying view is stretched to the height of a standing one.
- The deadline of a request is the picture deadline once for each picture in it.

## DOES NOT SURVIVE

- A render whose subject lies wholly on one side of the canvas because the order said so: `fit` centres it. Name the rule in `finish`.
- A Guardian whose clone, Dispatch or MandrakeWorkflows is older than this page: it does not know `draw_many`. Its slots go to 0, its jobs
  go back, and Archmagi draws on alone.
