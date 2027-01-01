from django.db import migrations, models
from django.db.models import Count
from django.db.models.functions import Lower


def normalize_existing_usernames(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    alias = schema_editor.connection.alias

    collisions = (
        User.objects.using(alias)
        .annotate(normalized_username=Lower("username"))
        .values("normalized_username")
        .annotate(total=Count("id"))
        .filter(total__gt=1)
    )
    if collisions.exists():
        duplicates = [item["normalized_username"] for item in collisions[:20]]
        raise RuntimeError(
            "Case-insensitive duplicate usernames must be resolved before "
            f"applying this migration: {duplicates}"
        )

    for user in User.objects.using(alias).only("pk", "username").iterator():
        normalized = user.username.strip().lower()
        if normalized != user.username:
            User.objects.using(alias).filter(pk=user.pk).update(
                username=normalized
            )


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0003_user_token_version_trusteddevice"),
    ]

    operations = [
        migrations.RunPython(
            normalize_existing_usernames,
            migrations.RunPython.noop,
        ),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.UniqueConstraint(
                Lower("username"),
                name="accounts_user_username_ci_uniq",
            ),
        ),
    ]
