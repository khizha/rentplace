
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase

from apps.users.serializers.profile import UserProfileSerializer

User = get_user_model()


class UserProfileSerializerTests(TestCase):
    """Tests for user profile serialization."""

    def setUp(self):
        """Create a user with the Tenant role for profile tests."""
        self.user = User.objects.create_user(
            username='profileuser',
            email='profile@example.com',
            password='StrongPass123!xyz',
            first_name='Profile',
            last_name='User',
        )

        tenant_group, _ = Group.objects.get_or_create(name='Tenant')
        self.user.groups.add(tenant_group)

    def test_profile_serializes_user_data(self):
        """Ensure the serializer returns the expected profile fields."""
        serializer = UserProfileSerializer(instance=self.user)

        expected_fields = {
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'date_joined',
            'roles',
        }

        self.assertEqual(set(serializer.data.keys()), expected_fields)
        self.assertEqual(serializer.data['email'], self.user.email)
        self.assertEqual(serializer.data['username'], self.user.username)
        self.assertEqual(serializer.data['roles'], ['Tenant'])

    def test_profile_includes_all_user_roles(self):
        """Ensure the serializer returns all assigned roles."""
        landlord_group, _ = Group.objects.get_or_create(name='Landlord')
        self.user.groups.add(landlord_group)

        serializer = UserProfileSerializer(instance=self.user)

        self.assertEqual(
            serializer.data['roles'],
            ['Landlord', 'Tenant'],
        )

    def test_profile_fields_are_read_only(self):
        """Ensure all profile fields are read-only."""
        serializer = UserProfileSerializer()

        self.assertEqual(
            set(serializer.fields.keys()),
            set(serializer.Meta.read_only_fields),
        )

        for field in serializer.fields.values():
            self.assertTrue(field.read_only)

    def test_profile_does_not_expose_password(self):
        """Ensure the profile serializer does not expose the password."""
        serializer = UserProfileSerializer(instance=self.user)

        self.assertNotIn('password', serializer.data)
