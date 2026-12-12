# Visit an intact original fixture after an unread observation

Code: `src/RimMandrake/Utils/scene_range.py`, `src/RimMandrake/Utils/range_live.py`, `src/RimMandrake/Utils/selftest_range_fixture_visits.py`.
Tests: `src/RimMandrake/Utils/selftest_range_fixture_visits.py`.
Offline simulation: yes; actual record readers, visit drivers and CLI gates run over scripted game transports. No game, model or gameplay acceptance runs.

## PROMISES
- **fixture_readiness_is_not_acceptance**: an immutable first pass with every scenario attempted can retain a complete original fixture while an owner-only observation remains UNMEASURED. A visit-purpose reading returns FIXTURE_READY, never the acceptance reader's OK; default and check-specific acceptance retain observation requirements. Reading the fixture changes no record or observation.
- **every_original_is_still_required**: readiness requires the current fingerprint, confirmed saved fixture, all original primary and auxiliary map identities and nulls, every scenario attempt, finite measured time, the complete staging registry, measured loaded mod list and unchanged saved bytes. SITE, UNRUN, PARTIAL, missing originals and unknown purposes refuse. Changed fingerprints and native defs still require fresh rehearsal.
- **targeted_visit_never_restages**: a selected visit reads only the requested existing scenario, restores the original save before and after it, and leaves newly unread results INCOMPLETE. No builder or staging operation is reachable; failed restoration remains a site fault.
- **live_authority_precedes_fixture_reuse**: the CLI checks live authorization and fixture readiness before consulting or loading a game. Fixture readiness cannot authorize a run or record a PASS.

The harm is an owner-only flight observation blocking a permitted observation of an otherwise intact saved fixture. Requiring globally COMPLETE observations before every visit is our implementation rule; the no-flight order and single immutable pass remain binding. This admits only the same current fixture: it excuses no changed source fingerprint or native-def identity.
Range: complete/incomplete first passes; missing/unread bar results; selected/all scenarios; every null/map/save/time/staging defect; same/changed source and loaded list; refused/unreadable/open authorization; unchanged/changed saved bytes. No case claims mod PASS from apparatus readiness.
