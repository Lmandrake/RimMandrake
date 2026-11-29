# Polish: remote run spend

- `design/specs/2026-11-29-remote-run-spend/boundary.md` PROMISES a-finished-remote-run-keeps-the-hosts-spend says the record takes `token_unit` "(when weighted)"; `remote_live_status` copies `tokens` with any stamped `token_unit`, and the readers (`maturation_dispatch.view_tokens`, `cap_for`, `run_void`) count only `weighted_v2`. Say "(with its stamped unit)" or test the unit there. No reader is wrong today: every host finish stamps `weighted_v2`.
