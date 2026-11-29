A hand detached_helper launch takes no ledger lease: it writes a run record, and its helper claims the item only when it starts, minutes later. The record (gather's runs, the clone lock) and work_bundle.hand_admit under the bundle store lock are what keep a second run off the ticket; do not rely on a lease in that window.
item: RIMMANDRAKE_REMOVE_FILER_GRACE_WINDOW_TICKETS_WAITED_A_DAY
home: design/specs/2026-11-24-work-bundles/boundary.md
