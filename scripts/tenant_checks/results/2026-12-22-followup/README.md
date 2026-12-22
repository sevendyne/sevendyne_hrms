# Follow-up: take-attendance fix and offer-delete scope (2026-12-22)

Branch: `fix/tenant-isolation-sevendyne-2`, cut from `fix/tenant-isolation-sevendyne` at `428d741`.
Fix commit: `02c04a7` (local only). Not pushed, not merged, nothing deployed. Synthetic data only.

## How it was run

- Local Docker stack, Sevendyne project only: the `db` service (Postgres 15) and the `web` image.
- Tests ran with `--entrypoint ""`, so the image's entrypoint did not run `makemigrations`, `migrate` or `seed_demo_data` against the repo mount.
- Command: `docker compose run --rm --entrypoint "" web python manage.py test apps.employee.tests apps.job.tests --noinput`
- Django's test client (CSRF is not enforced there, except in the one test that sets `enforce_csrf_checks=True`).

## Results by route

| Route | Case | Result |
|---|---|---|
| `employee:create_attendance_register` GET | page renders; lists only the current company's employee | PASS |
| `employee:edit_attendance_register` GET | page renders; lists only the current company's employee | PASS |
| `employee:create_attendance_register` POST | own-company employee is recorded | PASS |
| `employee:create_attendance_register` POST | other company's employee is refused, no row written | PASS |
| `employee:create_attendance_register` POST | malformed employee pk is refused, no 500 | PASS |
| `employee:edit_attendance_register` POST | other company's employee is refused, no row written | PASS |
| `employee:export_attendance_register_csv` GET | existing test, unchanged | PASS |
| `job:delete_candidate_job` POST | other company's client gets 404, offer unchanged | PASS |
| `job:delete_candidate_job` POST | owner company soft-deletes the offer, suffix uses pk | PASS |
| `job:delete_candidate_job` GET | refused with 405, offer unchanged | PASS |
| `job:delete_candidate_job` POST | user without `hrms_clients` is redirected, offer unchanged | PASS |
| `job:delete_candidate_job` POST | no CSRF token gives 403, offer unchanged | PASS |

Totals: 12 tests, 12 passed, 0 failed (7 in `apps.employee.tests`, 5 in `apps.job.tests`).

The cross-company tests were not run against the pre-fix commit. By reading the code, the pre-fix routes raise `TypeError` (attendance formset) and `AttributeError` (`instance.auto_id` on `CandidateJob`) before any scope check, so those tests would error there rather than assert.

## Not covered yet

- **Candidate-level routes** (candidate detail, edit, delete; `create_candidate_job` looks up `Candidate` with no company filter). `Candidate` has no `company` field. Open decision, not decided here: do candidate records count as company data?
- **`sevendyne_admin` routes**: `candidate_jobs` (list), `candidate_job` (detail) and `edit_candidate_job` filter by nothing but the pk. They are gated by the `sevendyne_admin` group, not by company. Open decision: is cross-company visibility intended for platform staff? Not changed.
- **`job:job_view` and `job:create_job_applicant`**: the `Job` lookup has no company filter. These may be a public portal by design. Not checked, not changed.
- **Login gate** (`HrmsClient.is_enabled`): not tested.
- **Other apps** (client, asset, payroll, hrms, main): not tested for two-company access or for no-access users.
- **CSRF**: tested on one route only. `CsrfViewMiddleware` is enabled, and there is no `csrf_exempt` under `apps/`, `config/` or `sevendyne_hrms/`.
- **Legacy scripts** `run_fix_tests.py` and `run_tenant_tests.py` were not re-run; they need the seeded two-tenant database. `run_tenant_tests.py` still has no assertions. Not changed.
- **Attendance POST with an invalid formset** returns `status: false` with an empty message, because only the date form's errors are reported. Not changed.
- **Attendance `is_attended`** is stored from a free-text field. An empty value may raise on save. Not tested.

## Decisions made in this fix (please confirm)

- Soft-delete suffix for offers now uses the row `pk`, because `CandidateJob` has no `auto_id`.
- `delete_candidate_job` is POST-only. Its only caller, `templates/sevendyne_admin/candidate/candidate-jobs.html`, already sends POST.
- Employee validation on attendance POSTs excludes deleted employees (`is_deleted=False`), matching the page list. Before, the create POST accepted a deleted employee's pk.
- Reading the decorators, `delete_candidate_job` needs `hrms_clients` plus a company, but the admin list that calls it is gated by `sevendyne_admin`. A platform admin outside a client company would be redirected. Not verified in the browser.
