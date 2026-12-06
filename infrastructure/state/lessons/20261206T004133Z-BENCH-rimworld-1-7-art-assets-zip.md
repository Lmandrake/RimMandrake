RimWorld 1.7 art (Assets.zip, .dds.split entries) is the game's own BC7/BC1/BC4/BC5 block data with endpoint and index bytes stored apart; a raw DDS decode is noise. The fast route to such a format is the game's own code: decompile Waylith.dll with ilspycmd 9.1 (dotnet tool, DOTNET_ROLL_FORWARD=Major; 8.x crashes on .NET 9+ assemblies, 10.x needs a newer SDK) and port DdsFile.TryJoin. vanilla_art.py extract builds the cache every vanilla-art tool reads; rebuild it after each game update.
item: RIMMANDRAKE_DECODE_ONE_SEVEN_BASE_GAME_ART_ARCHIVE
home: skills/reading-rimworld-graphics
