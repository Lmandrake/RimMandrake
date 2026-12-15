# Polish: the Temporary Stop, the standing hold and the count of mods at once

- `src/RimMandrake/rimflow/control.py:4172`: `show` formats each mod's state column with `state[:44]`, which cuts `WAITING (place 1 in line; the count of mods at once is N)` mid-phrase to `WAITING (place 1 in line; the count of mods ` (risk: the count `N` and closing parenthesis are dropped from the mod table row of `./pipe show`; widen the column or shorten `temporary_stop.count_label`).
