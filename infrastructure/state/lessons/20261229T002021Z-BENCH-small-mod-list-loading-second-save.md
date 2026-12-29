On a small mod list, loading a second save over the loaded world save of Ash'karr is refused, because Game.Dispose throws a null reference: first call jawa's ClearAllMapsAndWorld route and then go to the main menu (Game.to_menu in src/RimMandrake/Utils/maptable/game.py does both, and the next load works).
home: skills/rimbridge
