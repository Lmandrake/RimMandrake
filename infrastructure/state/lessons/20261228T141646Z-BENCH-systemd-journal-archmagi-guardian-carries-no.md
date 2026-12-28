The systemd journal on Archmagi and Guardian carries no IO_METRIC_READ_BYTES or IO_METRIC_WRITE_BYTES for our user units, because IO accounting is off. A sum over the missing fields reads 0: report disk use of a unit as unmeasured, never as zero. CPU_USAGE_NSEC is there. Guardian's journal of 2026-12-28 reached back only 0.36 day, so a 7 day question there also reads short.
item: RIMMANDRAKE_RUN_WEEKLY_CRYSTALLIZE_2026W53
home: src/RimMandrake/Utils/crystallize_weekly_brief.md
