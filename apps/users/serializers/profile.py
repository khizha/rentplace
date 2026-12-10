from django.contrib.auth import get_user_model
from rest_framework import serializers

User = get_user_model()


class UserProfileSerializer(serializers.ModelSerializer):
    """Serializes user profile data for read-only access."""

    # return role names in a predictable order
    roles = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'date_joined',
            'roles',
        )
        read_only_fields = fields

    def get_roles(self, obj) -> list[str]:
        """Return the names of the user's roles."""
        return list(
            obj.groups.order_by('name').values_list('name', flat=True)
        )