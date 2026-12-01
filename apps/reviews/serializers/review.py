from django.utils import timezone

from rest_framework import serializers

from apps.reviews.models import Review
from apps.bookings.choices.booking_status import BookingStatus

class ReviewCreateSerializer(serializers.ModelSerializer):
    """Serializes review creation."""

    class Meta:
        model = Review
        fields = (
            'rating',
            'comment',
        )

    def create(self, validated_data):
        # Booking is retrieved in the view by booking_id and passed through serializer context.
        booking = self.context['booking']

        return Review.objects.create(
            booking=booking,
            **validated_data,
        )

    def validate(self, attrs):
        booking = self.context['booking']
        user = self.context['request'].user

        if booking.renter != user:
            raise serializers.ValidationError(
                'You can only review your own bookings.'
            )

        if booking.status != BookingStatus.CONFIRMED:
            raise serializers.ValidationError(
                'You can only review confirmed bookings.'
            )

        if booking.end_date > timezone.localdate():
            raise serializers.ValidationError(
                'You can only review bookings after the stay has ended.'
            )

        if Review.objects.filter(booking=booking).exists():
            raise serializers.ValidationError(
                'A review for this booking already exists.'
            )

        return attrs


class ReviewListSerializer(serializers.ModelSerializer):
    """Serializes reviews for a specific listing."""
    author = serializers.StringRelatedField(
        source='booking.renter',
    )

    class Meta:
        model = Review
        fields = (
            'id',
            'rating',
            'comment',
            'author',
            'created_at',
        )