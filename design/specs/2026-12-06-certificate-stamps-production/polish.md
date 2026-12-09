# POLISH: the certificate's stamps (`judge_certificate.py` test_paths and build_id, beside `boundary.md`)

Review claims that break no promise on the page and that no ordinary input reaches; one line each.

- `test_paths` takes a test's declared `reads` as given, an absolute path included. An absolute path names one machine's
  disk: Pyrelands' T_ULLAI_HERD_MIGRATES declared Archmagi's `/mnt/c/.../Races_Animal_Base.xml`, which SteveDesktop does
  not hold, so a stamp made on one machine read stale on the other (seen 2026-12-09; the read was dropped from the
  table). A form check could refuse a `reads` entry outside the repo. risk: none to a verdict; a rerun on each machine.
- `maturation.py certificate <Mod>` (read only, no `--run`) in a slim clone reports a test that declares a Textures or
  Sounds folder as `ran_on_this_build` stale, because that folder hashes without its media. `--run` refuses there (the
  slim-clone media guard), but the read-only line names a stale stamp, not "could not look". Seen 2026-12-09: 6
  GimmeSomeSlack and 7 WreckedMachines refusals that read OK in a full clone. risk: a reader classes a green mod stale.
