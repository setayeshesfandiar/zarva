
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('shops', '0002_shop_address_shop_default_karat_and_more'),
        ('accounts', '0002_user_device_token_user_role_user_shop_and_more'),
    ]

    operations = [
        migrations.DeleteModel(
            name='ShopMembership',
        ),
    ]
