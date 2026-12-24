A transparent mesh that a mod draws over pawns (Graphics.DrawMesh with ShaderDatabase.Transparent, even at MoteOverhead altitude) still shows the sun shadows of the pawns under it as dark splinters, because the shadow material renders later than the Transparent queue. Give the mod's material a render queue one above MatBases.SunShadowFade.renderQueue (the renderQueue argument of MaterialPool.MatFrom). Seen and fixed live on 1.7, GelatinousSlime HerdBody.cs, 2026-12-23.
item: NONE
home: rimworld-modding
