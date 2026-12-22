import django.db.models.deletion
from django.db import migrations, models


def clear_global_hide_flags(apps, schema_editor):
    # The old flag was global: one client hiding a holiday hid it for every company.
    # Clear it so holidays are visible again; per-company hiding now lives in AdminHolidayHidden.
    AdminHoliday = apps.get_model('employee', 'AdminHoliday')
    AdminHoliday.objects.filter(is_hide=True).update(is_hide=False)


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0001_initial'),
        ('employee', '0003_alter_attendanceregister_status_and_more'),
    ]

    operations = [
        migrations.CreateModel(
            name='AdminHolidayHidden',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('admin_holiday', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='employee.adminholiday')),
                ('company', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='main.company')),
            ],
            options={
                'db_table': 'admin_holiday_hidden',
                'unique_together': {('company', 'admin_holiday')},
            },
        ),
        migrations.RunPython(clear_global_hide_flags, migrations.RunPython.noop),
    ]
