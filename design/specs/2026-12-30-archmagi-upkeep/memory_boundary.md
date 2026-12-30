# Boundary: which program holds the memory of Archmagi

Code: `src/RimMandrake/Utils/host_memory.py`, started by the act `host_memory` of `src/RimMandrake/rimflow/upkeep.py`. Tests:
`src/RimMandrake/Utils/selftest_host_memory.py`. Version 0.1.0. The user, 2026-12-30, of two acts that the Conductor did by hand:
"This feels like something Ops should be doing for us periodically".

## ACCEPTS

- **augurs-reading.** The free memory of Windows in Augur's `live/windows-host.json`, looked at by each pass of the metronome's
  chores phase (about each 2.5 minutes); one PowerShell call for the holders when memory is short.

## DOES NOT SURVIVE (not promised)

- **the-cache-of-linux-is-not-handed-back.** Measured: Windows gains 3 GB at the most and loses it within 108 s, for about
  17 GB of extra disk reading (the table in `host_memory.py`; raw: `observed/2026-12-30-archmagi-memory/`). So no program does it.

## PROMISES

- **host-memory-names-the-holders-once.** When free memory of Windows stays under 6 GB for 5 minutes, the Conductor log gets one line
  with the largest holders and their sizes, and no second line until free memory was over 8 GB. Danger: a game start pushes the
  others to the disk, and nobody knows what holds the memory.
- **host-memory-a-short-dip-says-nothing.** A dip under 5 minutes gives no line, and minutes that were not read do not count.
- **host-memory-a-missing-reading-is-unmeasured.** A missing or old reading is said as UNMEASURED; after an hour it is a fault.
- **host-memory-a-failed-list-is-tried-again.** A holder list that failed is a fault with its cause, and the next pass asks again.
- **host-memory-reads-windows-and-linux.** The disk cache of Linux is named apart from what WSL holds. An empty list or a torn file
  is an error, never "no holders". The program stops no process, frees nothing and rings no phone.

Offline simulation: yes. Stand-in readings and holders in a temporary folder; no PowerShell and no Conductor log.
