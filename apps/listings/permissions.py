from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsLandlordOrReadOnly(BasePermission):
    """
    Allow read access to everyone.
    Only landlords can create listings.
    Only listing owners can update or delete their listings.
    """

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS: # GET, HEAD, and OPTIONS. These methods are available to everyone.
            return True

        user = request.user

        return (
            user
            and user.is_authenticated
            and user.has_role('Landlord')
        )

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True

        return obj.owner_id == request.user.pk