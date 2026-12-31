A picture call through the Codex door that ends in about 10 seconds with a TRANSPORT outcome and the words 'model is not supported' means that the provider retired the default image model of the door, not that the network failed. The default stands in ~/dev/Dispatch providers/chatgpt/bin/gpt_door.py; GPT_DOOR_IMAGE_MODEL overrides it for one call. Read the log of the call before a second try.

Seen again on 2026-12-31: the door's default picture model gpt-5.6-sol was refused on 7 of 7 jobs, twice; with GPT_DOOR_IMAGE_MODEL=gpt-6.1-sol in the environment 6 of 6 pictures were drawn.
item: NONE
home: NONE
