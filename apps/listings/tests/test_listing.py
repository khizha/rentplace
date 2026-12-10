
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIRequestFactory

from apps.listings.choices.estate_type import EstateType
from apps.listings.models import (
    City,
    District,
    Features,
    Land,
    Listing,
    Street,
)
from apps.listings.serializers.listing import (
    ListingCreateSerializer,
    ListingDetailSerializer,
    ListingListSerializer,
    ListingStatusSerializer,
    ListingUpdateSerializer,
)


User = get_user_model()


class ListingSerializerTests(TestCase):
    """Tests for listing creation, updating and representation serializers."""

    def setUp(self):
        """Create common objects required for listing serializer tests."""
        self.user = User.objects.create_user(
            username='landlord',
            email='landlord@example.com',
            password='StrongPass123!xyz',
        )

        self.land = Land.objects.create(name='Germany')
        self.city = City.objects.create(
            name='Bonn',
            land=self.land,
        )
        self.district = District.objects.create(
            name='Center',
            city=self.city,
        )
        self.street = Street.objects.create(
            name='Main Street',
            district=self.district,
        )

        self.request = APIRequestFactory().post('/')
        self.request.user = self.user

        self.listing_data = {
            'title': 'Cozy apartment',
            'description': 'A comfortable apartment in the city center.',
            'street': self.street.pk,
            'house_number': '10',
            'price_per_night': '100.00',
            'rooms': 2,
            'beds': 2,
            'bathrooms': 1,
            'estate_type': EstateType.APARTMENT,
            'max_guests': 4,
        }

    def create_listing(self, **overrides):
        """Create a listing instance for serializer tests."""
        data = {
            **self.listing_data,
            'street': self.street,
            'owner': self.user,
            **overrides,
        }
        return Listing.objects.create(**data)

    def test_create_listing_assigns_current_user_as_owner(self):
        """Ensure the current user is automatically assigned as listing owner."""
        serializer = ListingCreateSerializer(
            data=self.listing_data,
            context={'request': self.request},
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        listing = serializer.save()

        self.assertEqual(listing.owner, self.user)

    def test_create_listing_with_features(self):
        """Ensure listing creation also creates nested features."""
        data = {
            **self.listing_data,
            'features': {
                'wifi': True,
                'kitchen': True,
                'balcony': True,
            },
        }

        serializer = ListingCreateSerializer(
            data=data,
            context={'request': self.request},
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        listing = serializer.save()

        features = Features.objects.get(listing=listing)
        self.assertTrue(features.wifi)
        self.assertTrue(features.kitchen)
        self.assertTrue(features.balcony)

    def test_create_listing_without_features(self):
        """Ensure a listing can be created without optional features."""
        serializer = ListingCreateSerializer(
            data=self.listing_data,
            context={'request': self.request},
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        listing = serializer.save()

        self.assertFalse(Features.objects.filter(listing=listing).exists())

    def test_create_listing_rejects_zero_price(self):
        """Ensure listing creation rejects a price below the allowed minimum."""
        data = {
            **self.listing_data,
            'price_per_night': '0.00',
        }

        serializer = ListingCreateSerializer(
            data=data,
            context={'request': self.request},
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn('price_per_night', serializer.errors)

    def test_create_listing_rejects_invalid_estate_type(self):
        """Ensure listing creation rejects an unsupported estate type."""
        data = {
            **self.listing_data,
            'estate_type': 'INVALID',
        }

        serializer = ListingCreateSerializer(
            data=data,
            context={'request': self.request},
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn('estate_type', serializer.errors)

    def test_create_listing_rejects_invalid_rooms_count(self):
        """Ensure listing creation rejects a rooms count above the allowed maximum."""
        data = {
            **self.listing_data,
            'rooms': 31,
        }

        serializer = ListingCreateSerializer(
            data=data,
            context={'request': self.request},
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn('rooms', serializer.errors)

    def test_update_listing_changes_regular_fields(self):
        """Ensure listing update changes the provided model fields."""
        listing = self.create_listing()

        serializer = ListingUpdateSerializer(
            instance=listing,
            data={'title': 'Updated apartment'},
            partial=True,
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        updated_listing = serializer.save()

        self.assertEqual(updated_listing.title, 'Updated apartment')

    def test_update_listing_updates_existing_features(self):
        """Ensure listing update modifies existing nested features."""
        listing = self.create_listing()
        Features.objects.create(listing=listing, wifi=False)

        serializer = ListingUpdateSerializer(
            instance=listing,
            data={'features': {'wifi': True}},
            partial=True,
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        serializer.save()

        features = Features.objects.get(listing=listing)
        self.assertTrue(features.wifi)

    def test_update_listing_creates_features_when_missing(self):
        """Ensure listing update creates nested features when they do not exist."""
        listing = self.create_listing()

        serializer = ListingUpdateSerializer(
            instance=listing,
            data={'features': {'wifi': True}},
            partial=True,
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        serializer.save()

        features = Features.objects.get(listing=listing)
        self.assertTrue(features.wifi)

    def test_update_listing_does_not_change_omitted_features(self):
        """Ensure omitted nested features remain unchanged during listing update."""
        listing = self.create_listing()
        Features.objects.create(listing=listing, wifi=True)

        serializer = ListingUpdateSerializer(
            instance=listing,
            data={'title': 'Another title'},
            partial=True,
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        serializer.save()

        features = Features.objects.get(listing=listing)
        self.assertTrue(features.wifi)

    def test_update_listing_rejects_invalid_price(self):
        """Ensure listing update rejects a price below the allowed minimum."""
        listing = self.create_listing()

        serializer = ListingUpdateSerializer(
            instance=listing,
            data={'price_per_night': '0.00'},
            partial=True,
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn('price_per_night', serializer.errors)

    def test_detail_serializer_returns_listing_data(self):
        """Ensure detail serializer returns the expected listing fields."""
        listing = self.create_listing()

        data = ListingDetailSerializer(listing).data

        expected_fields = {
            'id',
            'title',
            'description',
            'street',
            'house_number',
            'price_per_night',
            'rooms',
            'beds',
            'bathrooms',
            'estate_type',
            'is_active',
            'owner',
            'max_guests',
            'created_at',
            'updated_at',
            'features',
            'average_rating',
        }

        self.assertEqual(set(data.keys()), expected_fields)
        self.assertEqual(data['title'], listing.title)
        self.assertEqual(data['owner'], str(self.user))
        self.assertEqual(
            data['street'],
            f'{self.street}, {self.land}',
        )
        self.assertIsNone(data['average_rating'])

    def test_detail_serializer_returns_features(self):
        """Ensure detail serializer includes nested listing features."""
        listing = self.create_listing()
        Features.objects.create(listing=listing, wifi=True)

        data = ListingDetailSerializer(listing).data

        self.assertTrue(data['features']['wifi'])

    def test_detail_serializer_fields_are_read_only(self):
        """Ensure all listing detail fields are read-only."""
        serializer = ListingDetailSerializer()

        for field in serializer.fields.values():
            self.assertTrue(field.read_only)

    def test_list_serializer_returns_compact_listing_data(self):
        """Ensure list serializer returns listing information for catalogue."""

        listing = self.create_listing()

        data = ListingListSerializer(listing).data

        self.assertEqual(data['title'], listing.title)
        self.assertEqual(data['description'], listing.description)
        self.assertEqual(
            data['location'],
            f'{self.street}, {self.land}',
        )
        self.assertEqual(data['property_type'], listing.estate_type)
        self.assertIsNone(data['average_rating'])
        self.assertNotIn('owner', data)

    def test_status_serializer_updates_listing_status(self):
        """Ensure status serializer validates and updates listing activity."""
        listing = self.create_listing()

        serializer = ListingStatusSerializer(
            instance=listing,
            data={'is_active': False},
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        updated_listing = serializer.save()

        self.assertFalse(updated_listing.is_active)

    def test_status_serializer_rejects_invalid_boolean(self):
        """Ensure status serializer rejects a value that is not a boolean."""
        listing = self.create_listing()

        serializer = ListingStatusSerializer(
            instance=listing,
            data={'is_active': 'not-a-boolean'},
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn('is_active', serializer.errors)
