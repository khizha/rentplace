from rest_framework import serializers

from apps.listings.models import Features, Listing, Street
from apps.listings.serializers.features import FeaturesSerializer


class ListingCreateSerializer(serializers.ModelSerializer):
    """Validates data for creating a listing."""

    street = serializers.PrimaryKeyRelatedField(
        queryset=Street.objects.all(),
    )

    owner = serializers.HiddenField(
        default=serializers.CurrentUserDefault(),
    )

    features = FeaturesSerializer(required=False)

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
            'features',
        )

    def create(self, validated_data):
        features_data = validated_data.pop('features')

        listing = Listing.objects.create(**validated_data)
        Features.objects.create(listing=listing, **features_data)

        return listing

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

class ListingDetailSerializer(serializers.ModelSerializer):
    """Serializes detailed listing information."""

    street = serializers.StringRelatedField()
    owner = serializers.StringRelatedField()
    features = FeaturesSerializer(read_only=True)

    class Meta:
        model = Listing
        fields = (
            'id',
            'title',
            'description',
            'street',
            'house_number',
            'price',
            'rooms',
            'beds',
            'bathrooms',
            'estate_type',
            'is_active',
            'owner',
            'max_guests',
            'created_at',
            'updated_at',
            'features',
        )
        read_only_fields = fields