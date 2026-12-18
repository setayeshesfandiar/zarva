from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('invoices', '0001_initial'),
    ]
    operations = [
        migrations.AlterField(
            model_name='invoiceitem',
            name='category',
            field=models.CharField(
                choices=[
                    ('NEW_GOLD', 'New Gold'),
                    ('USED_GOLD', 'Used Gold'),
                    ('BROKEN_GOLD', 'Broken Gold'),
                    ('BULLION', 'Bullion'),
                    ('MELTED_GOLD', 'Melted Gold'),
                    ('COIN', 'Coin'),
                    ('OTHER', 'Other'),
                ],
                default='NEW_GOLD',
                max_length=30,
            ),
        ),
    ]
