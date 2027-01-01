from django.db import migrations, models
from django.db.models import Count


def ensure_no_duplicate_shop_cards(apps, schema_editor):
    BankCard = apps.get_model("payments", "BankCard")
    alias = schema_editor.connection.alias
    duplicates = (
        BankCard.objects.using(alias)
        .values("shop_id", "card_number")
        .annotate(total=Count("id"))
        .filter(total__gt=1)
    )
    if duplicates.exists():
        raise RuntimeError(
            "Duplicate bank card numbers exist within a shop. Resolve them "
            "before applying the unique-card migration."
        )


class Migration(migrations.Migration):
    dependencies = [
        ("payments", "0005_bank_cards_and_deposit_approval"),
    ]

    operations = [
        migrations.RunPython(
            ensure_no_duplicate_shop_cards,
            migrations.RunPython.noop,
        ),
        migrations.AddConstraint(
            model_name="bankcard",
            constraint=models.UniqueConstraint(
                fields=("shop", "card_number"),
                name="pay_bank_shop_card_uniq",
            ),
        ),
    ]
