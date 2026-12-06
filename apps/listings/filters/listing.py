from django.db.models import Q

from apps.listings.constants.filter_and_order_constants import SEARCH


class ListingFilter:
    """Apply search filters to the listing queryset."""

    def add_filters_to_query(self, instance, **kwargs):
        """
        Filter listings by search text in title or description.

        Args:
            instance: The original listing queryset.
            **kwargs: Filter parameters, including the search query.

        Returns:
            QuerySet: The filtered or original listing queryset.
        """
        search = kwargs.pop(SEARCH, '')

        if search:
            return instance.filter(
                Q(title__icontains=search)
                | Q(description__icontains=search)
            )

        return instance