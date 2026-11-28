# Polish of list_pipeline (a record; nobody fixes these lines)

- src/RimMandrake/rimflow/list_pipeline.py: the page's ACCEPTS and stage order omit the mod_work fact, which stage_of checks before stopped; reason() groups a mod_work wait as "waiting on a named event".
