# polish: design/specs/2026-11-30-file-carries-its-order

- record: order_signals.py signal shared-files is measured, not built as a return (item
  RIMMANDRAKE_ASK_ORDER_AT_FILING_WHEN_FACTS_SUSPECT_ONE, replay of 2026-11-30 over 2585 filings): it fired on 250, and
  0 of them got a block (within one day or later). A return would send back 250 filings to catch none that the ledger
  shows. Look again if a later replay shows blocks on its firings.
- record: order_signals.py signal named-ticket is measured, not built as a return (same replay): it fired on 621 filings
  (24% of all), 56 got a block within one day, 565 never; without the --caused-by parent it fired on 347, 54 blocked.
  Look again if a narrower form (an id named with "after", "follows", "when ... closes") is measured.
