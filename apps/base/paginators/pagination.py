
"""Shared pagination classes for the RentPlace API."""

from rest_framework.pagination import PageNumberPagination


class DefaultPagination(PageNumberPagination):
    """Provide page-number pagination for list endpoints across the API."""

    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100

    page_query_description = 'Page number (starts at 1).'
    page_size_query_description = (
        'Number of results per page (default 10, maximum 100).'
    )
