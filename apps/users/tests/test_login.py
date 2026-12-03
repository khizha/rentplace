from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.users.serializers.login import LoginSerializer

User = get_user_model()


class LoginSerializerTests(TestCase):
    """Tests for user authentication."""

    def setUp(self):
        """Create a user for authentication tests."""
        self.password = 'StrongPass123!xyz'
        self.user = User.objects.create_user(
            username='loginuser',
            email='login@example.com',
            password=self.password,
        )

    def test_login_with_valid_credentials(self):
        """Ensure login succeeds with valid email and password."""
        data = {
            'email': 'login@example.com',
            'password': self.password,
        }

        serializer = LoginSerializer(data=data)

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data['user'], self.user)


    def test_login_with_invalid_password(self):
        """Ensure login fails when the password is incorrect."""
        data = {
            'email': 'login@example.com',
            'password': 'WrongPassword123!',
        }

        serializer = LoginSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn('non_field_errors', serializer.errors)


    def test_login_with_nonexistent_email(self):
        """Ensure login fails when the email does not exist."""
        data = {
            'email': 'unknown@example.com',
            'password': 'StrongPass123!xyz',
        }

        serializer = LoginSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn('non_field_errors', serializer.errors)


    def test_login_with_uppercase_email(self):
        """Ensure login works when the email uses uppercase letters."""
        data = {
            'email': 'LOGIN@EXAMPLE.COM',
            'password': self.password,
        }

        serializer = LoginSerializer(data=data)

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data['user'], self.user)