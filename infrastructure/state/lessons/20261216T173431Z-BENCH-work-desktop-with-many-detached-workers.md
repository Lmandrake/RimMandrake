On the Work Desktop with many detached workers pushing at once, git@github.com port 22 resets (kex_exchange_identification: Connection reset by peer) on every retry, so macpublish.sh exits 2 and the commit stays local. Set GIT_SSH_COMMAND='ssh -o HostName=ssh.github.com -o Port=443' for the pull and the publish; it pushed on the first try (2026-12-16, waste worker w11).
home: NONE
