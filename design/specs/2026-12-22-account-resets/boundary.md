# BOUNDARY: the account reset tracker, Design Version 0.1.0

Code: `src/RimMandrake/Utils/account_resets.py`, `src/RimMandrake/Utils/account_reset_page.ps1`, the units
`src/RimMandrake/Utils/systemd/rm-account-resets.{service,timer}`, and one line in `./acct status`.
Line: `RIMMANDRAKE_TRACK_ACCOUNT_RESETS_BEFORE_REDDIT_DOES`. Order of the user, 2026-12-22 (S20261223T030711Z-2b84).
Each promise has a test of its name in `src/RimMandrake/Utils/selftest_account_resets.py` (`t_` and underscores).

Offline simulation is yes: every source is a text, so planted feeds, screens and meters cover the program. The network,
`codex app-server`, a Claude Code window and his Chrome are measured on the live timer and by hand.

## What each source can and cannot tell (measured 2026-12-22)

| source | it can tell | it cannot tell |
|---|---|---|
| `codex app-server`, `account/rateLimits/read` | the exact count of Codex resets held, 0 included, and each deadline | why; a null count is unknown |
| `/usage` in a Claude Code window, per account | that a reset can be claimed, and its last day | that there is none: no notice proves nothing |
| claude.ai Settings > Usage, "Limit resets" | the resets held, 0 included | whose page it is: it is matched by weekly figure and reset time |
| chatgpt.com Settings > Usage | the count, and when a reset was received and used | nothing that the app-server lacks, except that history |
| the three feeds | that a reset was announced, its kind, often its deadline | whether one of our accounts got it |
| the weekly meters | that a meter was refilled before its time | whether a held reset was used or one was given |

`claude -p /usage` prints no notice, and `/api/oauth/usage` answers `ineligible_reason: surface` to that caller. The
program does not pose as another client.

**Why the account pages are read by hand only.** Chrome refuses remote debugging on his own profile, the cookies of the
profile are bound to Chrome, so a headless copy is signed out, and the Machinist extension is not loaded in his Chrome.
What works is one visible window read through Windows accessibility for about 10 s: too much for a timer on his screen.
On 2026-12-22 the `Default` profile was signed in to system on claude.ai and to the Codex account on chatgpt.com; `Profile 3`
(steven) was signed out of claude.ai. The program switches no account and signs in to none.

## ACCEPTS

- **the-feeds-forms.** RSS from whenaireset.com and claude-resets.com, JSON from codexresets.com. Another form reads `failed`.
- **a-login-with-a-valid-token.** An account whose access token ends within `account_usage.VAULT_MARGIN` is not opened,
  because a window would refresh the token. It reads `could not look` until `account_usage` has warmed it.

## PROMISES

- **first-pass-is-one-line-with-what-can-be-claimed-now.** The history is taken in silence.
- **an-offer-no-account-can-hold-is-not-called-open.**
- **repeat-events-are-silent.**
- **a-new-event-is-told-once.** One `NEEDS CONDUCTOR` line in the Conductor log, which wakes the Conductor window.
- **an-event-already-old-when-first-seen-is-kept-and-not-announced.** Old is more than `OLD_S` between the reset and the
  pass that first saw it. It stays in the record.
- **an-old-banked-reset-that-is-still-open-is-announced-with-its-year.**
- **an-old-event-changes-no-accounts-standing.** Only a deadline still open when the event was first seen counts.
- **a-year-is-left-out-only-for-the-year-of-today.**
- **two-feeds-naming-one-reset-are-one-event.**
- **a-feed-that-edits-an-item-tells-nothing-new.**
- **feed-text-never-reaches-the-conductor.** A Conductor line holds our own words, times and a link of a known form. The
  feed's words are shown by `now` alone, in quotes.
- **the-four-answers-of-a-feed-stay-apart.** `ok`, `empty`, `could not look`, `failed`; `zero` comes only from a source that counts.
- **a-hung-feed-ends-long-before-the-unit.**
- **a-feed-that-is-down-is-silent-and-named.**
- **a-blind-pass-writes-no-ok-reading.** The deadman check reads `ok.json`, so a tracker that runs and sees nothing goes red.
- **codex-null-is-unknown-and-zero-is-zero.**
- **a-codex-reset-that-lands-is-told-with-its-deadline.**
- **no-notice-is-never-zero.**
- **a-notice-that-comes-and-goes-is-told-once.**
- **the-usage-screen-is-read-and-2x-is-no-deadline.**
- **deadlines-in-the-feeds-own-words.**
- **an-early-refill-is-told-and-a-reset-on-time-is-not.**
- **an-early-codex-refill-is-told.**
- **24-hours-before-the-deadline-one-line.**
- **a-used-reset-gets-no-warning.** Used means: its account's meter refilled early with no direct reset announced near
  that time, the server or the account page counted 0, or `account_resets.py used <account> --why`. One use spends one offer, the one that ends first.
- **a-notice-still-shown-after-a-refill-stands-open-again.**
- **a-log-that-cannot-be-written-keeps-the-line-owed.**
- **an-unreadable-state-changes-nothing.** Unreadable means that `latest.json` and `previous.json` cannot give a state.
- **a-state-that-a-crash-zeroed-goes-on-from-the-pass-before.** At the worst it tells one pass's lines a second time.
- **the-state-is-on-the-disk-before-it-takes-its-name.**
- **the-window-is-driven-to-usage-and-no-further.**
- **an-offer-to-use-a-reset-gets-no-key.**
- **this-program-can-claim-nothing.** It types three keys, calls one Codex read method, and clicks nothing on a page.
- **the-account-page-is-read-and-filed-under-its-account.** A page that fits no account, or two, is filed under none.
- **a-page-that-says-none-is-zero-until-a-newer-banked-reset.**
- **the-status-line-says-when-it-could-not-look.**

## LIMITS

- `WARN_S`, 24 h: the order's own figure. Danger: a held reset dies unused.
- `OLD_S`, 7 days. Danger: an old post read as a fresh refill changes how the accounts are spent; the danger of a tighter
  one is a real reset that a slow feed lists and nobody is told. Feed delay, 2026-12-25 to 12-30, six resets: 6 min to
  12.1 h (whenaireset, answering `ok` on every pass). claude-resets has listed one 307 days late.
- `REFILL_LOW` 5% and `REFILL_DROP` 5 points: over the meter series of 2026-10-26 to 2026-12-22 the rule finds the six early
  refills, on eleven meters, and nothing else. Danger of a looser rule: a corrected meter reads as a reset.
- The time limits of the reads (30 s a feed, 60 s a screen, 120 s the app-server, 600 s the unit): the danger is a hung
  source that stops the timer for good. The longest whole pass measured is 2.9 s, and the app-server alone 13.7 s cold.

## DOES NOT SURVIVE (not handled)

- **a-notice-in-new-words.** A notice that does not name a reset the way `NOTICE_RX` knows reads `empty`. The feeds still tell the announcement.
- **two-resets-of-one-account-with-one-deadline.** They read as one unless the notice gives the count.
- **a-5-hour-meter-refilled-alone.** Only the weekly meters are watched.
