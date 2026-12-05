# Polish: tests name their part

- `src/RimMandrake/Ignition/make_test_table.py`: call `tests_name_their_part.refuse_rows` before its write, as the
  GimmeSomeSlack generator does, when Ignition next changes (the guard's run changed no Ignition file: visit 2 was live).
  `./publish` guards what it writes meanwhile.
