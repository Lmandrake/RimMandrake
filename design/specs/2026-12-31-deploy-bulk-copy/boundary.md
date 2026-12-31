# Deploy bulk copy: boundary page

Code: `src/RimMandrake/Utils/deploy_bulk.py`, used by `deploy_custom_mods.py` (`copy`, `compare`). Tests:
`src/RimMandrake/Utils/selftest_deploy_bulk.py` (offline, with a stand-in for tar.exe). Line:
`RIMMANDRAKE_MOD_DEPLOY_CARRY_THOUSANDS_OF_SMALL_FILES_OVER_IN`. Index page:
`design/specs/2026-11-26-deploy-index/boundary.md`.

Why: on 2026-12-31 a deploy of the Faces mod (38,790 files, 424 MB) and six other mods took about 50 minutes. The run
that deployed held the game's lock (`game_lock.py`) all that time, so no other run could use the game. Each file cost its
own trips through the WSL mount of the Windows drive: 31 files a second to write, one by one. Windows' tar.exe unpacks a
stream of the same files beside the disk, and streams them back for the check.

Measured 2026-12-31 on Archmagi, load average 20 to 45, on a target that no game uses:

| step, for the Faces files | the slow way | the bulk way |
|---|---|---|
| write them | 31 files a second, one by one | 9 s in all, eight tar.exe at a time |
| read them back the first time | 154 s, one tar.exe | 19 s, eight at a time |
| list the target with sizes and times | 104 s, one folder at a time | 10 s, 24 folders at a time |
| the whole deploy into an empty target | 3,168 s (write 2,573 s, verify 595 s) | 37 s, and 46 s on a second run |

The two targets of the last row were compared file by file: 38,790 files in each, in the same 420 folders. The bytes, the
modes and the modified times were equal, and the bytes were equal to the source. A picture that a Windows process held open
made the bulk deploy print `BULK COPY INCOMPLETE`, name the picture, print `STILL DIFFERS` and exit 1.

## ACCEPTS

- **a-windows-drive.** A folder under `/mnt/<letter>/`, and at least `MIN_FILES` files to write or to read. Every other
  deploy goes one by one, as before this page.
- **a-plain-name.** A path of printable ASCII that `tar -T` and Windows both take as plain text. Every other name goes one
  by one.

## DOES NOT SURVIVE (not handled)

- **a-change-of-the-source-during-the-copy.** The bulk copy proves the bytes that it sent. The verify step of the deploy
  then compares the target with the source as the source is at that time.
- **a-link-inside-the-target.** tar.exe replaces a link inside the mod's folder by a real file or folder. The one-by-one
  copy writes through the link.

## PROMISES (each one is owed a test of the same name)

- **many-files-go-in-bulk-and-a-dll-goes-alone.** A DLL and its `.srchash` never go in the bulk copy: a running game locks a
  DLL, and the `.srchash` file waits for its DLL.
- **a-bulk-copy-that-fails-in-part-says-so-and-the-rest-goes-one-by-one.** A file is carried only when its bytes came back
  from the target equal to the bytes sent. The exit code of tar.exe decides nothing. When a file is missing, the deploy
  prints `BULK COPY INCOMPLETE` with the count and the fault, and writes each such file by the one-by-one copy.
- **a-partial-copy-never-reads-as-a-success.** When the one-by-one copy cannot write them either, the deploy names the files,
  prunes nothing, prints `STILL DIFFERS` and exits 1.
- **a-tar-that-never-ends-is-stopped-at-the-limit.** Each tar.exe stops at `LIMIT_S`; its files go one by one.
- **a-tar-that-cannot-start-leaves-the-files-to-the-single-copy.** No tar.exe, or one that cannot start, is a slow deploy and
  not a failed one.
- **a-file-read-back-is-not-read-again.** The deploy index learns each carried file from the read-back, with the size and
  time of that read. The verify step opens the file again only when its size or time is another one.
- **an-unknown-target-is-read-in-bulk.** Target files that the index does not know are read in one bulk read, and so are the
  files of a `--full-read`. A file that the bulk read did not bring is read by itself.
- **few-files-a-linux-folder-and-odd-names-go-one-by-one.** See ACCEPTS.
- **a-windows-time-is-read-exactly.** A Windows time of 100 ns reaches the index with no digit lost.
- **the-listing-is-the-same-many-folders-at-a-time.** The inventory of a Windows folder reads many folders at the same
  time. The inventory has the same files, sizes and times as one folder after the other.
