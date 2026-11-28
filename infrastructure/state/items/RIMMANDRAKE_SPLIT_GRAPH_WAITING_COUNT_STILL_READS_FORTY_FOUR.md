# RIMMANDRAKE_SPLIT_GRAPH_WAITING_COUNT_STILL_READS_FORTY_FOUR — the graph's "non-mod 44" shows its split

The owner read "mod 44, non-mod 44" on the Tickets by hour graph of `MATURATION_NOW.md` and the block below it
counts 702 non-mod tickets, 545 of them "waiting for its mod's Maturation Pipeline run". The page does not say how
the two counts relate.

## spec

- The graph's count of waiting non-mod tickets shows its split by group beside it, in plain words: how many are
  ready to start now and why each of the others has not started.
- One ticket has one class, made by one rule, in the graph and in the block. The page never calls a ticket "not mod
  work" and "one mod's work" in the same block.
- Where the graph and the block count different sets, one sentence beside the graph says which tickets the graph
  leaves out, with the count.
- The page shows no token or spend figure.

## verify

- `python3 src/RimMandrake/Utils/run_selftests.py --only selftest_maturation_trend selftest_maturation_nonmod`
- The live page after `./publish`: the graph line and its split, with the time.

## criteria

- On a fixed ticket list, the graph's waiting non-mod count equals the sum of the split beside it (red on the base).
- On a fixed ticket list with a ticket of one mod's work, the graph and the block give it the same class.
- A planted fault "a group is left out of the split" turns the first case red.

## refs
file: src/RimMandrake/Utils/maturation_trend.py
file: src/RimMandrake/Utils/maturation_nonmod.py
