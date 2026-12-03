
from rest_framework import serializers
from django.utils import timezone

from apps.bookings.models import Booking
from apps.bookings.choices.booking_status import BookingStatus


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
            'renter',
        )

    def validate(self, attrs):
        """Validates booking dates, listing availability and ownership."""

        start_date = attrs['start_date']
        end_date = attrs['end_date']
        listing = attrs['listing']
        renter = attrs['renter']

        if start_date < timezone.localdate():
            raise serializers.ValidationError(
                {'start_date': 'Start date cannot be in the past.'}
            )

        if end_date <= start_date:
            raise serializers.ValidationError(
                {'end_date': 'End date must be after start date.'}
            )

        if not listing.is_active:
            raise serializers.ValidationError(
                {'listing': 'This listing is not available for booking.'}
            )

        if listing.owner_id == renter.pk:
            raise serializers.ValidationError(
                {'listing': 'You cannot book your own listing.'}
            )

        return attrs

    def create(self, validated_data):
        """Creates a booking using the listing's current price per night."""

        listing = validated_data['listing']
        validated_data['price_per_night'] = listing.price_per_night

        return super().create(validated_data)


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
    """Validates confirmation and rejection of pending bookings."""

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
        """Allows only confirmation or rejection through this serializer."""

        allowed_statuses = (
            BookingStatus.CONFIRMED,
            BookingStatus.REJECTED,
        )

        if value not in allowed_statuses:
            raise serializers.ValidationError(
                'Only confirmation or rejection is allowed.'
            )

        return value

    def validate(self, attrs):
        """Validates rejection reason according to the selected status."""

        status = attrs.get('status')
        rejection_reason = attrs.get('rejection_reason', '')

        if status == BookingStatus.REJECTED and not rejection_reason.strip():
            raise serializers.ValidationError(
                {
                    'rejection_reason':
                        'Rejection reason is required for rejected bookings.'
                }
            )

        if status == BookingStatus.CONFIRMED and rejection_reason.strip():
            raise serializers.ValidationError(
                {
                    'rejection_reason':
                        'Rejection reason is only allowed for rejected bookings.'
                }
            )

        if 'rejection_reason' in attrs:
            attrs['rejection_reason'] = rejection_reason.strip()

        return attrs
