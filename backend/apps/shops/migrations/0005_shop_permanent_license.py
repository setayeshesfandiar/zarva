from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('shops', '0004_shop_default_tax_percent_alter_shop_default_karat'),
    ]

    operations = [
        migrations.AddField(
            model_name='shop',
            name='license_status',
            field=models.CharField(
                choices=[
                    ('PENDING', 'در انتظار تأیید'),
                    ('ACTIVE', 'فعال'),
                    ('REJECTED', 'رد شده'),
                    ('SUSPENDED', 'مسدود'),
                ],
                db_index=True,
                default='ACTIVE',
                max_length=12,
            ),
        ),
        migrations.AddField(
            model_name='shop',
            name='license_approved_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='shop',
            name='license_approved_by',
            field=models.CharField(blank=True, default='', max_length=150),
        ),
        migrations.AddField(
            model_name='shop',
            name='license_admin_note',
            field=models.TextField(blank=True, default=''),
        ),
    ]
