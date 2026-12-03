from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.base.models import SoftDeleteModel, TimeStampModel
from apps.listings.choices.estate_type import EstateType


class Listing(TimeStampModel, SoftDeleteModel):
    title = models.CharField(
        verbose_name=_('Title'),
        max_length=255,
    )

    description = models.TextField(
        verbose_name=_('Description'),
    )

    street = models.ForeignKey(
        'listings.Street',
        verbose_name=_('Street'),
        on_delete=models.PROTECT,
        related_name='listings',
    )

    house_number = models.CharField(
        verbose_name=_('House number'),
        max_length=20,
        blank=True,
    )

    price_per_night = models.DecimalField(
        verbose_name=_('Price per night'),
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )

    rooms = models.PositiveSmallIntegerField(
        verbose_name=_('Number of rooms'),
        validators=[
                    MinValueValidator(1),
                    MaxValueValidator(30),
                    ],
    )

    beds = models.PositiveSmallIntegerField(
        verbose_name=_('Number of beds'),
        validators=[
                    MinValueValidator(1),
                    MaxValueValidator(50),
                    ],
    )

    bathrooms = models.PositiveSmallIntegerField(
        verbose_name=_('Number of bathrooms'),
        validators=[
                    MinValueValidator(1),
                    MaxValueValidator(20),
                    ],
    )

    estate_type = models.CharField(
        verbose_name=_('Estate type'),
        max_length=20,
        choices=EstateType.choices,
    )

    is_active = models.BooleanField(
        verbose_name=_('Is active'),
        default=True,
    )

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_('Owner'),
        on_delete=models.PROTECT,
        related_name='listings',
    )

    max_guests = models.PositiveSmallIntegerField(
        verbose_name=_('Maximum number of guests'),
        validators=[
                    MinValueValidator(1),
                    MaxValueValidator(50),
                    ],
    )

    def __str__(self):
        return (
            f'{self.title} - {self.street.name}, '
            f'{self.street.district.name}, '
            f'{self.street.district.city.name}'
        )

    class Meta:
        db_table = 'listings'
        verbose_name = _('Listing')
        verbose_name_plural = _('Listings')
        default_related_name = 'listings'
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price_per_night__gt=0),
                name='listing_price_per_night_gt_0',
            ),
            models.CheckConstraint(
                condition=models.Q(rooms__gt=0, rooms__lte=30),
                name='listing_rooms_range',
            ),
            models.CheckConstraint(
                condition=models.Q(beds__gt=0, beds__lte=50),
                name='listing_beds_range',
            ),
            models.CheckConstraint(
                condition=models.Q(bathrooms__gt=0, bathrooms__lte=20),
                name='listing_bathrooms_range',
            ),
            models.CheckConstraint(
                condition=models.Q(max_guests__gt=0, max_guests__lte=50),
                name='listing_max_guests_range',
            ),
            models.CheckConstraint(
                condition=models.Q(
                    estate_type__in=EstateType.values
                ),
                name='listing_estate_type_valid',
            ),
        ]
        ordering = ['-created_at']
