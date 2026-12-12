# PASS-59-169 self-updater — cold-eyes loop log

## Cold-eyes loop log

| Loop | Date | Lanes | Q1 | Q2 | Q3 | Q4 | Outcome |
|------|------|-------|----|----|----|----|---------|
| impl | 2026-11-20 | 0 (amendment; no reviewer dispatched) | - | - | - | - | PASS-59-280: step 3 passes `system_ok=True` to `pip_install` where it takes it, so an install already in a protected system Python keeps updating there; new installs on such a system go into RetroDB's own `.venv`. Test in tests/test_pass59_280_installer.py. |
| impl | 2026-12-12 | 0 (amendment; no reviewer dispatched) | - | - | - | - | PASS-59-536: a CPU-only standalone (a `CPU-BUILD` file beside the executable) tries the CPU asset first. Test in tests/test_pass59_batch28_install_update.py, seen red then green. |
