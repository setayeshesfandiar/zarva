import uuid

from django.db import migrations


def populate_product_identifiers(apps, schema_editor):
    InventoryItem = apps.get_model('inventory', 'InventoryItem')
    for item in InventoryItem.objects.filter(product_code__isnull=True).iterator():
        item.product_code = f'ZR-{item.pk:04d}'
        if not item.qr_code_id:
            item.qr_code_id = f'QR-{uuid.uuid4().hex.upper()}'
        item.save(update_fields=['product_code', 'qr_code_id'])


class Migration(migrations.Migration):
    dependencies = [
        ('inventory', '0003_inventoryitem_category_choices'),
    ]
    operations = [
        migrations.RunPython(populate_product_identifiers, migrations.RunPython.noop),
    ]
