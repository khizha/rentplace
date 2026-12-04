from django.contrib.auth.models import AbstractUser, UserManager as DjangoUserManager
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.base.models import SoftDeleteModel, SoftDeleteQuerySet, TimeStampModel


class UserQuerySet(SoftDeleteQuerySet):
    """
        Custom QuerySet for the User model with soft deletion support.

        When users are deleted in bulk, sets the deletion timestamp
        in deleted_at and deactivates them by setting is_active to False.
    """
    def delete(self):
        return self.update(
            deleted_at=timezone.now(),
            is_active=False,
        )


class UserManager(DjangoUserManager.from_queryset(UserQuerySet)):
    """
        Manager for retrieving non-deleted users.

        Inherits the standard DjangoUserManager methods and uses
        UserQuerySet. Excludes soft-deleted users from query results.
    """
    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True)


class UserAllManager(DjangoUserManager.from_queryset(UserQuerySet)):
    """
    Manager for retrieving all users, including soft-deleted ones.

    Unlike UserManager, does not exclude soft-deleted users.
    Preserves the standard DjangoUserManager methods.
    """
    pass


class User(AbstractUser, TimeStampModel, SoftDeleteModel):
    """
    Custom user model for the application.

    Extends Django's AbstractUser with timestamp fields
    and soft deletion support.

    Uses email as the primary authentication field.
    Provides separate managers for retrieving non-deleted
    users and all users.
    """
    objects = UserManager()
    all_objects = UserAllManager()

    email = models.EmailField(
        verbose_name=_('Email address'),
        unique=True,
    )

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    class Meta(AbstractUser.Meta):
        db_table = 'users'
        verbose_name = _('User')
        verbose_name_plural = _('Users')

        constraints = [
            models.UniqueConstraint(
                Lower('email'),
                name='email_unique_lowercase',
            ),
        ]

    def save(self, *args, **kwargs):
        self.email = self.email.lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.email

    def has_role(self, role):
        return self.groups.filter(name=role).exists()

    def delete(self):
        if self.is_deleted:
            return

        self.deleted_at = timezone.now()
        self.is_active = False
        self.save(update_fields=['deleted_at', 'is_active'])

    def restore(self):
        if not self.is_deleted:
            return

        self.deleted_at = None
        self.save(update_fields=['deleted_at'])