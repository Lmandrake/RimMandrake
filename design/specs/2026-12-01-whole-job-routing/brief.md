# Send a whole item to a machine with room

The Conductor sends whole Codex and Gemini jobs by making a folder, copying it and starting a unit.
The Maturation page and its tickets-by-hour graph missed this work. Build on the December 1 work
router and the Workshop lane's provider order, claims, host transport and control admission.

1. Give both whole-job runners a 24-hour hang guard. Reproduce the short deadline with fake providers.
2. Add one router command for an open offline item and a provider. Use the lane claim to send it
   to a measured host. The ticket's own check can be absent or use a tool other than a selftest.
3. Read actual starts and ends on each machine, including existing Conductor jobs. Show the live
   provider and machine in the Maturation page and the tickets-by-hour graph.
4. Send a small real job to each host. Capture the units, visible rows and result receipts. One
   job exercises the Codex order without a lane selftest. Only close with all three outcomes proved.

Read `skills/using-rimflow/SKILL.md`, `skills/clone-landing-commits/SKILL.md` and `skills/BY_WORK.md`.
The owner's holds, provider orders, pauses and pipeline stops govern these jobs.

```sh
python3 src/RimMandrake/rimflow/work_router.py send ITEM_ID --provider codex
python3 src/RimMandrake/rimflow/work_router.py send ITEM_ID --provider gemini --brief brief.md
```

Pass `--host Archmagi` or `--host SteveDesktop` for work that needs a particular host.
