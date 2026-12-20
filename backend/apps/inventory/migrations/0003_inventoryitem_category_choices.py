from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('inventory', '0002_inventoryitem_product_code'),
    ]
    operations = [
        migrations.AlterField(
            model_name='inventoryitem',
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
