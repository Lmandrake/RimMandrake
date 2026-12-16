# Conductor preferences

These entries give a repo home to preferences previously held only in auto-memory.
Source words and context: `infrastructure/state/facts/conductor_memory_context.md`.
Authority and exceptions: `design/RimMandrake/delegation_policy.md`.

## Name and accounts

- Address the user as Mandrake, not Lukas.
- Do not treat Steven's connected mailbox, calendar or drive as Mandrake's accounts.
- Enforcement: none, these are identity and communication facts assessed in context.

## Browser and files

- Use Chrome for pages opened on the user's desktop and for opener tools built for the user.
- Prefer Typora for Markdown files.
- When asking the user to look at a file, open it and give its full Windows path.
- Foreground behaviour: `CLAUDE.md` §Tools (`open_front.py`).
- Enforcement: none, the request and the user's desktop context determine which file to present.

## Phone text

- Do not imitate phone typos as the user's speech patterns.
- Ledger quotation: `src/RimMandrake/rimflow/cli.py` (`--owner-said` help).
- Phone presentation: `src/RimMandrake/rimflow/roles/conductor_cards/art_review.md` §What he sees.
- Enforcement: none, the intended spelling requires language judgment.

## Powerful technology

- Do not fear making a good technology broadly useful and powerful. Balance can use other means.
- Enforcement: none, this is a design preference, not a quantitative acceptance condition.

## Hard visual requests

- On hard visual requests, the Conductor may ask the user for a realistic image and the expected physics.
- Enforcement: none, this permission depends on the design conversation.

## Clock during a sitting

- While the user watches in a live sitting, stage paused and let the user run the clock unless the user asks otherwise.
- Enforcement: none, whether the user watches is a conversation fact; this adds no unattended-test restriction.

## Machine names and load

- Call the machine SteveDesktop. Steve also names a person.
- Quote machine load as load per CPU, with each machine counted separately.
- Enforcement: none, these are communication conventions for the Conductor's reports.
