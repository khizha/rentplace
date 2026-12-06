"""Filtering and searching utilities for listings."""

from django.db.models import Q

from apps.listings.constants.filter_and_order_constants import (
    SEARCH,
    MIN_PRICE,
    MAX_PRICE,
)


class ListingFilter:
    """Apply search and price filters to the listing queryset."""

    def add_filters_to_query(self, instance, **kwargs):
        """
        Apply search and price filters to listings.

        Args:
            instance: The original listing queryset.
            **kwargs: Search and price filter parameters.

        Returns:
            QuerySet: The filtered listing queryset.
        """
        search = kwargs.pop(SEARCH, '')
        min_price = kwargs.pop(MIN_PRICE, '')
        max_price = kwargs.pop(MAX_PRICE, '')

        if search:
            instance = instance.filter(
                Q(title__icontains=search)
                | Q(description__icontains=search)
            )

        if min_price not in (None, ''):
            instance = instance.filter(
                price_per_night__gte=min_price,
            )

        if max_price not in (None, ''):
            instance = instance.filter(
                price_per_night__lte=max_price,
            )

        return instance