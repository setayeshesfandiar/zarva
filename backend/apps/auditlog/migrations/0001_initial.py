import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        ('accounts', '0003_user_token_version_trusteddevice'),
        ('shops', '0004_shop_default_tax_percent_alter_shop_default_karat'),
    ]
    operations = [
        migrations.CreateModel(
            name='AuditLog',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('action', models.CharField(choices=[('CREATE', 'Create'), ('UPDATE', 'Update'), ('DELETE', 'Delete')], max_length=10)),
                ('entity_type', models.CharField(max_length=80)),
                ('entity_id', models.CharField(max_length=80)),
                ('changes', models.JSONField(blank=True, default=dict)),
                ('request_method', models.CharField(blank=True, default='', max_length=10)),
                ('request_path', models.CharField(blank=True, default='', max_length=500)),
                ('ip_address', models.GenericIPAddressField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('actor', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='audit_logs', to=settings.AUTH_USER_MODEL)),
                ('shop', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='audit_logs', to='shops.shop')),
            ],
            options={'ordering': ['-created_at', '-id']},
        ),
        migrations.AddIndex(model_name='auditlog', index=models.Index(fields=['shop', 'created_at'], name='auditlog_shop_created_idx')),
        migrations.AddIndex(model_name='auditlog', index=models.Index(fields=['shop', 'entity_type', 'entity_id'], name='auditlog_shop_entity_idx')),
        migrations.AddIndex(model_name='auditlog', index=models.Index(fields=['shop', 'action'], name='auditlog_shop_action_idx')),
    ]
