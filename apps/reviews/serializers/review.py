from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework import serializers

from apps.reviews.models import Review
from apps.reviews.services.review import validate_review_eligibility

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
        """Validates whether the user is eligible to create a review."""
        booking = self.context['booking']
        user = self.context['request'].user

        try:
            validate_review_eligibility(
                booking=booking,
                user=user,
            )
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc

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