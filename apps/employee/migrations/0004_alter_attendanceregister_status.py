from django.db import migrations, models


class Migration(migrations.Migration):
    # Aligns the status choices order with the model. Database-neutral: the choice values are
    # unchanged. This keeps the history linear with environments that hold the auto-generated file
    # of the same name.

    dependencies = [
        ("employee", "0003_alter_attendanceregister_status_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="attendanceregister",
            name="status",
            field=models.CharField(
                choices=[
                    ("absent", "Absent"),
                    ("present", "Present"),
                    ("half-day", "Half"),
                ],
                default="absent",
                max_length=15,
            ),
        ),
    ]
