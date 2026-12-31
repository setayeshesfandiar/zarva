import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('payments', '0004_payment_payment_method'),
        ('shops', '0005_shop_permanent_license'),
        ('parties', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='BankCard',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('bank_name', models.CharField(max_length=80)),
                ('cardholder_name', models.CharField(max_length=150)),
                ('card_number', models.CharField(max_length=19)),
                ('is_default', models.BooleanField(default=False)),
                ('is_active', models.BooleanField(default=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('created_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='created_bank_cards', to=settings.AUTH_USER_MODEL)),
                ('shop', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='bank_cards', to='shops.shop')),
            ],
            options={'ordering': ['-is_default', 'bank_name', 'id']},
        ),
        migrations.AddIndex(
            model_name='bankcard',
            index=models.Index(fields=['shop', 'is_active'], name='payments_ba_shop_id_9dce6b_idx'),
        ),
        migrations.AddField(
            model_name='payment',
            name='bank_card',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='payments', to='payments.bankcard'),
        ),
        migrations.CreateModel(
            name='DepositSubmission',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('amount', models.DecimalField(decimal_places=2, max_digits=18)),
                ('tracking_code', models.CharField(blank=True, default='', max_length=100)),
                ('notes', models.TextField(blank=True, default='')),
                ('receipt_image', models.ImageField(blank=True, null=True, upload_to='payment_receipts/%Y/%m/')),
                ('status', models.CharField(choices=[('PENDING', 'در انتظار تأیید'), ('APPROVED', 'تأیید شده'), ('REJECTED', 'رد شده')], default='PENDING', max_length=10)),
                ('reviewed_at', models.DateTimeField(blank=True, null=True)),
                ('rejection_reason', models.CharField(blank=True, default='', max_length=255)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('bank_card', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='deposit_submissions', to='payments.bankcard')),
                ('party', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='deposit_submissions', to='parties.party')),
                ('payment', models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='deposit_submission', to='payments.payment')),
                ('reviewed_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='reviewed_deposits', to=settings.AUTH_USER_MODEL)),
                ('shop', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='deposit_submissions', to='shops.shop')),
                ('submitted_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='submitted_deposits', to=settings.AUTH_USER_MODEL)),
            ],
            options={'ordering': ['-created_at']},
        ),
        migrations.AddIndex(
            model_name='depositsubmission',
            index=models.Index(fields=['shop', 'status', 'created_at'], name='payments_de_shop_id_bf53c2_idx'),
        ),
    ]
