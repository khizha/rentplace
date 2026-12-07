
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.bookings.choices.booking_status import BookingStatus
from apps.bookings.models import Booking
from apps.listings.models import Listing

from apps.bookings.constants import (
    MAX_BOOKING_ADVANCE_DAYS,
    MAX_BOOKING_DURATION_NIGHTS,
)


@transaction.atomic
def create_booking(*, listing, renter, start_date, end_date, guests_count):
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

    today = timezone.localdate()

    if start_date > today + timedelta(
            days=MAX_BOOKING_ADVANCE_DAYS
    ):
        raise ValidationError({
            'start_date': _(
                'Bookings cannot be made more than '
                '%(days)s days in advance.'
            ) % {'days': MAX_BOOKING_ADVANCE_DAYS}
        })

    if (end_date - start_date).days > MAX_BOOKING_DURATION_NIGHTS:
        raise ValidationError({
            'end_date': _(
                'A booking cannot exceed %(nights)s nights.'
            ) % {'nights': MAX_BOOKING_DURATION_NIGHTS}
        })

    if not locked_listing.is_active:
        raise ValidationError({
            'listing': _('This listing is not available for booking.')
        })

    if locked_listing.owner_id == renter.pk:
        raise ValidationError({
            'listing': _('You cannot book your own listing.')
        })

    if guests_count > locked_listing.max_guests:
        raise ValidationError({
            'guests_count': _(
                'Number of guests cannot exceed '
                '%(max_guests)s for this listing.'
            ) % {'max_guests': locked_listing.max_guests}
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
        guests_count=guests_count,
        price_per_night=locked_listing.price_per_night,
    )
    booking.full_clean()
    booking.save()

    return booking


@transaction.atomic
def update_booking_status(
    *,
    booking,
    user,
    status,
    rejection_reason='',
):
    """Updates a booking status after checking permissions and transitions."""

    locked_booking = (
        Booking.objects
        .select_for_update()
        .select_related('listing')
        .get(pk=booking.pk)
    )

    is_owner = locked_booking.listing.owner_id == user.pk
    is_renter = locked_booking.renter_id == user.pk

    if status in (BookingStatus.CONFIRMED, BookingStatus.REJECTED):
        if not is_owner:
            raise ValidationError({
                'user': _('Only the listing owner can confirm or reject a booking.')
            })

        if locked_booking.status != BookingStatus.PENDING:
            raise ValidationError({
                'status': _('Only pending bookings can be confirmed or rejected.')
            })

        if status == BookingStatus.REJECTED:
            rejection_reason = rejection_reason.strip()

            if not rejection_reason:
                raise ValidationError({
                    'rejection_reason': _('Rejection reason is required.')
                })

            locked_booking.rejection_reason = rejection_reason
        else:
            if locked_booking.start_date < timezone.localdate():
                raise ValidationError({
                    'start_date': _(
                        'A booking cannot be confirmed after the check-in date.'
                    )
                })

            if rejection_reason.strip():
                raise ValidationError({
                    'rejection_reason': _(
                        'Rejection reason is only allowed for rejected bookings.'
                    )
                })

    elif status == BookingStatus.COMPLETED:
        # Only the listing owner can complete a booking.
        if not is_owner:
            raise ValidationError({
                'user': _('Only the listing owner can complete a booking.')
            })

        # Only confirmed bookings can be completed.
        if locked_booking.status != BookingStatus.CONFIRMED:
            raise ValidationError({
                'status': _('Only confirmed bookings can be completed.')
            })

        # A booking can only be completed on or after the check-out date.
        if timezone.localdate() < locked_booking.end_date:
            raise ValidationError({
                'status': _('A booking cannot be completed before the check-out date.')
            })

        # A rejection reason is not applicable to completed bookings.
        if rejection_reason.strip():
            raise ValidationError({
                'rejection_reason': _(
                    'Rejection reason cannot be provided when completing a booking.'
                )
            })

    elif status == BookingStatus.CANCELLED:
        # Only the renter or the listing owner can cancel a booking.
        if not is_renter and not is_owner:
            raise ValidationError({
                'user': _(
                    'Only the renter or listing owner can cancel a booking.'
                )
            })

        # The owner can cancel only confirmed bookings.
        if is_owner and locked_booking.status != BookingStatus.CONFIRMED:
            raise ValidationError({
                'status': _(
                    'Listing owners can only cancel confirmed bookings.'
                )
            })

        # Only pending or confirmed bookings can be cancelled.
        if locked_booking.status not in (
            BookingStatus.PENDING,
            BookingStatus.CONFIRMED,
        ):
            raise ValidationError({
                'status': _('Only pending or confirmed bookings can be cancelled.')
            })

        # Cancellation is allowed no later than two days before check-in.
        cancellation_deadline = (
            locked_booking.start_date - timedelta(days=2)
        )

        if timezone.localdate() > cancellation_deadline:
            raise ValidationError({
                'status': _(
                    'A booking cannot be cancelled less than two days before check-in.'
                )
            })

        # A rejection reason is not applicable to cancellation.
        if rejection_reason.strip():
            raise ValidationError({
                'rejection_reason': _(
                    'Rejection reason cannot be provided when cancelling a booking.'
                )
            })

        # Save who cancelled the booking and when.
        locked_booking.cancelled_at = timezone.now()
        locked_booking.cancelled_by = user

    else:
        raise ValidationError({
            'status': _('This booking status transition is not allowed.')
        })

    locked_booking.status = status
    # Skip start_date validation when updating status, as the booking may have already started.
    locked_booking.full_clean(exclude=['start_date'])
    locked_booking.save()

    return locked_booking
