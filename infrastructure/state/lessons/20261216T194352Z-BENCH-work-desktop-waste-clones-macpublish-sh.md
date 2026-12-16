On the Work Desktop waste clones, macpublish.sh printed 'REFUSED: HEAD moved ... Not landing <sha>' with rc=2, and that sha was on origin/main after the next fetch (w5, waste read 292, d6db4236727b). Before you retry a refused publish, run git fetch and look for your subject in git log origin/main; a blind retry can land twice or misreport BLOCKED.
home: NONE
