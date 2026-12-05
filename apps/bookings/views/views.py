
from django.db.models import Q

from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.bookings.models import Booking
from apps.bookings.permissions import IsBookingParticipant
from apps.bookings.serializers.booking import (
    BookingCreateSerializer,
    BookingDetailSerializer,
    BookingListSerializer,
    BookingStatusUpdateSerializer,
)


class BookingViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """
    API endpoints for creating and viewing bookings.

    Renters can view their own bookings.
    Listing owners can view bookings related to their listings.
    """

    permission_classes = [IsBookingParticipant]

    def get_queryset(self):
        """
        Return bookings belonging to the current user as a renter
        or as the owner of the related listing.
        """

        user = self.request.user

        return (
            Booking.objects.filter(
                Q(renter_id=user.pk) | Q(listing__owner_id=user.pk)
            )
            .select_related('listing', 'renter', 'listing__owner')
            .distinct()
        )

    def get_serializer_class(self):
        """Select a serializer depending on the current action."""

        if self.action == 'create':
            return BookingCreateSerializer

        if self.action == 'list':
            return BookingListSerializer

        if self.action == 'update_status':
            return BookingStatusUpdateSerializer

        return BookingDetailSerializer

    @action(detail=True, methods=['patch'], url_path='status')
    def update_status(self, request, pk=None):
        """
               Allow the listing owner to confirm or reject a booking,
               and the renter to cancel it.

               The service layer performs the business-rule checks.
        """

        booking = self.get_object()

        serializer = self.get_serializer(
            booking,
            data=request.data,
        )
        serializer.is_valid(raise_exception=True)
        updated_booking = serializer.save()

        response_serializer = BookingDetailSerializer(
            updated_booking,
            context=self.get_serializer_context(),
        )

        return Response(
            response_serializer.data,
            status=status.HTTP_200_OK,
        )
