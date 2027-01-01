from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction

from rest_framework import serializers

from apps.shops.models import Shop


User = get_user_model()


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()

    def validate_username(self, value):
        return value.strip().lower()
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )
    device_id = serializers.CharField(
        max_length=128,
        required=False,
    )
    device_name = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=True,
    )


class RefreshTokenSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )
    password_confirm = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )
    full_name = serializers.CharField(max_length=150)
    shop_name = serializers.CharField(max_length=150)
    phone = serializers.CharField(
        max_length=20,
        required=False,
        allow_blank=True,
        allow_null=True,
    )
    address = serializers.CharField(
        required=False,
        allow_blank=True,
    )

    def validate_username(self, value):
        normalized = value.strip().lower()
        if User.objects.filter(username__iexact=normalized).exists():
            raise serializers.ValidationError(
                'این نام کاربری قبلاً ثبت شده است.'
            )
        return normalized

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({
                'password_confirm': 'تکرار رمز عبور مطابقت ندارد.'
            })

        candidate_user = User(
            username=attrs['username'],
            full_name=attrs['full_name'],
        )

        try:
            validate_password(attrs['password'], user=candidate_user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({
                'password': list(exc.messages)
            })

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        validated_data.pop('password_confirm')

        password = validated_data.pop('password')
        username = validated_data.pop('username')
        full_name = validated_data.pop('full_name')
        shop_name = validated_data.pop('shop_name')

        phone = validated_data.pop('phone', None)
        address = validated_data.pop('address', '')

        shop = Shop.objects.create(
            name=shop_name,
            owner_name=full_name,
            phone=phone,
            address=address,
            license_status=Shop.LicenseStatus.PENDING,
        )

        user = User.objects.create_user(
            username=username,
            password=password,
            full_name=full_name,
            shop=shop,
            role='OWNER',
        )

        return user


class StaffCreateSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )
    password_confirm = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )
    full_name = serializers.CharField(max_length=150)

    def validate_username(self, value):
        normalized = value.strip().lower()
        if User.objects.filter(username__iexact=normalized).exists():
            raise serializers.ValidationError(
                'این نام کاربری قبلاً ثبت شده است.'
            )
        return normalized

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({
                'password_confirm': 'تکرار رمز عبور مطابقت ندارد.'
            })

        candidate_user = User(
            username=attrs['username'],
            full_name=attrs['full_name'],
        )
        try:
            validate_password(attrs['password'], user=candidate_user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({
                'password': list(exc.messages)
            })
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        validated_data.pop('password_confirm')
        password = validated_data.pop('password')
        return User.objects.create_user(
            username=validated_data['username'],
            password=password,
            full_name=validated_data['full_name'],
            shop=self.context['shop'],
            role='STAFF',
        )
