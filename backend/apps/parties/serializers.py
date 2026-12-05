from rest_framework import serializers

from .models import Party


class PartySerializer(serializers.ModelSerializer):

    roles = serializers.ListField(
        child=serializers.ChoiceField(
            choices=Party.Role.choices
        ),
        allow_empty=False
    )

    class Meta:
        model = Party

        fields = [
            'id',
            'full_name',
            'phone',
            'national_id',
            'roles',
            'notes',
            'is_active',
            'created_at',
            'updated_at',
        ]

        read_only_fields = [
            'id',
            'is_active',
            'created_at',
            'updated_at',
        ]

    def validate_full_name(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                'نام شخص الزامی است.'
            )

        return value

    def validate_roles(self, value):
        if not value:
            raise serializers.ValidationError(
                'حداقل یک نقش باید انتخاب شود.'
            )

        if len(value) != len(set(value)):
            raise serializers.ValidationError(
                'نقش تکراری مجاز نیست.'
            )

        return value

    def validate_phone(self, value):
        if value:
            return value.strip()

        return None

    def validate_national_id(self, value):
        if value:
            return value.strip()

        return None