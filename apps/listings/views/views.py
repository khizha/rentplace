from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.listings.models import Listing, ListingView, SearchHistory
from apps.listings.permissions import IsLandlordOrReadOnly
from apps.listings.serializers.listing import (
    ListingCreateSerializer,
    ListingDetailSerializer,
    ListingListSerializer,
    ListingUpdateSerializer,
    ListingStatusSerializer,
)
from apps.listings.serializers.listing_view import ListingViewSerializer
from apps.listings.constants.filter_and_order_constants import (
    SEARCH,
    MIN_PRICE,
    MAX_PRICE,
    LOCATION,
    MIN_ROOMS,
    MAX_ROOMS,
    ESTATE_TYPE,
    ORDERING,
    FEATURE_FILTERS,
)
from apps.listings.filters.listing import ListingFilter
from apps.listings.serializers.search_history import SearchHistorySerializer

class ListingViewSet(viewsets.ModelViewSet):
    """
    API endpoint for listing CRUD operations.
    """

    # Base queryset for listing endpoints.
    queryset = (
        Listing.objects
        # select_related() uses SQL JOIN to fetch ForeignKey and OneToOne
        # relationships in the same database query.
        .select_related(
            'owner',
            'street',
            'street__district',
            'street__district__city',
            'street__district__city__land',
            'features',
        )
        .annotate(
            average_rating=Avg(
                'bookings__review__rating',
                filter=Q(
                    bookings__review__deleted_at__isnull=True,
                ),
            ),
            views_count=Count('views', distinct=True),
        )
        # prefetch_related() fetches related objects in a separate query
        # and joins them in Python. Used to reverse ForeignKey and
        # ManyToMany relationships.
        #.prefetch_related('features')
    )

    permission_classes = [IsLandlordOrReadOnly]

    listing_filter = ListingFilter()

    def get_queryset(self):
        """
        Return listings filtered and ordered by query parameters.

        Returns:
            QuerySet: The filtered and ordered listing queryset.
        """
        queryset = super().get_queryset()

        if self.request.user.is_authenticated:
            queryset = queryset.filter(
                Q(is_active=True) | Q(owner=self.request.user)
            )
        else:
            queryset = queryset.filter(is_active=True)

        filter_params = {
            SEARCH: self.request.query_params.get(SEARCH, ''),
            MIN_PRICE: self.request.query_params.get(MIN_PRICE, ''),
            MAX_PRICE: self.request.query_params.get(MAX_PRICE, ''),
            LOCATION: self.request.query_params.get(LOCATION, ''),
            MIN_ROOMS: self.request.query_params.get(MIN_ROOMS, ''),
            MAX_ROOMS: self.request.query_params.get(MAX_ROOMS, ''),
            ESTATE_TYPE: self.request.query_params.get(ESTATE_TYPE, ''),
        }

        filter_params.update({
            feature: self.request.query_params.get(feature, '')
            for feature in FEATURE_FILTERS
        })

        queryset = self.listing_filter.add_filters_to_query(
            queryset,
            **filter_params,
        )

        return self.listing_filter.add_sorting_to_query(
            queryset,
            self.request.query_params.get(ORDERING, ''),
        )

    def get_serializer_class(self):
        # Select the appropriate serializer depending on the current ViewSet action.
        # This allows different fields and validation rules for listing, creating,
        # updating and retrieving a listing.
        if self.action == 'list':
            return ListingListSerializer

        if self.action == 'create':
            return ListingCreateSerializer

        if self.action in ('update', 'partial_update'):
            return ListingUpdateSerializer

        return ListingDetailSerializer

    @action(
        detail=True,
        methods=['patch'],
        url_path='status',
    )
    def update_status(self, request, pk=None):
        """Update the availability status of a listing."""

        listing = self.get_object()

        serializer = ListingStatusSerializer(
            listing,
            data=request.data,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        response_serializer = ListingDetailSerializer(
            listing,
            context=self.get_serializer_context(),
        )

        return Response(
            response_serializer.data,
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=['post'], url_path='restore')
    def restore(self, request, pk=None):
        # Get the listing from all records, including soft-deleted ones.
        # The default Listing.objects manager excludes deleted listings.
        listing = get_object_or_404(
            Listing.all_objects,
            pk=pk,
        )

        # Check that the current user has permission to restore this listing.
        # Only the listing owner with the Landlord role can perform this action.
        self.check_object_permissions(request, listing)

        # Do not restore a listing that is already active.
        if not listing.is_deleted:
            return Response(
                {'detail': 'Listing is not deleted.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Restore the listing by clearing its deleted_at field.
        listing.restore()

        # Serialize the restored listing using the detailed representation.
        serializer = ListingDetailSerializer(
            listing,
            context=self.get_serializer_context(),
        )

        # Return the restored listing data.
        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )

    def list(self, request, *args, **kwargs):
        """Return listings and save the authenticated user's search query."""

        response = super().list(request, *args, **kwargs)

        search_query = request.query_params.get(SEARCH, '').strip().lower()

        if (
                response.status_code == status.HTTP_200_OK
                and request.user.is_authenticated
                and search_query
        ):
            SearchHistory.objects.create(
                user=request.user,
                query=search_query,
            )

        return response

    @action(
        detail=False,
        methods=['get'],
        url_path='search-history',
        permission_classes=[IsAuthenticated],
    )
    def search_history(self, request):
        """Return the authenticated user's search history."""

        queryset = SearchHistory.objects.filter(user=request.user)

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = SearchHistorySerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = SearchHistorySerializer(queryset, many=True)
        return Response(serializer.data)

    @action(
        detail=False,
        methods=['get'],
        url_path='popular-searches',
    )
    def popular_searches(self, request):
        """Return the most popular search queries."""

        queryset = (
            SearchHistory.objects
            .values('query')
            .annotate(search_count=Count('id'))
            .order_by('-search_count', 'query')
        )

        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(page)

        return Response(list(queryset))

    def retrieve(self, request, *args, **kwargs):
        """Return a listing and record a view, excluding the owner's views."""

        instance = self.get_object()
        serializer = self.get_serializer(instance)
        response = Response(serializer.data)

        # the views of all the visitors except the listing owner will be recorded
        if not request.user.is_authenticated or instance.owner_id != request.user.pk:
            ListingView.objects.create(
                user=request.user if request.user.is_authenticated else None,
                listing=instance,
            )

        return response

    @action(
        detail=False,
        methods=['get'],
        url_path='view-history',
        permission_classes=[IsAuthenticated],
    )
    def view_history(self, request):
        """Return the authenticated user's listing view history."""

        queryset = ListingView.objects.filter(
            user=request.user,
        ).select_related('listing')

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ListingViewSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = ListingViewSerializer(queryset, many=True)
        return Response(serializer.data)