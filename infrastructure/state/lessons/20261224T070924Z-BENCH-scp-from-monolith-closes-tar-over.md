scp from Monolith (the Mac) to Guardian ends with 'Connection closed' for every folder while ssh to the same host works. Copy a folder with a tar over ssh instead: ssh monolith 'cd <parent> && COPYFILE_DISABLE=1 tar --no-xattrs -cf - <folder>' | tar xf - -C <target>. COPYFILE_DISABLE and --no-xattrs keep the Mac's ._ files out.
item: NONE
home: skills/clone-landing-commits
