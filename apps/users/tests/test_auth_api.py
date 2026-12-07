
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase


User = get_user_model()


class UserAuthAPITests(APITestCase):
    """Test user authentication API endpoints."""

    def setUp(self):
        """Create a user for authentication tests."""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='StrongPass123!xyz',
            first_name='Test',
            last_name='User',
        )

    def test_registration_creates_user(self):
        """Test that registration creates a new user."""
        response = self.client.post(
            reverse('register'),
            {
                'username': 'newuser',
                'email': 'new@example.com',
                'password': 'StrongPass123!xyz',
                'first_name': 'New',
                'last_name': 'User',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            User.objects.filter(email='new@example.com').exists()
        )

    def test_login_returns_jwt_tokens(self):
        """Test that valid credentials return access and refresh tokens."""
        response = self.client.post(
            reverse('token_obtain'),
            {
                'email': 'test@example.com',
                'password': 'StrongPass123!xyz',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

    def test_login_rejects_invalid_credentials(self):
        """Test that invalid credentials are rejected."""
        response = self.client.post(
            reverse('token_obtain'),
            {
                'email': 'test@example.com',
                'password': 'WrongPassword123!',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_profile_requires_authentication(self):
        """Test that an unauthenticated user cannot access the profile."""
        response = self.client.get(reverse('profile'))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_authenticated_user_can_access_profile(self):
        """Test that an authenticated user can access their profile."""
        login_response = self.client.post(
            reverse('token_obtain'),
            {
                'email': 'test@example.com',
                'password': 'StrongPass123!xyz',
            },
            format='json',
        )

        access_token = login_response.data['access']
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {access_token}'
        )

        response = self.client.get(reverse('profile'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['email'], 'test@example.com')
        self.assertEqual(response.data['roles'], [])

    def test_refresh_returns_new_access_token(self):
        """Test that a valid refresh token returns an access token."""
        login_response = self.client.post(
            reverse('token_obtain'),
            {
                'email': 'test@example.com',
                'password': 'StrongPass123!xyz',
            },
            format='json',
        )

        refresh_token = login_response.data['refresh']

        response = self.client.post(
            reverse('token_refresh'),
            {'refresh': refresh_token},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)

    def test_logout_blacklists_refresh_token(self):
        """Test that logout revokes the supplied refresh token."""
        login_response = self.client.post(
            reverse('token_obtain'),
            {
                'email': 'test@example.com',
                'password': 'StrongPass123!xyz',
            },
            format='json',
        )

        access_token = login_response.data['access']
        refresh_token = login_response.data['refresh']

        self.client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {access_token}'
        )

        logout_response = self.client.post(
            reverse('logout'),
            {'refresh': refresh_token},
            format='json',
        )

        self.assertEqual(
            logout_response.status_code,
            status.HTTP_205_RESET_CONTENT,
        )

        refresh_response = self.client.post(
            reverse('token_refresh'),
            {'refresh': refresh_token},
            format='json',
        )

        self.assertEqual(
            refresh_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_user_cannot_blacklist_another_users_refresh_token(self):
        """Test that users cannot revoke another user's refresh token."""
        another_user = User.objects.create_user(
            username='anotheruser',
            email='another@example.com',
            password='AnotherPass123!xyz',
        )

        login_response = self.client.post(
            reverse('token_obtain'),
            {
                'email': 'test@example.com',
                'password': 'StrongPass123!xyz',
            },
            format='json',
        )

        access_token = login_response.data['access']

        another_login_response = self.client.post(
            reverse('token_obtain'),
            {
                'email': 'another@example.com',
                'password': 'AnotherPass123!xyz',
            },
            format='json',
        )

        another_refresh_token = another_login_response.data['refresh']

        self.client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {access_token}'
        )

        logout_response = self.client.post(
            reverse('logout'),
            {'refresh': another_refresh_token},
            format='json',
        )

        self.assertEqual(
            logout_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        refresh_response = self.client.post(
            reverse('token_refresh'),
            {'refresh': another_refresh_token},
            format='json',
        )

        self.assertEqual(
            refresh_response.status_code,
            status.HTTP_200_OK,
        )

    def test_refresh_rotates_refresh_token_and_blacklists_old_one(self):
        """Test that refresh rotation issues a new token and blacklists the old one."""
        login_response = self.client.post(
            reverse('token_obtain'),
            {
                'email': 'test@example.com',
                'password': 'StrongPass123!xyz',
            },
            format='json',
        )

        old_refresh_token = login_response.data['refresh']

        response = self.client.post(
            reverse('token_refresh'),
            {'refresh': old_refresh_token},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

        new_refresh_token = response.data['refresh']

        self.assertNotEqual(old_refresh_token, new_refresh_token)

        old_token_response = self.client.post(
            reverse('token_refresh'),
            {'refresh': old_refresh_token},
            format='json',
        )

        self.assertEqual(
            old_token_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        new_token_response = self.client.post(
            reverse('token_refresh'),
            {'refresh': new_refresh_token},
            format='json',
        )

        self.assertEqual(
            new_token_response.status_code,
            status.HTTP_200_OK,
        )

    def test_registration_assigns_tenant_group(self):
        """Test that newly registered users automatically become tenants."""
        response = self.client.post(
            reverse('register'),
            {
                'username': 'tenantuser',
                'email': 'tenantuser@example.com',
                'password': 'StrongPass123!xyz',
                'first_name': 'Tenant',
                'last_name': 'User',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        user = User.objects.get(email='tenantuser@example.com')

        self.assertTrue(user.groups.filter(name='Tenant').exists())
        self.assertFalse(user.groups.filter(name='Landlord').exists())
        self.assertEqual(response.data['roles'], ['Tenant'])

    def test_user_can_have_both_tenant_and_landlord_roles(self):
        """Test that a user can have both roles in their profile."""
        tenant_group, _ = Group.objects.get_or_create(name='Tenant')
        landlord_group, _ = Group.objects.get_or_create(name='Landlord')

        self.user.groups.add(tenant_group, landlord_group)

        self.client.force_authenticate(user=self.user)

        response = self.client.get(reverse('profile'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data['roles'],
            ['Landlord', 'Tenant'],
        )
