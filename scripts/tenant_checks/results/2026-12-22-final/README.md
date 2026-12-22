# Final clean run, 2026-12-22

Head: the commit that contains this file (after `2afd028`). Synthetic data only.

## What was run, in order, on one fresh stack

1. Stack from a clean export of the head. The entrypoint's `makemigrations` reported **No changes detected**, then applied employee 0001-0005 and hrms 0001-0002.
2. `showmigrations` (saved as `showmigrations-fresh-start.txt`).
3. `seed_two_tenants.py`: seeded.
4. `run_tenant_tests.py`: 20 result lines (`run_tenant_tests-results.txt`). It has no assertions, so the expected outcome is judged below.
5. `run_fix_tests.py`: **31 of 31 passed** (`run_fix_tests-results.txt`). It runs on the same database as step 4.

The stack was then stopped and its volume removed.

## run_tenant_tests.py: expected against observed

| Check | Expected | Observed |
|---|---|---|
| T0-T3 salary reads and print, anonymous, outsider, other company | denied | 302, 302, 404, 302 |
| T4-T6 company edit, rename, delete of an employee of the other company | denied, unchanged | 404 each; alpha's name and employee unchanged |
| T7 other company hides the holiday | only for that company; shared flag unchanged | 200; `is_hide` False |
| T8 anonymous sign-up | no `hrms_clients` group | user created, no group. **500: missing Celery broker after save** |
| T9 outsider sign-up with an existing username | no group | 200, no group |
| T10-T11b outsider, create_company | denied; no access row before create | 302s; 0 access rows |
| T12 company view (owner allowed; other company and anonymous denied) | 404, 302, 200 | 404, 302, 200 |
| T13 payslip PDF (owner allowed; other employee, anonymous, other company denied) | 200 application/pdf, 404, 302, 302 | 200 `application/pdf`, 404, 302, 302 |

## Caveats

- No Celery broker runs locally. Sign-up and company creation return 500 after saving, from `ConnectionRefusedError` and `kombu.exceptions.OperationalError` (the two tracebacks in the full log). The user is saved before the broker call; the broker itself is not verified.
- The company logo is synthetic. The payslip PDF views read `company.logo.url` and raise `ValueError` without a logo. That is a pre-existing bug in the unfixed views and is not changed here.
- The full logs are local to this machine (`D:/FRU/sevendyne-run-logs/final/`); only the filtered outputs are in the repo.
