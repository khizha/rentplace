
from rest_framework.permissions import BasePermission


class IsBookingParticipant(BasePermission):
    """
    Restrict booking access to authenticated users.

    Tenants can create bookings.
    Only the renter and the listing owner can view or modify
    a particular booking.
    """

    def has_permission(self, request, view):
        """Check authentication and permission to create bookings."""

        user = request.user

        if not user or not user.is_authenticated:
            return False

        # Only users with the Tenant role can create bookings.
        if view.action == 'create':
            return user.has_role('Tenant')

        return True

    def has_object_permission(self, request, view, obj):
        """
        Allow access only to the renter or the listing owner.

        Additional restrictions on status changes are handled
        by the booking service.
        """

        return (
            obj.renter_id == request.user.pk
            or obj.listing.owner_id == request.user.pk
        )
