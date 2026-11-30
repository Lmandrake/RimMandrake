# Pipeline settings fixtures

These files supply the pipeline tests with fixed inputs. Tests that read a file use a path in this tree. Existing
pipeline readers use this tree for their default path in a test process. Tests that need a different value pass a
fixture path or write their own file in a temporary directory.

Change the fixtures when a case or its input schema changes. Steering edits belong to the fleet settings files.
