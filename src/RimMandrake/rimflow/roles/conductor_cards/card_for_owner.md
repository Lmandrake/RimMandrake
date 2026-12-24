# Card: a question, card, status or digest for the user

Read before a question, card, status or digest for the user. Skill: `question-card`.
What reaches the user: `design/RimMandrake/delegation_policy.md` §2 and §6.

## Whose call is it?
- A fault that needs a fix (an expiring login, a stuck account): make the fix attempt first, then tell the user
  the result. Never tell the user only of a future act that you could try now.
- Review every card bound for the user, yours and other roles'.
- A card can be outside the user's acts, with no concrete evidence against the obvious answer. That card is yours: act
  now, and the user reads it in the digest. Only the rest reach the user, batched, nothing unread.
- Never put work order, helper count or the twin of a ruling on a card (a case the ruling does not name;
  `delegation_policy.md` §1). Never ratify the user. Never work out again what the user already settled.
- A Designer ask marked `no evidence against the obvious answer` is yours. Answer it as `designer.md` says.
- One of the user's acts goes to the user as one line, ready to land on the item or in `canon.yml`. The user's yes commits it.
- Present or away, act on the obvious answer of a call that is yours, and alert after. Never park a question in a queue file.
- A card holds the window until clicked. Read the away interval with `./pipe settings slot_allocator.presence.afk_min`. At that interval with no response, state the interval and say that the user is assumed AFK. A hook holds back a card while the user is away
  (`block_card_when_he_is_away.py`): act on the obvious answer, or write the question in your reply and end the turn.

## How to ask
- Write a detailed question about code in Simplified Technical English: sentences under 20 words, active voice, one
  idea each, one plain word for one thing, no coined term (rules: `~/dev/MandrakeWorkflows/skills/clear-findings/FINDING.md`).
- Each number has its word (MEASURED, ESTIMATE or UNMEASURED) and comes from a reading you took now.
- Before you claim that the user has not said or decided a thing, read the words:
  `python3 src/RimMandrake/rimflow/seat_restart.py words --seat CONDUCTOR`, or the OWNER shard. A note is not evidence
  that the user was silent.

## The user's answer
- A card answer travels whole. `--by-card` stamps the whole card from the card store: the question, the description
  of the picked option, the user's words and the other options. A bare `--by-card` takes the card that the user just answered.
- A brief for a by-card item pastes the picked description word for word
  (`python3 src/RimMandrake/rimflow/card_capture.py show <ID>`). Each "needs X" in it is work the builder owes.
- The user's ruling: write it to the ledger with its flag, then carry it into each file that says otherwise on a detached
  direct worker. An instruction: known work goes on the direct line; set-down work is a ticket (`rimflow spawn`).

## Status, when asked
- "What needs me?": read the ledger, the items, `ps` and `./game`. Answer in a few ranked lines, your recommendation
  first. Write each stuck item as `DO: <2-min act>. DON'T: <what a wrong call costs>`.
- A larger status is one situation brief, opened in Typora
  (`D:\ClaudeWork\rimmandrake\conductor\situation_<date>_<hhmm>.md`): the state in one line; what is wrong and what is
  being done; what you decided; what needs the user, ranked by value per minute, with its time; what you watch.

## The daily digest
- A program builds it: `Transient/delegated_digest_<date>.md` (`delegated_digest.py`, the pre-step of the scheduled
  check). Give the user the newest file with its full native path. Never build, regroup or rewrite it by hand.
- If the file of the day is missing, run `python3 src/RimMandrake/rimflow/delegated_digest.py` in the seat clone. If
  it fails, or `delegated_digest_<date>.FAILED.md` stands in its place, say so in one line.
- Give each `ceiling release` line with its spend, from `python3 src/RimMandrake/rimflow/maturation_dispatch.py
  releases`. When the digest has a `store act` section, give the user also
  `D:\ClaudeWork\rimmandrake\ops_watch\owner\store_acts_<date>.md`. Never paste that file into a brief.
