from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower
from django.utils.translation import gettext_lazy as _

from apps.base.models import SoftDeleteModel, TimeStampModel


class User(AbstractUser, TimeStampModel, SoftDeleteModel):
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