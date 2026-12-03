from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.users.serializers.profile import UserProfileSerializer

User = get_user_model()


class UserProfileSerializerTests(TestCase):
    """Tests for user profile serialization."""

    def setUp(self):
        """Create a user for profile tests."""
        self.user = User.objects.create_user(
            username='profileuser',
            email='profile@example.com',
            password='StrongPass123!xyz',
            first_name='Profile',
            last_name='User',
        )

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
        }

        self.assertEqual(set(serializer.data.keys()), expected_fields)
        self.assertEqual(serializer.data['email'], self.user.email)
        self.assertEqual(serializer.data['username'], self.user.username)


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