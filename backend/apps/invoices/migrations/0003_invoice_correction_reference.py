from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('invoices', '0002_invoiceitem_category_choices'),
    ]
    operations = [
        migrations.AddField(
            model_name='invoice',
            name='corrects_invoice',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='correction_invoices', to='invoices.invoice'),
        ),
        migrations.AddField(
            model_name='invoice',
            name='correction_reason',
            field=models.TextField(blank=True, default=''),
        ),
    ]
