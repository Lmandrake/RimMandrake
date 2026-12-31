A Steve game window can be made 3032x1840 (the user's window size) although the desktop of Guardian is smaller: call SetWindowPos with the flags 0x0400|0x10|0x4|0x2 (SWP_NOSENDCHANGING among them); without SWP_NOSENDCHANGING Windows cuts the window to the desktop and every picture is smaller than the user's view.
item: NONE
home: skills/using-stevedesktop
