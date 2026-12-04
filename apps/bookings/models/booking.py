from decimal import Decimal

from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.base.models import TimeStampModel
from apps.bookings.choices.booking_status import BookingStatus
from apps.listings.models import Listing


def validate_start_date(value):
    if value < timezone.localdate():
        raise ValidationError(_('Start date cannot be in the past.'))


class Booking(TimeStampModel):
    start_date = models.DateField(
        verbose_name=_('Start date'),
        validators=[validate_start_date],
    )

    end_date = models.DateField(
        verbose_name=_('End date'),
    )

    guests_count = models.PositiveSmallIntegerField(
        verbose_name=_('Number of guests'),
        validators=[
            MinValueValidator(1),
            MaxValueValidator(50),
        ],
    )

    cancelled_at = models.DateTimeField(
        verbose_name=_('Cancelled at'),
        null=True,
        blank=True,
    )

    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_('Cancelled by'),
        on_delete=models.PROTECT,
        related_name='cancelled_bookings',
        null=True,
        blank=True,
    )

    price_per_night = models.DecimalField(
        verbose_name=_('Price per night'),
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )

    status = models.CharField(
        verbose_name=_('Booking status'),
        max_length=20,
        choices=BookingStatus.choices,
        default=BookingStatus.PENDING,
    )

    rejection_reason = models.CharField(
        verbose_name=_('Rejection reason'),
        max_length=500,
        blank=True,
    )

    listing = models.ForeignKey(
        Listing,
        verbose_name=_('Listing'),
        on_delete=models.PROTECT,
        related_name='bookings',
    )

    renter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_('Renter'),
        on_delete=models.PROTECT,
        related_name='bookings',
    )

    class Meta:
        db_table = 'bookings'
        verbose_name = _('Booking')
        verbose_name_plural = _('Bookings')
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_date__gt=models.F('start_date')),
                name='booking_end_date_after_start_date',
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=BookingStatus.values),
                name='booking_status_valid',
            ),
            models.CheckConstraint(
                condition=models.Q(price_per_night__gt=0),
                name='booking_price_per_night_gt_0',
            ),
            models.CheckConstraint(
                condition=(
                        models.Q(
                            status=BookingStatus.REJECTED,
                            rejection_reason__gt='',
                        )
                        | (
                                ~models.Q(status=BookingStatus.REJECTED)
                                & models.Q(rejection_reason='')
                        )
                ),
                name='booking_rejection_reason_matches_status',
            ),
            models.CheckConstraint(
                condition=(
                        models.Q(
                            status=BookingStatus.CANCELLED,
                            cancelled_at__isnull=False,
                            cancelled_by__isnull=False,
                        )
                        | (
                                ~models.Q(status=BookingStatus.CANCELLED)
                                & models.Q(
                            cancelled_at__isnull=True,
                            cancelled_by__isnull=True,
                        )
                        )
                ),
                name='booking_cancellation_data_matches_status',
            ),
            models.CheckConstraint(
                condition=models.Q(guests_count__gte=1, guests_count__lte=50),
                name='booking_guests_count_range',
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.listing_id and self.renter_id:
            if self.listing.owner_id == self.renter_id:
                errors['renter'] = _('You cannot book your own listing.')

        if self.start_date and self.end_date and self.end_date <= self.start_date:
            errors['end_date'] = _('End date must be after start date.')

        if self.rejection_reason and self.status != BookingStatus.REJECTED:
            errors['rejection_reason'] = _('Rejection reason can only be provided for rejected bookings.')

        if self.status == BookingStatus.REJECTED and not self.rejection_reason:
            errors['rejection_reason'] = _('Rejection reason is required for rejected bookings.')

        if self.cancelled_at and self.status != BookingStatus.CANCELLED:
            errors['cancelled_at'] = _('Cancellation date can only be provided for cancelled bookings.')

        if self.status == BookingStatus.CANCELLED and not self.cancelled_at:
            errors['cancelled_at'] = _('Cancellation date is required for cancelled bookings.')

        if self.status == BookingStatus.CANCELLED and not self.cancelled_by_id:
            errors['cancelled_by'] = _('Cancellation user is required for cancelled bookings.')

        if self.listing_id and self.guests_count is not None:
            if self.guests_count > self.listing.max_guests:
                errors['guests_count'] = _('Number of guests cannot exceed the listing capacity.')

        if errors:
            raise ValidationError(errors)


    def __str__(self):
        return (
            f'{self.renter} - {self.listing} '
            f'({self.start_date} to {self.end_date})'
        )