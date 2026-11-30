from rest_framework import serializers

from apps.listings.models import Listing, Street


class ListingCreateSerializer(serializers.ModelSerializer):
    """Validates data for creating a listing."""

    street = serializers.PrimaryKeyRelatedField(
        queryset=Street.objects.all(),
    )

    owner = serializers.HiddenField(
        default=serializers.CurrentUserDefault(),
    )

    class Meta:
        model = Listing
        fields = (
            'title',
            'description',
            'street',
            'house_number',
            'price',
            'rooms',
            'beds',
            'bathrooms',
            'estate_type',
            'max_guests',
            'owner',
        )

class ListingUpdateSerializer(serializers.ModelSerializer):
    """Validates data for updating a listing."""

    street = serializers.PrimaryKeyRelatedField(
        queryset=Street.objects.all(),
    )

    class Meta:
        model = Listing
        fields = (
            'title',
            'description',
            'street',
            'house_number',
            'price',
            'rooms',
            'beds',
            'bathrooms',
            'estate_type',
            'max_guests',
        )