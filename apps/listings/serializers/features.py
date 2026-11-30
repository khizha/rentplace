from rest_framework import serializers

from apps.listings.models import Features


class FeaturesSerializer(serializers.ModelSerializer):
    """Serializes listing features."""

    class Meta:
        model = Features
        fields = (
            'pets_allowed',
            'smoking_allowed',
            'self_check_in',
            'wifi',
            'kitchen',
            'washing_machine',
            'free_parking',
            'balcony',
            'elevator',
        )