from django.db import models
from apps.listings.models.listing import Listing
from django.utils.translation import gettext_lazy as _


class Features(models.Model):
    listing = models.OneToOneField(
        Listing,
        verbose_name=_('Listing'),
        on_delete=models.CASCADE,
        related_name='features',
    )

    pets_allowed = models.BooleanField(
        verbose_name=_('Pets allowed'),
        default=False,
    )
    smoking_allowed = models.BooleanField(
        verbose_name=_('Smoking allowed'),
        default=False,
    )
    self_check_in = models.BooleanField(
        verbose_name=_('Self check-in'),
        default=False,
    )
    wifi = models.BooleanField(
        verbose_name=_('Wi-Fi'),
        default=False,
    )
    kitchen = models.BooleanField(
        verbose_name=_('Kitchen'),
        default=False,
    )
    washing_machine = models.BooleanField(
        verbose_name=_('Washing machine'),
        default=False,
    )
    free_parking = models.BooleanField(
        verbose_name=_('Free parking'),
        default=False,
    )
    balcony = models.BooleanField(
        verbose_name=_('Balcony'),
        default=False,
    )
    elevator = models.BooleanField(
        verbose_name=_('Elevator'),
        default=False,
    )

    def __str__(self):
        return f'Features for {self.listing}'

    class Meta:
        db_table = 'housing_features'
        verbose_name = _('Housing features')
        verbose_name_plural = _('Housing features')