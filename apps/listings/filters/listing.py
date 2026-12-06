"""Filtering and searching utilities for listings."""

from django.db.models import Q

from apps.listings.constants.filter_and_order_constants import (
    SEARCH,
    MIN_PRICE,
    MAX_PRICE,
    LOCATION,
    MIN_ROOMS,
    MAX_ROOMS,
    ESTATE_TYPE,
    ORDERING,
)


class ListingFilter:
    """Apply search, price, and location filters to the listing queryset."""

    def add_filters_to_query(self, instance, **kwargs):
        """
        Apply search, price, and location filters to listings.

        Args:
            instance: The original listing queryset.
            **kwargs: Search, price, and location filter parameters.

        Returns:
            QuerySet: The filtered listing queryset.
        """
        search = kwargs.pop(SEARCH, '')
        min_price = kwargs.pop(MIN_PRICE, '')
        max_price = kwargs.pop(MAX_PRICE, '')
        location = kwargs.pop(LOCATION, '')
        min_rooms = kwargs.pop(MIN_ROOMS, '')
        max_rooms = kwargs.pop(MAX_ROOMS, '')
        estate_type = kwargs.pop(ESTATE_TYPE, '')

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

        if location:
            instance = instance.filter(
                Q(street__district__city__name__icontains=location)
                | Q(street__district__name__icontains=location)
                | Q(street__district__city__land__name__icontains=location)
            )

        if min_rooms not in (None, ''):
            instance = instance.filter(
                rooms__gte=min_rooms,
            )

        if max_rooms not in (None, ''):
            instance = instance.filter(
                rooms__lte=max_rooms,
            )

        if estate_type:
            instance = instance.filter(
                estate_type=estate_type,
            )

        return instance

    def add_sorting_to_query(self, instance, ordering=''):
        """Apply the requested ordering to the listing queryset."""
        ordering_fields = {
            'price': 'price_per_night',
            '-price': '-price_per_night',
            'created_at': 'created_at',
            '-created_at': '-created_at',
        }

        ordering_field = ordering_fields.get(ordering, '-created_at')
        return instance.order_by(ordering_field)