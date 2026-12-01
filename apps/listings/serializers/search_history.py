from rest_framework import serializers

from apps.listings.models import SearchHistory


class SearchHistorySerializer(serializers.ModelSerializer):
    """Serializes a user's search history."""

    class Meta:
        model = SearchHistory
        fields = (
            'id',
            'query',
            'created_at',
        )
        read_only_fields = (
            'id',
            'created_at',
        )