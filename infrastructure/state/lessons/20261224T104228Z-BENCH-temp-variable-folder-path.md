A run folder script that uses ${TEMP:-20} as degrees gets a folder path, because the shell on Guardian exports TEMP. The map then fails to generate or gets a wrong climate. Set TEMP to the number you want, or unset it, before such a script; name the variable MAP_TEMP_C in a new script.
item: NONE
home: skills/rimworld-modding
