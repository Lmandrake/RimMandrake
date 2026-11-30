./publish refuses a path you already 'git rm'd or 'git mv'd (git add --all -- <path> finds it in neither tree nor index): delete with plain rm, or 'git reset -- <path>' after git rm, then name the path to ./publish (2026-11-16, RIMMANDRAKE_CLEAN_SLACK_SWAY_POLE_WIRES_ONLY_NOT_CONDUIT)

- Filed 2026-11-26 (CONFIGERRORS_FIX_FIVE_MORE_ON_LATEST_LOAD): ./publish refuses a path that git mv already removed from the index (git add --all -- <old path> finds no match). Move an item file with plain mv, or publish the new path and the old path in two ./publish calls.
item: CONFIGERRORS_FIX_FIVE_MORE_ON_LATEST_LOAD
