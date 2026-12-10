from rest_framework import serializers

from apps.listings.models import Features, Listing
from apps.listings.serializers.features import FeaturesSerializer

def get_listing_location(listing):
    street = listing.street
    district = street.district
    city = district.city
    land = city.land

    return f'{street.name}, {district.name}, {city.name}, {land.name}'


class ListingCreateSerializer(serializers.ModelSerializer):
    """Validates data for creating a listing."""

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
            'price_per_night',
            'rooms',
            'beds',
            'bathrooms',
            'estate_type',
            'max_guests',
            'owner',
            'features',
        )

    def create(self, validated_data):
        features_data = validated_data.pop('features', None)

        listing = Listing.objects.create(**validated_data)

        if features_data is not None:
            Features.objects.create(listing=listing, **features_data)

        return listing


class ListingUpdateSerializer(serializers.ModelSerializer):
    """Validates data for updating a listing."""

    features = FeaturesSerializer(required=False)

    class Meta:
        model = Listing
        fields = (
            'title',
            'description',
            'street',
            'house_number',
            'price_per_night',
            'rooms',
            'beds',
            'bathrooms',
            'estate_type',
            'max_guests',
            'features',
        )

    def get_fields(self):
        """Enable partial validation of the nested FeaturesSerializer when PATCH is used to update a listing."""
        fields = super().get_fields()

        if self.partial:
            fields['features'].partial = True

        return fields

    def update(self, instance, validated_data):
        features_data = validated_data.pop('features', None)

        instance = super().update(instance, validated_data)

        if features_data is not None:
            Features.objects.update_or_create(
                listing=instance,
                defaults=features_data,
            )

        return instance


class ListingDetailSerializer(serializers.ModelSerializer):
    """Serializes detailed listing information."""

    average_rating = serializers.FloatField(
        read_only=True,
        allow_null=True,
    )
    #street = serializers.StringRelatedField()
    street = serializers.SerializerMethodField()

    def get_street(self, obj) -> str:
        return get_listing_location(obj)

    owner = serializers.StringRelatedField()
    features = FeaturesSerializer(read_only=True, allow_null=True)

    class Meta:
        model = Listing
        fields = (
            'id',
            'title',
            'description',
            'street',
            'house_number',
            'price_per_night',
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
            'average_rating',
        )
        read_only_fields = fields


class ListingStatusSerializer(serializers.ModelSerializer):
    """Validates listing availability status."""

    is_active = serializers.BooleanField()

    class Meta:
        model = Listing
        fields = ('is_active',)


class ListingListSerializer(serializers.ModelSerializer):
    """Serializes compact listing information."""

    average_rating = serializers.FloatField(
        read_only=True,
        allow_null=True,
    )

    views_count = serializers.IntegerField(read_only=True)

    location = serializers.SerializerMethodField()

    property_type = serializers.CharField(
        source='estate_type',
        read_only=True,
    )

    features = FeaturesSerializer(
        read_only=True,
        allow_null=True,
    )

    def get_location(self, obj) -> str:
        return get_listing_location(obj)

    class Meta:
        model = Listing
        fields = (
            'id',
            'title',
            'description',
            'location',
            'price_per_night',
            'rooms',
            'property_type',
            'is_active',
            'created_at',
            'average_rating',
            'views_count',
            'features',
        )