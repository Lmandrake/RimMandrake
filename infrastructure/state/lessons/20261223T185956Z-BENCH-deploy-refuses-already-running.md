When WSL loses the stop call of a deploy script, the start answers 'already running' with exit 0, the old game keeps the old DLL, and every live check then tests the old build: a deploy script must refuse on 'already running' (HanSolo's run_tools/deploy.sh does since 2026-12-23; each builder run holds its own copy and may lack it).
home: rimworld-deploy
