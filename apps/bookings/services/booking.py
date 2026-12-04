
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.bookings.choices.booking_status import BookingStatus
from apps.bookings.models import Booking
from apps.listings.models import Listing


@transaction.atomic
def create_booking(*, listing, renter, start_date, end_date):
    """Creates a booking after checking listing and date availability."""

    locked_listing = Listing.objects.select_for_update().get(
        pk=listing.pk,
    )

    if start_date < timezone.localdate():
        raise ValidationError({
            'start_date': _('Start date cannot be in the past.')
        })

    if end_date <= start_date:
        raise ValidationError({
            'end_date': _('End date must be after start date.')
        })

    if not locked_listing.is_active:
        raise ValidationError({
            'listing': _('This listing is not available for booking.')
        })

    if locked_listing.owner_id == renter.pk:
        raise ValidationError({
            'listing': _('You cannot book your own listing.')
        })

    blocking_statuses = (
        BookingStatus.PENDING,
        BookingStatus.CONFIRMED,
    )

    has_overlap = Booking.objects.filter(
        listing=locked_listing,
        status__in=blocking_statuses,
        start_date__lt=end_date,
        end_date__gt=start_date,
    ).exists()

    if has_overlap:
        raise ValidationError({
            'dates': _('The listing is already booked for these dates.')
        })

    booking = Booking(
        listing=locked_listing,
        renter=renter,
        start_date=start_date,
        end_date=end_date,
        price_per_night=locked_listing.price_per_night,
    )
    booking.full_clean()
    booking.save()

    return booking
