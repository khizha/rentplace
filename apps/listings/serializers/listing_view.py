from rest_framework import serializers

from apps.listings.models import ListingView


class ListingViewSerializer(serializers.ModelSerializer):
    """Serializes a listing view."""

    class Meta:
        model = ListingView
        fields = (
            'id',
            'listing',
            'created_at',
        )
        read_only_fields = (
            'id',
            'created_at',
        )