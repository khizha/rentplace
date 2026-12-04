from django.contrib.auth import authenticate, get_user_model
from django.test import TestCase

User = get_user_model()


class UserSoftDeleteTests(TestCase):
    """Tests for soft deletion and restoration of users."""

    def setUp(self):
        self.password = 'StrongPass123!xyz'
        self.user = User.objects.create_user(
            username='softdeleteuser',
            email='softdelete@example.com',
            password=self.password,
        )

    def test_user_is_deactivated_after_soft_delete(self):
        """Deleted user should have deleted_at and is_active=False."""
        self.user.delete()
        self.user.refresh_from_db()

        self.assertIsNotNone(self.user.deleted_at)
        self.assertFalse(self.user.is_active)

    def test_deleted_user_cannot_authenticate(self):
        """Deleted user should not be able to log in."""
        self.assertIsNotNone(
            authenticate(email=self.user.email, password=self.password)
        )

        self.user.delete()

        self.assertIsNone(
            authenticate(email=self.user.email, password=self.password)
        )

    def test_default_manager_excludes_deleted_users(self):
        """Default manager should hide deleted users."""
        self.user.delete()

        self.assertFalse(
            User.objects.filter(email=self.user.email).exists()
        )
        self.assertTrue(
            User.all_objects.filter(email=self.user.email).exists()
        )

    def test_bulk_delete_deactivates_users(self):
        """Bulk deletion should deactivate all selected users."""
        users = [
            User.objects.create_user(
                username=f'bulkuser{i}',
                email=f'bulk{i}@example.com',
                password=self.password,
            )
            for i in range(3)
        ]

        emails = [user.email for user in users]

        deleted_count = User.objects.filter(email__in=emails).delete()

        self.assertEqual(deleted_count, 3)

        deleted_users = User.all_objects.filter(email__in=emails)

        self.assertEqual(deleted_users.count(), 3)

        for user in deleted_users:
            self.assertIsNotNone(user.deleted_at)
            self.assertFalse(user.is_active)