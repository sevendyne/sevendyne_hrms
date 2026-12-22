from django.db import migrations


def revoke_pending_clients(apps, schema_editor):
    # Before the sign-up fix, every sign-up was added to hrms_clients. Remove the group from accounts
    # whose HRMS client record is still disabled. Enabled clients keep the group.
    Group = apps.get_model('auth', 'Group')
    HrmsClient = apps.get_model('hrms', 'HrmsClient')
    User = apps.get_model('auth', 'User')
    try:
        group = Group.objects.get(name='hrms_clients')
    except Group.DoesNotExist:
        return
    enabled_ids = HrmsClient.objects.filter(is_enabled=True).values_list('user_id', flat=True)
    pending_ids = HrmsClient.objects.filter(is_enabled=False).exclude(user_id__in=enabled_ids).values_list('user_id', flat=True)
    User.groups.through.objects.filter(group_id=group.id, user_id__in=list(pending_ids)).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('hrms', '0001_initial'),
        ('auth', '__first__'),
    ]

    operations = [
        migrations.RunPython(revoke_pending_clients, migrations.RunPython.noop),
    ]
