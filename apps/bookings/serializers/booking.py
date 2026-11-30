from datetime import date

from rest_framework import serializers

from apps.bookings.models import Booking
from apps.listings.models import Listing


class BookingCreateSerializer(serializers.ModelSerializer):
    """Validates data to create a booking."""

    listing = serializers.PrimaryKeyRelatedField(
        queryset=Listing.objects.all(),
    )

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
        # check booking dates
        start_date = attrs['start_date']
        end_date = attrs['end_date']

        if start_date < date.today():
            raise serializers.ValidationError(
                {'start_date': 'Start date cannot be in the past.'}
            )

        if end_date <= start_date:
            raise serializers.ValidationError(
                {'end_date': 'End date must be after start date.'}
            )

        # check that the selected listing is available (is active)
        listing = attrs['listing']

        if not listing.is_active:
            raise serializers.ValidationError(
                {'listing': 'This listing is not available for booking.'}
            )

        return attrs

    def create(self, validated_data):
        """Fixes the price for the booking: creates a booking with the listing's current price per night."""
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
            'status',
        )
        read_only_fields = fields


class BookingDetailSerializer(serializers.ModelSerializer):
    """Serializes detailed information about a booking."""

    class Meta:
        model = Booking
        fields = '__all__'
        read_only_fields = fields


class BookingStatusUpdateSerializer(serializers.ModelSerializer):
    """Serializes booking status updates."""

    class Meta:
        model = Booking
        fields = ('status',)