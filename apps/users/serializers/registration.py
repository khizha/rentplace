from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework import serializers

from apps.users.services.registration import register_user

User = get_user_model()


class UserRegistrationSerializer(serializers.ModelSerializer):
    """Handles validation of new users."""

    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    class Meta:
        model = User
        fields = (
            'username',
            'email',
            'password',
            'first_name',
            'last_name',
        )

    def validate_email(self, value):  # is called by DRF automatically when the serializer validates the entered email
        value = value.lower()

        if User.all_objects.filter(email=value).exists(): # look for the email in the soft-deleted ones also
            raise serializers.ValidationError(
                'A user with this email already exists.'
            )

        return value

    def validate(self, attrs):
        user = User(
            username=attrs.get('username', ''),
            email=attrs.get('email', ''),
            first_name=attrs.get('first_name', ''),
            last_name=attrs.get('last_name', ''),
        )

        try:
            validate_password(attrs['password'], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({
                'password': list(exc.messages)
            })

        return attrs

    def create(self, validated_data):
        return register_user(validated_data)