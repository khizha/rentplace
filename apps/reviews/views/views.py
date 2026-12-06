
from django.shortcuts import get_object_or_404

from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.bookings.models import Booking
from apps.reviews.serializers.review import (
    ReviewCreateSerializer,
    ReviewListSerializer,
)
from apps.listings.models import Listing
from apps.reviews.models import Review


class ReviewCreateView(generics.GenericAPIView):
    """
    API endpoint for creating a review for a completed booking.
    """

    serializer_class = ReviewCreateSerializer
    permission_classes = [IsAuthenticated]

    def post(self, request, booking_id):
        booking = get_object_or_404(
            Booking.objects.select_related(
                'renter',
                'listing',
            ),
            pk=booking_id,
        )

        serializer = self.get_serializer(
            data=request.data,
            context={
                'request': request,
                'booking': booking,
            },
        )
        serializer.is_valid(raise_exception=True)
        review = serializer.save()

        response_serializer = ReviewListSerializer(review)

        return Response(
            response_serializer.data,
            status=status.HTTP_201_CREATED,
        )


class ListingReviewListView(generics.ListAPIView):
    """
    API endpoint for retrieving reviews for a listing.
    """

    serializer_class = ReviewListSerializer
    permission_classes = []

    def get_queryset(self):
        listing_id = self.kwargs['listing_id']

        get_object_or_404(
            Listing,
            pk=listing_id,
        )

        return (
            Review.objects
            .filter(booking__listing_id=listing_id)
            .select_related('booking', 'booking__renter')
            .order_by('-created_at')
        )