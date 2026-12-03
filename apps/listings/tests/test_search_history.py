
from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.listings.models import SearchHistory
from apps.listings.serializers.search_history import SearchHistorySerializer


User = get_user_model()


class SearchHistorySerializerTests(TestCase):
    """Tests for the search history serializer."""

    def setUp(self):
        """Create a user required for search history tests."""
        self.user = User.objects.create_user(
            username='tenant',
            email='tenant@example.com',
            password='StrongPass123!xyz',
        )

    def test_serializer_returns_search_history_data(self):
        """Ensure the serializer returns the expected search history fields."""
        search_history = SearchHistory.objects.create(
            user=self.user,
            query='apartments in Bonn',
        )

        data = SearchHistorySerializer(search_history).data

        self.assertEqual(
            set(data.keys()),
            {'id', 'query', 'created_at'},
        )
        self.assertEqual(data['id'], search_history.pk)
        self.assertEqual(data['query'], 'apartments in Bonn')
        self.assertIsNotNone(data['created_at'])

    def test_serializer_creates_search_history(self):
        """Ensure a search history entry can be created with a separately supplied user."""
        serializer = SearchHistorySerializer(
            data={'query': 'apartments in Bonn'},
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        search_history = serializer.save(user=self.user)

        self.assertEqual(search_history.user, self.user)
        self.assertEqual(search_history.query, 'apartments in Bonn')

    def test_id_and_created_at_are_read_only(self):
        """Ensure the ID and creation timestamp cannot be modified."""
        serializer = SearchHistorySerializer()

        self.assertTrue(serializer.fields['id'].read_only)
        self.assertTrue(serializer.fields['created_at'].read_only)

    def test_serializer_requires_query(self):
        """Ensure a search query is required when creating a history entry."""
        serializer = SearchHistorySerializer(data={})

        self.assertFalse(serializer.is_valid())
        self.assertIn('query', serializer.errors)
