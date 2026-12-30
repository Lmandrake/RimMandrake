# Boundary: the pages that the user has settled close themselves

Code: `src/RimMandrake/Utils/review_pages.py`, started each 5 minutes by the act `review_pages` of
`src/RimMandrake/rimflow/upkeep.py` in a unit of its own. Tests: `src/RimMandrake/Utils/selftest_review_pages.py`. Version 0.1.0.
The user, 2026-12-30, of two acts that the Conductor did by hand:
"This feels like something Ops should be doing for us periodically".

## ACCEPTS

- **his-screen.** Chrome windows whose address is a file under `D:\ClaudeWork`; the told state of Ops
  (`~/dev/Ops/data/inform.json`); the closed lines of the ledger.

## DOES NOT SURVIVE (not promised)

- **a-settled-page-with-no-record-of-its-path.** `./ops need` without `--open <page>`, and a closed line that names only a folder,
  tie no page to his answer: the page stays open.
- **picks-that-a-page-keeps-only-in-its-memory.** Typed text is looked for; a button that he pressed and that the page saved nowhere
  is not.

## PROMISES

- **pages-a-settled-page-closes-and-is-logged.** A page closes after `./ops done` of the item that names it (`--open`), and
  its path is one line in `closed_pages.log`.
- **pages-a-closed-line-needs-the-page-and-his-answer.** A closed ledger line closes a page only when it names the page's whole path
  and carries his words or his card answer.
- **pages-doubt-keeps-it-open.** The page stays when its window holds another tab, is in front, reads another address, or can hold typed
  text that is not saved. The doubt is said; the typed text is never written. Danger: his words are lost.
- **pages-never-takes-the-focus.** A pass raises, moves and starts no window, leaves the window in front alone, closes nothing
  within 60 s of his last key or mouse move, and leaves a page that could answer the close with a "Leave site?" question. When
  another window came to the front during a close, the pass fails and says it. Danger: his keys land in another window
  (2026-12-30: "why are browser windows wildly popping up on my screen and stealing focus?!", at the live test of this program).
- **pages-shown-again-or-changed-after-he-settled-stays.** A page that was opened, shown, asked about or changed after he settled it
  stays.
- **pages-the-older-of-two-copies-closes.** Of two windows with the same whole address, the one that was shown first closes.
- **pages-only-local-pages-under-claudework.** No other window is closed, and no text field of another page is read.
- **pages-says-what-did-not-close.** A window that Chrome kept open, or that changed between the read and the close, is said and is
  not in the log. Without `--apply` nothing closes.
- **pages-could-not-look-is-an-error.** An unread or half-read window list is COULD NOT LOOK, never "no page".

Offline simulation: yes. Stand-in windows and pages in a temporary folder. Live, 2026-12-30, on four test pages: the settled page,
the page with saved text and the older copy closed; the page with unsaved text stayed.
