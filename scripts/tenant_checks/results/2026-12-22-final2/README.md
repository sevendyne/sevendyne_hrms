# Final run after the follow-up fixes, 2026-12-22

Head tested: `9e78e61` (repo head when the run started). Synthetic data only. One fresh stack; both scripts run on the same database, in order: seed, `run_tenant_tests.py`, `run_fix_tests.py`.

## Result

- Startup: "No changes detected", then employee 0001–0005 and hrms 0001–0002 applied (`showmigrations-fresh-start.txt`).
- `run_fix_tests.py`: **36 of 36 passed** (`run_fix_tests-results.txt`). New this run: P12 (GET to the hide route refused with 405, nothing recorded), P12b (`edit_company?q=` renders), P12c/P12d (a non-UUID company id is a 404 on both company views), P12e (owner's payslip PDF renders for a company with no logo).
- `run_tenant_tests.py`: 20 result lines (`run_tenant_tests-results.txt`). It has no assertions; the expected outcomes are the same as the previous run. T7 now uses POST and the hide stays per company (`is_hide` False).

## Caveats

- No local Celery broker: the sign-up and company-create paths still return 500 after the user is saved (`ConnectionRefusedError` / `kombu.exceptions.OperationalError` in the logs). The broker path is not verified.
- The tests use Django's test client, which does not enforce CSRF, so the POST-only checks do not prove CSRF protection.
- The attendance register page is not covered: it fails with a TypeError on every request (the formset does not accept `current_company`), so the scoped lookup is not exercised.
- Only the two company views were changed for non-UUID ids. Other routes with the same `.*` pattern can still return 500 for a bad id.
