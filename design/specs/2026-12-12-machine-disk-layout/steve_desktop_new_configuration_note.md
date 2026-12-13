# SteveDesktop's disks since 2026-12-13: the simple note

Written for item RIMMANDRAKE_RECONFIGURE_STEVEDESKTOP_DISKS_TO_STUDY_PICK_A, on the user's order of 2026-12-12:
"Write up its new configuration in a simple note and add it to appropriate skills about how to use SteveDesktop including
a note to NOT attempt to reconfigure its hard dri[ves]". The skill edit is owed to a curation session
(lesson filed with `lessons.py`, naming this file). Until then, the `using-stevedesktop` skill and
`infrastructure/stevedesktop/RUNBOOK.md` §"~/rm lives on its own disk" carry the same facts.

## Do not reconfigure SteveDesktop's disks

Do not move, grow, shrink, split, re-mount or re-place any disk, folder tree or `.vhdx` file of SteveDesktop, and do
not "free room" by moving work to `D:`. The layout was studied once, picked by the user, and built on 2026-12-12 and
2026-12-13. Read `design/specs/2026-12-12-machine-disk-layout/study.md` first. That study is a committed, protected
page: write no second study. A shortage of room goes to the Conductor with a measurement, as the
`using-stevedesktop` skill says.

## The configuration

| where | what it is | what lives there |
|---|---|---|
| `C:` | the NVMe, 931 GB, about 290 GB free | Windows, Steve's own files (never ours to touch), and two fixed-size disk files of ours, below |
| `C:\WSL\rmssd\rm.vhdx` | 80 GiB fixed, label `rmssd`, mounted at `~/rm` (`/dev/sde`) | `store.git`, `mirror.git`, the seat clones, the runners (`runner`, `runner_b`, `dispatch`), `bench` |
| `C:\WSL\rmssd\rmbig.vhdx` | 300 GiB fixed, label `rmbig`, UUID `a15751f7-5aa0-460f-af50-608afe31b1a0`, mounted at `~/rmbig` (`/dev/sdf`) | every run clone of kind `helper`, `scratch` and `mod` (`~/rmbig/runs/clones`), the kept check trees (`~/rmbig/treecheck-kept`), the checks' temp folder (`~/rmbig/check-tmp`), a seat's temp folder (`~/rmbig/seat-tmp`) |
| `D:` | the 14 TB hard disk | the Linux system image `D:\WSL\Ubuntu\ext4.vhdx` (`/`), Steve's folders, `D:\ClaudeWork`, the old PC's files (`D:\sjlewis`); nothing that work reads or writes all the time |
| `/dev/shm/rm-publish` | RAM | a publish's selection and style trees, made and deleted by each publish (`RM_PUBLISH_TREE_DIR`) |

- Both disk files are fixed size: neither can grow into `C:`. A leak fills its own disk, the pool floor refuses new
  clones and names the disk, and Steve's files stay safe.
- Placement is `RM_BIG_ROOT`, `RM_BIG_KINDS`, `RM_TREECHECK_KEPT_ROOT`, `RM_CHECK_TMPDIR`, `SEAT_TMP_ROOT` and
  `RM_PUBLISH_TREE_DIR` in `infrastructure/stevedesktop/testcentre_env.sh`, decided by `work_disk.py`. Change it there only.
- A `.lock` file for each clone name stays under `~/rm/runs/clones` whichever disk holds the clone (one name, one lock).
  These files are empty. They are not clones and take no room.
- Mounts: `rm-ssd-mount.service` (`~/rm`) and `rm-ssd-mount-big.service` (`~/rmbig`); both wait for their label and ask the
  elevated task `\RM SSD Attach` to attach the disk file. `rm-ssd-check.timer` reads both and writes ON_NVME only
  when both are mounted from their own disks and `C:` is NVMe. `rm-pool-room.timer` counts room on the disk where
  the machine puts its run clones.
- Check where a path is: `findmnt -T <path>`. `df -h /` shows about 900 GB free: that is the hard disk, and it is
  room for nothing above.
