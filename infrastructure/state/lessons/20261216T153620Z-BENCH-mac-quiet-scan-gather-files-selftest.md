On the Mac, quiet_scan.gather_files and selftest_quiet_scan raise Blind on holds unless RM_CONTROL_DB points at a restored control store (control_settings.restore); selftest_work_desktop_door fails 3 quiet-files cases on the Mac because pipeline_pause reads under /mnt (read-only on macOS) - an environment cause, not the code.
home: NONE
