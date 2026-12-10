A ticket that the tip check reopens keeps its prose in infrastructure/state/items/closed/. Any reader that opens only items/<ID>.md sees no prose for it, and a hold or pipe off keyed on the prose's mod paths misses it (the Workshop dispatcher launched RIMMANDRAKE_BUILD_COLDSTORAGE_SCENES_ON_THE_LIBRARY under pipe off ColdStorage on 2026-12-10). Resolve prose with model.item_path or a closed/ fallback, never items/<ID>.md alone.
item: RIMMANDRAKE_BUILD_COLDSTORAGE_SCENES_ON_THE_LIBRARY
home: src/RimMandrake/rimflow/model.py
