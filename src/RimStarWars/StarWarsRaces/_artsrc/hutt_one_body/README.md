# The sculpt of the Hutt

The Hutt is a solid made in numbers, not a painting: a distance field (`hutt_sdf.py`) becomes a mesh with folds and colours (`hutt_mesh.py`), Blender's
Cycles draws it from the three sides of the game (`hutt_render.py`), and two scripts put the pictures and their numbers into the mods. So every state has the
same body, and a moving mouth or lid lies to the pixel on the face at rest. The image service had refused the orders for a Hutt, so no picture here comes from one.

Run it in a folder of its own under the agent storage root (never here: it writes `m/`, `f/` and some gigabytes), with a Python that has numpy, scipy, scikit-image,
opencv and `bpy`. Copy these files there, then:

    mkdir -p m f
    python full.py mesh                 # every pose as a mesh (one pose: full.py mesh rest); one job at a time, each needs about 4 GB
    python full.py jobs                 # writes jf.json
    python hutt_render.py jf.json       # the renders, f/<pose>_<side>.png
    python install.py <StarWarsRaces> [<Faces>]   # the pictures of the game, numbers.json, and for Faces the moving parts and parts.json
    python defs.py <StarWarsRaces>      # the numbers into the head types, the gene text, the patch on the render tree
    python icons.py <StarWarsRaces>     # the signs of the people and of its body gene
    python to_ledger.py                 # in the clone: the art ledger learns the new pictures
    python facerec.py <Faces>           # the record of the living face
    python judge_sheet.py sheet.png rest,sleep,dead     # a sheet for a judge, in three skin colours

- A pose is a row in `full.py` (BODY, MOUTH, BROW, LID, EYE); the shape of the body is in `field()` of `hutt_sdf.py`.
- The cameras stand in `VIEW` of `hutt_render.py` and again in `install.py`: change both or the click area and the eyes go wrong.
- The texture is nearly grey in two tones, because the game multiplies it by the colour of the skin. The eyes are a picture of their own, in their own colour.
