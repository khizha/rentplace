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
        features_data = validated_data.pop('features', None)

        listing = Listing.objects.create(**validated_data)

        if features_data is not None:
            Features.objects.create(listing=listing, **features_data)

        return listing


class ListingUpdateSerializer(serializers.ModelSerializer):
    """Validates data for updating a listing."""

    street = serializers.PrimaryKeyRelatedField(
        queryset=Street.objects.all(),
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
            'features',
        )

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

    street = serializers.StringRelatedField()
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


class ListingStatusSerializer(serializers.ModelSerializer):
    """Validates listing availability status."""

    is_active = serializers.BooleanField()

    class Meta:
        model = Listing
        fields = ('is_active',)


class ListingListSerializer(serializers.ModelSerializer):
    """Serializes compact listing information."""

    location = serializers.StringRelatedField(source='street')
    property_type = serializers.CharField(source='estate_type', read_only=True)

    class Meta:
        model = Listing
        fields = (
            'id',
            'title',
            'location',
            'price',
            'rooms',
            'property_type',
            'is_active',
            'created_at',
        )


class ListingFilterSerializer(serializers.Serializer):
    """Validates filters for searching listings by price, number of rooms,
    property type, city, district, and text search.
    """
    min_price = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False,
    )
    max_price = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False,
    )
    min_rooms = serializers.IntegerField(required=False, min_value=1)
    max_rooms = serializers.IntegerField(required=False, min_value=1)
    estate_type = serializers.ChoiceField(
        choices=Listing._meta.get_field('estate_type').choices,
        required=False,
    )
    city = serializers.CharField(required=False)
    district = serializers.CharField(required=False)
    search = serializers.CharField(required=False)

    def validate(self, attrs):
        min_price = attrs.get('min_price')
        max_price = attrs.get('max_price')

        if min_price is not None and max_price is not None:
            if min_price > max_price:
                raise serializers.ValidationError(
                    'Minimum price cannot be greater than maximum price.'
                )

        min_rooms = attrs.get('min_rooms')
        max_rooms = attrs.get('max_rooms')

        if min_rooms is not None and max_rooms is not None:
            if min_rooms > max_rooms:
                raise serializers.ValidationError(
                    'Minimum number of rooms cannot be greater than maximum.'
                )

        return attrs