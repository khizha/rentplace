from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

from apps.users.errors.registration import EmailAlreadyExistsError

User = get_user_model()


def register_user(validated_data):
    try:
        with transaction.atomic():
            user = User.objects.create_user(**validated_data)

        return user

    except IntegrityError as exc:
        email = validated_data['email'].lower()

        if User.objects.filter(email=email).exists():
            raise EmailAlreadyExistsError(
                'A user with this email already exists.'
            ) from exc

        raise
