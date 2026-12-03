
from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.listings.choices.estate_type import EstateType
from apps.listings.models import (
    City,
    District,
    Land,
    Listing,
    ListingView,
    Street,
)
from apps.listings.serializers.listing_view import ListingViewSerializer


User = get_user_model()


class ListingViewSerializerTests(TestCase):
    """Tests for the listing view serializer."""

    def setUp(self):
        """Create users and a listing required for serializer tests."""
        self.user = User.objects.create_user(
            username='tenant',
            email='tenant@example.com',
            password='StrongPass123!xyz',
        )

        self.owner = User.objects.create_user(
            username='landlord',
            email='landlord@example.com',
            password='StrongPass123!xyz',
        )

        land = Land.objects.create(name='Germany')
        city = City.objects.create(name='Bonn', land=land)
        district = District.objects.create(name='Center', city=city)
        street = Street.objects.create(
            name='Main Street',
            district=district,
        )

        self.listing = Listing.objects.create(
            title='Cozy apartment',
            description='A comfortable apartment.',
            street=street,
            house_number='10',
            price_per_night='100.00',
            rooms=2,
            beds=2,
            bathrooms=1,
            estate_type=EstateType.APARTMENT,
            owner=self.owner,
            max_guests=4,
        )

    def test_serializer_returns_listing_view_data(self):
        """Ensure the serializer returns the expected listing view fields."""
        listing_view = ListingView.objects.create(
            user=self.user,
            listing=self.listing,
        )

        data = ListingViewSerializer(listing_view).data

        self.assertEqual(
            set(data.keys()),
            {'id', 'listing', 'created_at'},
        )
        self.assertEqual(data['id'], listing_view.pk)
        self.assertEqual(data['listing'], self.listing.pk)
        self.assertIsNotNone(data['created_at'])

    def test_serializer_creates_listing_view(self):
        """Ensure a listing view can be created with a separately supplied user."""
        serializer = ListingViewSerializer(
            data={'listing': self.listing.pk},
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        listing_view = serializer.save(user=self.user)

        self.assertEqual(listing_view.user, self.user)
        self.assertEqual(listing_view.listing, self.listing)

    def test_id_and_created_at_are_read_only(self):
        """Ensure the ID and creation timestamp cannot be modified."""
        serializer = ListingViewSerializer()

        self.assertTrue(serializer.fields['id'].read_only)
        self.assertTrue(serializer.fields['created_at'].read_only)

    def test_serializer_requires_listing(self):
        """Ensure a listing must be provided when creating a listing view."""
        serializer = ListingViewSerializer(data={})

        self.assertFalse(serializer.is_valid())
        self.assertIn('listing', serializer.errors)
