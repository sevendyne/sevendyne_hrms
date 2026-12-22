"""List, and optionally delete, django_migrations rows for employee and hrms that have no
migration file on disk.

Dry run by default. Run it only on an EXISTING database, once you have read the STALE lines:

    python manage.py shell -c "exec(open('/app/scripts/ops/prune_unknown_migration_rows.py').read())"

To delete the listed rows, set PRUNE_CONFIRM=1 in the container environment before running.

Background: the unordered-choices bug made the entrypoint auto-generate employee migrations
0004-0008 on each start. Those rows stay in django_migrations after the files were replaced.
Django ignores applied rows with no file, so deleting them changes no table schema.
"""
import os

from django.db import connection
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.recorder import MigrationRecorder

APPS = ("employee", "hrms")
CONFIRM = os.environ.get("PRUNE_CONFIRM") == "1"

loader = MigrationLoader(connection, ignore_no_migrations=True)
on_disk = set(loader.disk_migrations.keys())
recorder = MigrationRecorder(connection)
recorded = recorder.applied_migrations()

stale = sorted(
    (app, name) for (app, name) in recorded
    if app in APPS and (app, name) not in on_disk
)
for app, name in stale:
    print(f"STALE | {app} | {name}")
print(f"STALE_COUNT | {len(stale)} | confirm={CONFIRM}")

if CONFIRM:
    for app, name in stale:
        recorder.migration_qs.filter(app=app, name=name).delete()
    print(f"DELETED | {len(stale)}")
