# Pick images

Code: `src/RimMandrake/Utils/art/pick_image.py`

The builder reads a question, its picture references and the labels for each decision. It writes one or more PNGs.
A missing picture or an unoffered option is an input error.

## Promises

- **a keep-only decision can show the current picture.** A row can opt in to showing current pictures when it has no
  new option.
- **the pick picture shows the supplied scale notes.** Notes are display text and come from the caller. The caller
  supplies pictures that already share the intended scale.
