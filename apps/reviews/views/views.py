
from django.shortcuts import get_object_or_404

from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.bookings.models import Booking
from apps.reviews.serializers.review import (
    ReviewCreateSerializer,
    ReviewListSerializer,
)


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
