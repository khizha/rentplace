from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.users.serializers.registration import UserRegistrationSerializer


User = get_user_model()


class UserRegistrationTests(TestCase):
    """Tests for user registration."""

    def test_user_registration_hashes_password(self):
        """Ensure registration stores the password as a hash."""
        data = {
            'username': 'testuser',
            'email': 'test@example.com',
            'password': 'StrongPass123!xyz',
            'first_name': 'Test',
            'last_name': 'User',
        }

        serializer = UserRegistrationSerializer(data=data)

        self.assertTrue(serializer.is_valid(), serializer.errors)

        user = serializer.save()

        self.assertTrue(user.check_password(data['password']))
        self.assertNotEqual(user.password, data['password'])



    def test_registration_rejects_weak_password(self):
        """Ensure registration rejects a weak password."""
        data = {
            'username': 'weakuser',
            'email': 'weak@example.com',
            'password': '123',
            'first_name': 'Weak',
            'last_name': 'User',
        }

        serializer = UserRegistrationSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn('password', serializer.errors)


    def test_registration_rejects_duplicate_email(self):
        """Ensure registration rejects an email that is already in use."""
        data = {
            'username': 'firstuser',
            'email': 'duplicate@example.com',
            'password': 'StrongPass123!xyz',
            'first_name': 'First',
            'last_name': 'User',
        }

        serializer = UserRegistrationSerializer(data=data)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        serializer.save()

        duplicate_data = {
            **data,
            'username': 'seconduser',
        }

        duplicate_serializer = UserRegistrationSerializer(data=duplicate_data)

        self.assertFalse(duplicate_serializer.is_valid())
        self.assertIn('email', duplicate_serializer.errors)



    def test_registration_requires_email(self):
        """Ensure registration rejects data without an email."""
        data = {
            'username': 'noemailuser',
            'password': 'StrongPass123!xyz',
            'first_name': 'No',
            'last_name': 'Email',
        }

        serializer = UserRegistrationSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn('email', serializer.errors)
