"""Filtering and searching utilities for listings."""

from decimal import Decimal, InvalidOperation

from django.db.models import Q
from rest_framework.exceptions import ValidationError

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

    @staticmethod
    def _validate_price(value, field_name):
        """Validate and convert a price filter value."""
        try:
            price = Decimal(str(value))
        except (InvalidOperation, ValueError, TypeError):
            raise ValidationError({
                field_name: 'Enter a valid decimal number.',
            })

        if not price.is_finite() or price < 0:
            raise ValidationError({
                field_name: 'Ensure this value is a non-negative number.',
            })

        return price

    @staticmethod
    def _validate_rooms(value, field_name):
        """Validate and convert a rooms filter value."""
        try:
            rooms = int(value)
        except (ValueError, TypeError):
            raise ValidationError({
                field_name: 'Enter a valid whole number.',
            })

        if not 1 <= rooms <= 30:
            raise ValidationError({
                field_name: 'Ensure this value is between 1 and 30.',
            })

        return rooms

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
        if len(search) > 255:
            raise ValidationError({
                SEARCH: 'Ensure this field has no more than 255 characters.',
            })
        min_price = kwargs.pop(MIN_PRICE, '')
        max_price = kwargs.pop(MAX_PRICE, '')
        location = kwargs.pop(LOCATION, '')
        min_rooms = kwargs.pop(MIN_ROOMS, '')
        max_rooms = kwargs.pop(MAX_ROOMS, '')
        estate_type = kwargs.pop(ESTATE_TYPE, '')

        if min_price not in (None, ''):
            min_price = self._validate_price(min_price, MIN_PRICE)

        if max_price not in (None, ''):
            max_price = self._validate_price(max_price, MAX_PRICE)

        if min_rooms not in (None, ''):
            min_rooms = self._validate_rooms(min_rooms, MIN_ROOMS)

        if max_rooms not in (None, ''):
            max_rooms = self._validate_rooms(max_rooms, MAX_ROOMS)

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
            'views': '-views_count',
        }

        ordering_field = ordering_fields.get(ordering, '-created_at')
        return instance.order_by(ordering_field)
