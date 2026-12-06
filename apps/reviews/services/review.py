from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.bookings.choices.booking_status import BookingStatus
from apps.reviews.models import Review


def validate_review_eligibility(*, booking, user):
    """Checks whether a user is allowed to review a booking."""

    if booking.renter_id != user.pk:
        raise ValidationError(
            'You can only review your own bookings.'
        )

    if booking.status != BookingStatus.COMPLETED:
        raise ValidationError(
            'You can only review completed bookings.'
        )

    if booking.end_date > timezone.localdate():
        raise ValidationError(
            'You can only review bookings after the stay has ended.'
        )

    if Review.objects.filter(booking=booking).exists():
        raise ValidationError(
            'A review for this booking already exists.'
        )