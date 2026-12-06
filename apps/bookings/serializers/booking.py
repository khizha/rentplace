from datetime import timedelta

from django.utils import timezone

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.bookings.models import Booking
from apps.bookings.choices.booking_status import BookingStatus
from apps.bookings.services.booking import (
    create_booking,
    update_booking_status,
)

from apps.bookings.constants import (
    MAX_BOOKING_ADVANCE_DAYS,
    MAX_BOOKING_DURATION_NIGHTS,
)

class BookingCreateSerializer(serializers.ModelSerializer):
    """Validates data to create a booking."""

    renter = serializers.HiddenField(
        default=serializers.CurrentUserDefault(),
    )

    class Meta:
        model = Booking
        fields = (
            'listing',
            'start_date',
            'end_date',
            'guests_count',
            'renter',
        )

    def create(self, validated_data):
        """Creates a booking through the booking service."""

        try:
            return create_booking(
                listing=validated_data['listing'],
                renter=validated_data['renter'],
                start_date=validated_data['start_date'],
                end_date=validated_data['end_date'],
                guests_count=validated_data['guests_count'],
            )
        except DjangoValidationError as exc:
            if hasattr(exc, 'message_dict'):
                raise serializers.ValidationError(
                    exc.message_dict
                ) from exc

            raise serializers.ValidationError(
                {'non_field_errors': exc.messages}
            ) from exc

    def validate(self, attrs):
        """Validates booking dates, listing availability and ownership."""

        start_date = attrs['start_date']
        end_date = attrs['end_date']
        listing = attrs['listing']
        renter = attrs['renter']
        today = timezone.localdate()


        if start_date < today:
            raise serializers.ValidationError(
                {'start_date': 'Start date cannot be in the past.'}
            )

        if end_date <= start_date:
            raise serializers.ValidationError(
                {'end_date': 'End date must be after start date.'}
            )

        if start_date > today + timedelta(
                days=MAX_BOOKING_ADVANCE_DAYS
        ):
            raise serializers.ValidationError(
                {
                    'start_date': (
                        f'Bookings cannot be made more than '
                        f'{MAX_BOOKING_ADVANCE_DAYS} days in advance.'
                    )
                }
            )

        if (end_date - start_date).days > MAX_BOOKING_DURATION_NIGHTS:
            raise serializers.ValidationError(
                {
                    'end_date': (
                        f'A booking cannot exceed '
                        f'{MAX_BOOKING_DURATION_NIGHTS} nights.'
                    )
                }
            )

        if not listing.is_active:
            raise serializers.ValidationError(
                {'listing': 'This listing is not available for booking.'}
            )

        if listing.owner_id == renter.pk:
            raise serializers.ValidationError(
                {'listing': 'You cannot book your own listing.'}
            )

        if attrs['guests_count'] > listing.max_guests:
            raise serializers.ValidationError(
                {
                    'guests_count': (
                        f'Number of guests cannot exceed '
                        f'{listing.max_guests} for this listing.'
                    )
                }
            )

        return attrs


class BookingListSerializer(serializers.ModelSerializer):
    """Serializes bookings for displaying bookings lists."""

    class Meta:
        model = Booking
        fields = (
            'id',
            'listing',
            'renter',
            'start_date',
            'end_date',
            'guests_count',
            'price_per_night',
            'status',
        )
        read_only_fields = fields


class BookingDetailSerializer(serializers.ModelSerializer):
    """Serializes detailed information about a booking."""

    class Meta:
        model = Booking
        fields = '__all__'

    def get_fields(self):
        """Makes every booking detail field read-only."""

        fields = super().get_fields()

        for field in fields.values():
            field.read_only = True

        return fields


class BookingStatusUpdateSerializer(serializers.ModelSerializer):
    """Validates and updates booking status through the booking service."""

    rejection_reason = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=500,
    )

    class Meta:
        model = Booking
        fields = (
            'status',
            'rejection_reason',
        )

    def validate_status(self, value):
        """Allows only supported booking status transitions through the API."""

        allowed_statuses = (
            BookingStatus.CONFIRMED,
            BookingStatus.REJECTED,
            BookingStatus.CANCELLED,
            BookingStatus.COMPLETED,
        )

        if value not in allowed_statuses:
            raise serializers.ValidationError(
                'This booking status is not supported.'
            )

        return value

    def validate(self, attrs):
        """Validates additional data according to the selected status."""

        status = attrs.get('status')
        rejection_reason = attrs.get('rejection_reason', '').strip()

        if status == BookingStatus.REJECTED and not rejection_reason:
            raise serializers.ValidationError(
                {
                    'rejection_reason':
                        'Rejection reason is required for rejected bookings.'
                }
            )

        if status in (
            BookingStatus.CONFIRMED,
            BookingStatus.CANCELLED,
            BookingStatus.COMPLETED,
        ) and rejection_reason:
            raise serializers.ValidationError(
                {
                    'rejection_reason': (
                        'Rejection reason is not allowed '
                        'for confirmed or cancelled bookings.'
                    )
                }
            )

        if 'rejection_reason' in attrs:
            attrs['rejection_reason'] = rejection_reason

        return attrs


    def update(self, instance, validated_data):
        """Updates booking status through the booking service."""

        request = self.context['request']

        try:
            return update_booking_status(
                booking=instance,
                user=request.user,
                status=validated_data['status'],
                rejection_reason=validated_data.get(
                    'rejection_reason',
                    '',
                ),
            )
        except DjangoValidationError as exc:
            if hasattr(exc, 'message_dict'):
                raise serializers.ValidationError(
                    exc.message_dict
                ) from exc

            raise serializers.ValidationError(
                {'non_field_errors': exc.messages}
            ) from exc

