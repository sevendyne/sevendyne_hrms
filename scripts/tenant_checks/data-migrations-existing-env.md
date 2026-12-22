# Data migrations on an existing database

Synthetic data only. Run locally on 2026-12-22.

## Setup

1. Unfixed baseline (`7c50d37`) on a fresh database: the entrypoint auto-generated employee migrations 0004-0008, because of the unordered choices. Two-tenant seed loaded.
2. `scripts/tenant_checks/existing_env_setup.py`: a pending sign-up (baseline sign-up grants `hrms_clients`), and beta's client hides `Synthetic Holiday` the old global way (`AdminHoliday.is_hide = True`).
3. `scripts/tenant_checks/existing_env_dump.py`: BEFORE state.
4. The web container was replaced by one built from `dc35ada`, keeping the same database volume. Startup ran `makemigrations` (No changes detected) and then `migrate`.
5. AFTER state.

## State before and after

```
BEFORE {"alpha_client": {"groups": ["hrms_clients"], "hrms_is_enabled": true}, "beta_client": {"groups": ["hrms_clients"], "hrms_is_enabled": true}, "holiday": {"is_deleted": false, "is_hide": true}, "holiday_visible_to_alpha": false, "holiday_visible_to_beta": false, "pending_legacy": {"groups": ["hrms_clients"], "hrms_is_enabled": false}}
AFTER {"alpha_client": {"groups": ["hrms_clients"], "hrms_is_enabled": true}, "beta_client": {"groups": ["hrms_clients"], "hrms_is_enabled": true}, "holiday": {"is_deleted": false, "is_hide": false}, "holiday_visible_to_alpha": true, "holiday_visible_to_beta": true, "pending_legacy": {"groups": [], "hrms_is_enabled": false}}
```

## What each migration did to each row

| Row | Before | After | Migration |
|---|---|---|---|
| `pending_legacy` (user; HrmsClient disabled) | group `hrms_clients`, not enabled | group removed; user and HrmsClient kept, still disabled | `hrms.0002_revoke_pending_client_group` |
| `alpha_client` (HrmsClient enabled) | group `hrms_clients`, enabled | unchanged | `hrms.0002` (skipped: enabled) |
| `beta_client` (HrmsClient enabled) | group `hrms_clients`, enabled | unchanged | `hrms.0002` (skipped: enabled) |
| `Synthetic Holiday` (AdminHoliday) | `is_hide = true`, hidden for every company | `is_hide = false`; visible to alpha and beta | `employee.0005_adminholidayhidden` (RunPython clears global flags) |
| `admin_holiday_hidden` table | absent | created, empty | `employee.0005` |

Only the rows above changed. No other rows in these tables.

**Decided: admin holidays are visible by default.** The old `is_hide` flag had no company, so the migration cannot tell which company hid a holiday. Keeping the holiday hidden for every company would hide it from companies that never chose to hide it, and a hidden holiday drops out of employees' lists. So `employee.0005` clears the old global flags. Every company sees every admin holiday until it hides one for itself through the per-company table. Every company the old global flag hid it from sees it again: in the test, alpha and beta both. Beta can hide it again through the per-company table. The migration makes no other visible change. The migration is not reversible: it does not restore the old global flags.


**Pending sign-up:** the user account is kept. It loses only the group, so it cannot reach HRMS pages. It still cannot log in (not enabled).

## showmigrations on the existing database

```
employee
 [X] 0001_initial
 [X] 0002_initial
 [X] 0003_alter_attendanceregister_status_and_more
 [X] 0004_alter_attendanceregister_status
 [X] 0005_adminholidayhidden
hrms
 [X] 0001_initial
 [X] 0002_revoke_pending_client_group
```

Baseline-generated migration rows 0005-0008 (`employee`, names like `0005_alter_attendanceregister_status_and_more`) were recorded as applied on this database, but they are not on disk after the switch. Django ignores applied rows with no file, and `makemigrations --check` reports no changes.
