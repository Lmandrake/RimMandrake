A fake modcheck session that answers a jawa/mod_settings_field get with a bare {success: True} says 'empty string setting', so the chain exit writes '' over the fake's booleans and the cases go red; answer the get with the real value, or success False to leave the field as set.
item: SELFTEST_FIX_EXTENSIONS_TQTM
home: NONE
