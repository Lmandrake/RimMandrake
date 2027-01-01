The Monolith norm-* loop.sh now reads each session's last 4 KB for is_error plus 429/rate limit/budget exceeded, waits 30 min after a refusal and stops after 12 in a row; tested on a refused job-6 session (seen refused) and the DONE sessions of jobs 6 and 7 (seen good). A plain grep for 429 is not enough: a good long session also logs 429 api_retry lines near its end.
home: efficient-subagents
