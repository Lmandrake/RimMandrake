Graphic.Draw(loc, rot, null) throws every frame, because it reads thing.def before it draws; a picture that no thing owns is drawn with Graphic.DrawFromDef(loc, rot, null). The throw is in MapComponentUpdate, so a headless game with the map as its current one shows it in the log with no picture needed.
item: RIMMANDRAKE_FIRST_GAMES_WITHOUT_A_PICTURE_STONEBELOW_AND
home: skills/rimworld-modding
