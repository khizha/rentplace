from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError, transaction

from apps.users.errors.registration import EmailAlreadyExistsError

User = get_user_model()


def register_user(validated_data):
    try:
        with transaction.atomic():
            user = User.objects.create_user(**validated_data)

            tenant_group, _ = Group.objects.get_or_create(
                name='Tenant'
            )
            user.groups.add(tenant_group)

        return user

    except IntegrityError as exc:
        email = validated_data['email'].lower()

        if User.all_objects.filter(email=email).exists(): # look for the email in the soft-deleted ones also
            raise EmailAlreadyExistsError(
                'A user with this email already exists.'
            ) from exc

        raise
