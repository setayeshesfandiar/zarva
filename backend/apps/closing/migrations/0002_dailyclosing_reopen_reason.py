from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('closing', '0001_initial')]

    operations = [
        migrations.AddField(
            model_name='dailyclosing',
            name='reopen_reason',
            field=models.TextField(blank=True, default=''),
        ),
    ]
