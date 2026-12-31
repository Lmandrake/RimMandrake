An ElementTree element with no children is falsy: `if el.find('comps/li[@Class=...]')` or a helper that returns the found element and is used as a truth value silently misses every childless element (a comp line with only a Class attribute). scale.py missed Flickable, Breakdownable and DeepDrill this way and counted too few acting things with no error. Test the find against None (`is not None`), never by truth.
item: RIMMANDRAKE_THE_PAGE_THAT_SHOWS_HIM_THE_SCALE_OF_THE
home: skills/confident-wrong-numbers
