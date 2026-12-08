from datetime import timedelta

from django.utils import timezone

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework.reverse import reverse

from apps.bookings.choices.booking_status import BookingStatus
from apps.bookings.models import Booking
from apps.reviews.models import Review
from apps.listings.choices.estate_type import EstateType
from apps.listings.models import (
    City,
    District,
    Land,
    Listing,
    ListingView,
    SearchHistory,
    Street,
)


User = get_user_model()


class ListingAPITests(APITestCase):
    """Tests for listing API endpoints and access permissions."""

    def setUp(self):
        """Create users, roles, location data, and default listing data."""
        # Create a landlord and assign the Landlord role.
        self.landlord = User.objects.create_user(
            username='landlord',
            email='landlord@example.com',
            password='StrongPass123!xyz',
        )
        landlord_group, _ = Group.objects.get_or_create(name='Landlord')
        self.landlord.groups.add(landlord_group)

        # Create another landlord to test ownership permissions.
        self.other_landlord = User.objects.create_user(
            username='other_landlord',
            email='other_landlord@example.com',
            password='StrongPass123!xyz',
        )
        self.other_landlord.groups.add(landlord_group)

        # Create a tenant without the Landlord role.
        self.tenant = User.objects.create_user(
            username='tenant',
            email='tenant@example.com',
            password='StrongPass123!xyz',
        )

        # Create the location required by the Listing model.
        land = Land.objects.create(name='Nordrhein-Westfalen')
        city = City.objects.create(name='Bonn', land=land)
        district = District.objects.create(name='Center', city=city)
        self.street = Street.objects.create(
            name='Main Street',
            district=district,
        )

        # Data used when creating a listing through the API.
        self.listing_data = {
            'title': 'Cozy apartment',
            'description': 'A comfortable apartment.',
            'street': self.street.pk,
            'house_number': '10',
            'price_per_night': '100.00',
            'rooms': 2,
            'beds': 2,
            'bathrooms': 1,
            'estate_type': EstateType.APARTMENT,
            'max_guests': 4,
        }

    def create_listing(
            self,
            owner=None,
            street=None,
            title='Cozy apartment',
            description='A comfortable apartment.',
            price_per_night='100.00',
            rooms=2,
            estate_type=EstateType.APARTMENT,
    ):
        """Create a listing directly for permission and retrieval tests."""
        return Listing.objects.create(
            title=title,
            description=description,
            street=street or self.street,
            house_number='10',
            price_per_night=price_per_night,
            rooms=rooms,
            beds=2,
            bathrooms=1,
            estate_type=estate_type,
            max_guests=4,
            owner=owner or self.landlord,
        )

    def set_listing_created_at(self, listing, days_ago):
        """Set a predictable creation date for ordering tests."""
        created_at = timezone.now() - timedelta(days=days_ago)
        Listing.objects.filter(pk=listing.pk).update(
            created_at=created_at,
        )

    def create_street(
            self,
            street_name,
            district_name,
            city_name,
            land_name,
    ):
        """Create a street with its related district, city, and land."""
        land, _ = Land.objects.get_or_create(name=land_name)

        city, _ = City.objects.get_or_create(
            name=city_name,
            land=land,
        )

        district, _ = District.objects.get_or_create(
            name=district_name,
            city=city,
        )

        return Street.objects.create(
            name=street_name,
            district=district,
        )

    def create_review_for_listing(self, listing, rating):
        """Create a completed booking and its review for a listing."""
        today = timezone.localdate()

        booking = Booking.objects.create(
            listing=listing,
            renter=self.tenant,
            start_date=today - timedelta(days=10),
            end_date=today - timedelta(days=5),
            price_per_night='100.00',
            guests_count=1,
            status=BookingStatus.COMPLETED,
        )

        return Review.objects.create(
            booking=booking,
            rating=rating,
            comment='Test review.',
        )

    def test_listing_list_is_available_without_authentication(self):
        """Anyone can retrieve the listing list."""
        response = self.client.get(reverse('listing-list'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_listing_detail_is_available_without_authentication(self):
        """Anyone can retrieve a listing detail."""
        listing = self.create_listing()

        response = self.client.get(
            reverse('listing-detail', kwargs={'pk': listing.pk})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], listing.pk)


    def test_landlord_can_create_listing(self):
        """A landlord can create a listing."""
        self.client.force_authenticate(user=self.landlord)

        response = self.client.post(
            reverse('listing-list'),
            self.listing_data,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Listing.objects.count(), 1)
        self.assertEqual(
            Listing.objects.get().owner,
            self.landlord,
        )

    def test_tenant_cannot_create_listing(self):
        """A tenant without the Landlord role cannot create a listing."""
        self.client.force_authenticate(user=self.tenant)

        response = self.client.post(
            reverse('listing-list'),
            self.listing_data,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Listing.objects.count(), 0)

    def test_listing_owner_can_update_listing(self):
        """The listing owner can update their listing."""
        listing = self.create_listing()
        self.client.force_authenticate(user=self.landlord)

        response = self.client.patch(
            reverse('listing-detail', kwargs={'pk': listing.pk}),
            {'price_per_night': '150.00'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        listing.refresh_from_db()
        self.assertEqual(str(listing.price_per_night), '150.00')

    def test_listing_owner_can_deactivate_listing(self):
        """The listing owner can deactivate their listing."""
        listing = self.create_listing()
        self.client.force_authenticate(user=self.landlord)

        response = self.client.patch(
            reverse('listing-update-status', kwargs={'pk': listing.pk}),
            {'is_active': False},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        listing.refresh_from_db()
        self.assertFalse(listing.is_active)

    def test_listing_owner_can_reactivate_listing(self):
        """The listing owner can reactivate their listing."""
        listing = self.create_listing()
        listing.is_active = False
        listing.save(update_fields=['is_active'])

        self.client.force_authenticate(user=self.landlord)

        response = self.client.patch(
            reverse('listing-update-status', kwargs={'pk': listing.pk}),
            {'is_active': True},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        listing.refresh_from_db()
        self.assertTrue(listing.is_active)

    def test_other_landlord_cannot_change_listing_status(self):
        """Another landlord cannot change the listing status."""
        listing = self.create_listing()
        self.client.force_authenticate(user=self.other_landlord)

        response = self.client.patch(
            reverse('listing-update-status', kwargs={'pk': listing.pk}),
            {'is_active': False},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        listing.refresh_from_db()
        self.assertTrue(listing.is_active)

    def test_tenant_cannot_change_listing_status(self):
        """A tenant cannot change the listing status."""
        listing = self.create_listing()
        self.client.force_authenticate(user=self.tenant)

        response = self.client.patch(
            reverse('listing-update-status', kwargs={'pk': listing.pk}),
            {'is_active': False},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        listing.refresh_from_db()
        self.assertTrue(listing.is_active)

    def test_anonymous_user_cannot_change_listing_status(self):
        """An anonymous user cannot change the listing status."""
        listing = self.create_listing()

        response = self.client.patch(
            reverse('listing-update-status', kwargs={'pk': listing.pk}),
            {'is_active': False},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        listing.refresh_from_db()
        self.assertTrue(listing.is_active)

    def test_other_landlord_cannot_update_listing(self):
        """Another landlord cannot update someone else's listing."""
        listing = self.create_listing()
        self.client.force_authenticate(user=self.other_landlord)

        response = self.client.patch(
            reverse('listing-detail', kwargs={'pk': listing.pk}),
            {'price_per_night': '150.00'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        listing.refresh_from_db()
        self.assertEqual(str(listing.price_per_night), '100.00')

    def test_listing_owner_can_delete_listing(self):
        """The listing owner can soft-delete their listing."""
        listing = self.create_listing()
        self.client.force_authenticate(user=self.landlord)

        response = self.client.delete(
            reverse('listing-detail', kwargs={'pk': listing.pk})
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Listing.objects.filter(pk=listing.pk).exists())
        self.assertTrue(Listing.all_objects.filter(pk=listing.pk).exists())

    def test_other_landlord_cannot_delete_listing(self):
        """Another landlord cannot delete someone else's listing."""
        listing = self.create_listing()
        self.client.force_authenticate(user=self.other_landlord)

        response = self.client.delete(
            reverse('listing-detail', kwargs={'pk': listing.pk})
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Listing.objects.filter(pk=listing.pk).exists())

    def test_deleted_listing_is_not_in_public_list(self):
        """Soft-deleted listings are excluded from the public list."""
        listing = self.create_listing()
        listing.delete()

        response = self.client.get(reverse('listing-list'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 0)

    def test_listing_owner_can_restore_deleted_listing(self):
        """The listing owner can restore their soft-deleted listing."""
        listing = self.create_listing()
        listing.delete()

        self.client.force_authenticate(user=self.landlord)

        response = self.client.post(
            reverse('listing-restore', kwargs={'pk': listing.pk})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(Listing.objects.filter(pk=listing.pk).exists())

    def test_anonymous_user_cannot_create_listing(self):
        """An anonymous user cannot create a listing."""
        response = self.client.post(
            reverse('listing-list'),
            self.listing_data,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(Listing.objects.count(), 0)

    def test_anonymous_user_cannot_update_listing(self):
        """An anonymous user cannot update a listing."""
        listing = self.create_listing()

        response = self.client.patch(
            reverse('listing-detail', kwargs={'pk': listing.pk}),
            {'price_per_night': '150.00'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_anonymous_user_cannot_delete_listing(self):
        """An anonymous user cannot delete a listing."""
        listing = self.create_listing()

        response = self.client.delete(
            reverse('listing-detail', kwargs={'pk': listing.pk})
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertTrue(Listing.objects.filter(pk=listing.pk).exists())

    def test_tenant_cannot_update_listing(self):
        """A tenant without the Landlord role cannot update a listing."""
        listing = self.create_listing()
        self.client.force_authenticate(user=self.tenant)

        response = self.client.patch(
            reverse('listing-detail', kwargs={'pk': listing.pk}),
            {'price_per_night': '150.00'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_tenant_cannot_delete_listing(self):
        """A tenant without the Landlord role cannot delete a listing."""
        listing = self.create_listing()
        self.client.force_authenticate(user=self.tenant)

        response = self.client.delete(
            reverse('listing-detail', kwargs={'pk': listing.pk})
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Listing.objects.filter(pk=listing.pk).exists())

    def test_other_landlord_cannot_restore_listing(self):
        """Another landlord cannot restore someone else's listing."""
        listing = self.create_listing()
        listing.delete()

        self.client.force_authenticate(user=self.other_landlord)

        response = self.client.post(
            reverse('listing-restore', kwargs={'pk': listing.pk})
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(Listing.objects.filter(pk=listing.pk).exists())

    def test_tenant_cannot_restore_listing(self):
        """A tenant without the Landlord role cannot restore a listing."""
        listing = self.create_listing()
        listing.delete()

        self.client.force_authenticate(user=self.tenant)

        response = self.client.post(
            reverse('listing-restore', kwargs={'pk': listing.pk})
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(Listing.objects.filter(pk=listing.pk).exists())

    def test_nonexistent_listing_returns_404(self):
        """Retrieving a nonexistent listing returns 404."""
        response = self.client.get(
            reverse('listing-detail', kwargs={'pk': 99999})
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_listing_detail_includes_average_rating(self):
        """Listing detail returns the average rating."""
        listing = self.create_listing()

        self.create_review_for_listing(listing, 5)
        self.create_review_for_listing(listing, 4)

        response = self.client.get(
            reverse('listing-detail', kwargs={'pk': listing.pk})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['average_rating'], 4.5)

    def test_listing_list_includes_average_rating(self):
        """Listing list returns the average rating."""
        listing = self.create_listing()

        self.create_review_for_listing(listing, 3)

        response = self.client.get(reverse('listing-list'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        listing_data = next(
            item for item in response.data['results']
            if item['id'] == listing.pk
        )

        self.assertEqual(listing_data['average_rating'], 3.0)

    def test_listing_without_reviews_has_null_average_rating(self):
        """Listing without reviews has no average rating."""
        listing = self.create_listing()

        response = self.client.get(
            reverse('listing-detail', kwargs={'pk': listing.pk})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data['average_rating'])


    def test_listing_filter_by_min_price(self):
        """Return listings with prices greater than or equal to min_price."""
        cheap_listing = self.create_listing(price_per_night='50.00')
        matching_listing = self.create_listing(price_per_night='100.00')
        self.create_listing(price_per_night='150.00')

        response = self.client.get(
            reverse('listing-list'),
            {'min_price': '100'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        returned_ids = {item['id'] for item in response.data['results']}

        self.assertIn(matching_listing.pk, returned_ids)
        self.assertNotIn(cheap_listing.pk, returned_ids)
        self.assertEqual(len(returned_ids), 2)

    def test_listing_filter_by_max_price(self):
        """Return listings with prices less than or equal to max_price."""
        matching_listing = self.create_listing(price_per_night='50.00')
        self.create_listing(price_per_night='100.00')
        expensive_listing = self.create_listing(price_per_night='150.00')

        response = self.client.get(
            reverse('listing-list'),
            {'max_price': '100'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        returned_ids = {item['id'] for item in response.data['results']}

        self.assertIn(matching_listing.pk, returned_ids)
        self.assertNotIn(expensive_listing.pk, returned_ids)
        self.assertEqual(len(returned_ids), 2)

    def test_listing_filter_by_invalid_min_price_returns_400(self):
        """Return 400 when min_price is not a valid decimal number."""
        response = self.client.get(
            reverse('listing-list'),
            {'min_price': 'abc'},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('min_price', response.data)

    def test_listing_filter_by_invalid_max_price_returns_400(self):
        """Return 400 when max_price is not a valid decimal number."""
        response = self.client.get(
            reverse('listing-list'),
            {'max_price': 'abc'},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('max_price', response.data)

    def test_listing_filter_by_invalid_min_rooms_returns_400(self):
        """Return 400 when min_rooms is not a valid integer."""
        response = self.client.get(
            reverse('listing-list'),
            {'min_rooms': 'x'},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('min_rooms', response.data)

    def test_listing_filter_by_invalid_max_rooms_returns_400(self):
        """Return 400 when max_rooms is not a valid integer."""
        response = self.client.get(
            reverse('listing-list'),
            {'max_rooms': 'x'},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('max_rooms', response.data)

    def test_listing_filter_by_price_range(self):
        """Return listings within the specified minimum and maximum price."""
        self.create_listing(price_per_night='50.00')
        matching_listing = self.create_listing(price_per_night='100.00')
        self.create_listing(price_per_night='150.00')

        response = self.client.get(
            reverse('listing-list'),
            {
                'min_price': '75',
                'max_price': '125',
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['id'], matching_listing.pk)

    def test_listing_filter_by_min_rooms(self):
        """Return listings with rooms greater than or equal to min_rooms."""
        one_room_listing = self.create_listing(rooms=1)
        matching_listing = self.create_listing(rooms=2)
        self.create_listing(rooms=3)

        response = self.client.get(
            reverse('listing-list'),
            {'min_rooms': '2'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        returned_ids = {item['id'] for item in response.data['results']}

        self.assertIn(matching_listing.pk, returned_ids)
        self.assertNotIn(one_room_listing.pk, returned_ids)
        self.assertEqual(len(returned_ids), 2)

    def test_listing_filter_by_max_rooms(self):
        """Return listings with rooms less than or equal to max_rooms."""
        matching_listing = self.create_listing(rooms=1)
        self.create_listing(rooms=2)
        three_room_listing = self.create_listing(rooms=3)

        response = self.client.get(
            reverse('listing-list'),
            {'max_rooms': '2'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        returned_ids = {item['id'] for item in response.data['results']}

        self.assertIn(matching_listing.pk, returned_ids)
        self.assertNotIn(three_room_listing.pk, returned_ids)
        self.assertEqual(len(returned_ids), 2)

    def test_listing_filter_by_rooms_range(self):
        """Return listings within the specified minimum and maximum rooms."""
        self.create_listing(rooms=1)
        matching_listing = self.create_listing(rooms=2)
        self.create_listing(rooms=3)

        response = self.client.get(
            reverse('listing-list'),
            {
                'min_rooms': '2',
                'max_rooms': '2',
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['id'], matching_listing.pk)

    def test_listing_filter_by_estate_type(self):
        """Return listings matching the specified estate type."""
        matching_listing = self.create_listing(
            estate_type=EstateType.HOUSE,
        )
        self.create_listing(
            estate_type=EstateType.APARTMENT,
        )
        self.create_listing(
            estate_type=EstateType.ROOM,
        )

        response = self.client.get(
            reverse('listing-list'),
            {'estate_type': EstateType.HOUSE},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['id'], matching_listing.pk)

    def test_listing_filter_by_estate_type_returns_empty_list_when_no_match(self):
        """Return an empty list when no listing matches the estate type."""
        self.create_listing(
            estate_type=EstateType.APARTMENT,
        )

        response = self.client.get(
            reverse('listing-list'),
            {'estate_type': EstateType.STUDIO},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 0)

    def test_listing_filter_by_estate_type_combined_with_price(self):
        """Combine estate type filtering with the maximum price filter."""
        matching_listing = self.create_listing(
            estate_type=EstateType.HOUSE,
            price_per_night='100.00',
        )
        self.create_listing(
            estate_type=EstateType.HOUSE,
            price_per_night='200.00',
        )
        self.create_listing(
            estate_type=EstateType.APARTMENT,
            price_per_night='100.00',
        )

        response = self.client.get(
            reverse('listing-list'),
            {
                'estate_type': EstateType.HOUSE,
                'max_price': '150',
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['id'], matching_listing.pk)

    def test_listing_ordering_by_price_ascending(self):
        """Return listings ordered by price from lowest to highest."""
        expensive_listing = self.create_listing(
            price_per_night='300.00',
        )
        cheap_listing = self.create_listing(
            price_per_night='50.00',
        )
        middle_listing = self.create_listing(
            price_per_night='150.00',
        )

        response = self.client.get(
            reverse('listing-list'),
            {'ordering': 'price'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item['id'] for item in response.data['results']],
            [
                cheap_listing.pk,
                middle_listing.pk,
                expensive_listing.pk,
            ],
        )

    def test_listing_ordering_by_price_descending(self):
        """Return listings ordered by price from highest to lowest."""
        cheap_listing = self.create_listing(
            price_per_night='50.00',
        )
        expensive_listing = self.create_listing(
            price_per_night='300.00',
        )
        middle_listing = self.create_listing(
            price_per_night='150.00',
        )

        response = self.client.get(
            reverse('listing-list'),
            {'ordering': '-price'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item['id'] for item in response.data['results']],
            [
                expensive_listing.pk,
                middle_listing.pk,
                cheap_listing.pk,
            ],
        )

    def test_listing_ordering_by_created_at_ascending(self):
        """Return listings from oldest to newest."""
        newest_listing = self.create_listing(title='Newest listing')
        oldest_listing = self.create_listing(title='Oldest listing')
        middle_listing = self.create_listing(title='Middle listing')

        self.set_listing_created_at(newest_listing, 1)
        self.set_listing_created_at(middle_listing, 5)
        self.set_listing_created_at(oldest_listing, 10)

        response = self.client.get(
            reverse('listing-list'),
            {'ordering': 'created_at'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item['id'] for item in response.data['results']],
            [
                oldest_listing.pk,
                middle_listing.pk,
                newest_listing.pk,
            ],
        )

    def test_listing_ordering_by_created_at_descending(self):
        """Return listings from newest to oldest."""
        oldest_listing = self.create_listing(title='Oldest listing')
        newest_listing = self.create_listing(title='Newest listing')
        middle_listing = self.create_listing(title='Middle listing')

        self.set_listing_created_at(newest_listing, 1)
        self.set_listing_created_at(middle_listing, 5)
        self.set_listing_created_at(oldest_listing, 10)

        response = self.client.get(
            reverse('listing-list'),
            {'ordering': '-created_at'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item['id'] for item in response.data['results']],
            [
                newest_listing.pk,
                middle_listing.pk,
                oldest_listing.pk,
            ],
        )

    def test_listing_ordering_defaults_to_newest_first(self):
        """Return newest listings first when ordering is not provided."""
        oldest_listing = self.create_listing(title='Oldest listing')
        newest_listing = self.create_listing(title='Newest listing')

        self.set_listing_created_at(newest_listing, 1)
        self.set_listing_created_at(oldest_listing, 10)

        response = self.client.get(reverse('listing-list'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item['id'] for item in response.data['results']],
            [
                newest_listing.pk,
                oldest_listing.pk,
            ],
        )

    def test_listing_ordering_ignores_invalid_value(self):
        """Keep the default ordering when an invalid value is provided."""
        oldest_listing = self.create_listing(title='Oldest listing')
        newest_listing = self.create_listing(title='Newest listing')

        self.set_listing_created_at(newest_listing, 1)
        self.set_listing_created_at(oldest_listing, 10)

        response = self.client.get(
            reverse('listing-list'),
            {'ordering': 'invalid_field'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item['id'] for item in response.data['results']],
            [
                newest_listing.pk,
                oldest_listing.pk,
            ],
        )

    def test_listing_filter_by_city(self):
        """Return listings matching the specified city."""
        matching_listing = self.create_listing()

        other_street = self.create_street(
            street_name='Cologne Street',
            district_name='Old Town',
            city_name='Cologne',
            land_name='Nordrhein-Westfalen',
        )
        self.create_listing(street=other_street)

        response = self.client.get(
            reverse('listing-list'),
            {'location': 'Bonn'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['id'], matching_listing.pk)

    def test_listing_filter_by_district(self):
        """Return listings matching the specified district."""
        matching_listing = self.create_listing()

        other_street = self.create_street(
            street_name='Other Street',
            district_name='Beuel',
            city_name='Bonn',
            land_name='Nordrhein-Westfalen',
        )
        self.create_listing(street=other_street)

        response = self.client.get(
            reverse('listing-list'),
            {'location': 'Center'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['id'], matching_listing.pk)

    def test_listing_filter_by_land(self):
        """Return listings matching the specified land."""
        matching_listing = self.create_listing()

        other_street = self.create_street(
            street_name='Munich Street',
            district_name='Altstadt',
            city_name='Munich',
            land_name='Bayern',
        )
        self.create_listing(street=other_street)

        response = self.client.get(
            reverse('listing-list'),
            {'location': 'Nordrhein-Westfalen'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['id'], matching_listing.pk)

    def test_listing_filter_by_location_returns_empty_list_when_no_match(self):
        """Return an empty list when no listing matches the location."""
        self.create_listing()

        response = self.client.get(
            reverse('listing-list'),
            {'location': 'Berlin'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 0)

    def test_listing_filter_by_location_combined_with_price(self):
        """Combine location filtering with the maximum price filter."""
        matching_listing = self.create_listing(
            price_per_night='100.00',
        )
        self.create_listing(
            price_per_night='200.00',
        )

        response = self.client.get(
            reverse('listing-list'),
            {
                'location': 'Bonn',
                'max_price': '150',
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['id'], matching_listing.pk)


    def test_listing_search_finds_by_title(self):
        """Search returns listings matching the title."""
        matching_listing = self.create_listing(
            title='Sunny apartment',
            description='A comfortable place.',
        )
        self.create_listing(
            title='Quiet house',
            description='A house in the countryside.',
        )

        response = self.client.get(
            reverse('listing-list'),
            {'search': 'sunny'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['id'], matching_listing.pk)


    def test_listing_search_finds_by_description(self):
        """Search returns listings matching the description."""
        matching_listing = self.create_listing(
            title='Sunny apartment',
            description='Beautiful view of the mountains.',
        )
        self.create_listing(
            title='Quiet house',
            description='A house in the countryside.',
        )

        response = self.client.get(
            reverse('listing-list'),
            {'search': 'mountains'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['id'], matching_listing.pk)


    def test_listing_search_is_case_insensitive(self):
        """Search is case-insensitive."""
        matching_listing = self.create_listing(
            title='Sunny apartment',
            description='A comfortable place.',
        )

        response = self.client.get(
            reverse('listing-list'),
            {'search': 'SUNNY'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['id'], matching_listing.pk)


    def test_listing_search_returns_empty_list_when_no_match(self):
        """Search returns an empty list when nothing matches."""
        self.create_listing()

        response = self.client.get(
            reverse('listing-list'),
            {'search': 'nonexistent'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 0)


    def test_listing_list_without_search_returns_all_listings(self):
        """Listing list returns all active listings without search."""
        first_listing = self.create_listing(
            title='Sunny apartment',
            description='A comfortable place.',
        )
        second_listing = self.create_listing(
            title='Quiet house',
            description='A house in the countryside.',
        )

        response = self.client.get(reverse('listing-list'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        returned_ids = {
            item['id']
            for item in response.data['results']
        }

        self.assertEqual(
            returned_ids,
            {first_listing.pk, second_listing.pk},
        )

    def test_authenticated_search_is_saved_to_history(self):
        """Save a search query for an authenticated user."""
        self.create_listing(title='Sunny apartment')
        self.client.force_authenticate(user=self.tenant)

        response = self.client.get(
            reverse('listing-list'),
            {'search': 'Sunny'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            SearchHistory.objects.filter(user=self.tenant).count(),
            1,
        )
        self.assertEqual(
            SearchHistory.objects.get(user=self.tenant).query,
            'sunny',
        )

    def test_repeated_searches_create_separate_history_records(self):
        """Save each repeated search as a separate history record."""
        self.create_listing(title='Sunny apartment')
        self.client.force_authenticate(user=self.tenant)

        self.client.get(reverse('listing-list'), {'search': 'Sunny'})
        self.client.get(reverse('listing-list'), {'search': 'Sunny'})

        self.assertEqual(
            SearchHistory.objects.filter(user=self.tenant).count(),
            2,
        )

    def test_anonymous_search_is_not_saved_to_history(self):
        """Do not save search queries for anonymous users."""
        self.create_listing(title='Sunny apartment')

        response = self.client.get(
            reverse('listing-list'),
            {'search': 'Sunny'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(SearchHistory.objects.count(), 0)

    def test_empty_search_is_not_saved_to_history(self):
        """Do not save empty or whitespace-only search queries."""
        self.client.force_authenticate(user=self.tenant)

        self.client.get(reverse('listing-list'), {'search': ''})
        self.client.get(reverse('listing-list'), {'search': '   '})

        self.assertEqual(
            SearchHistory.objects.filter(user=self.tenant).count(),
            0,
        )

    def test_anonymous_user_cannot_access_search_history(self):
        """Require authentication to access search history."""
        response = self.client.get(
            reverse('listing-search-history'),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_user_can_only_access_own_search_history(self):
        """Return only the authenticated user's search history."""
        SearchHistory.objects.create(
            user=self.tenant,
            query='apartment',
        )
        SearchHistory.objects.create(
            user=self.other_landlord,
            query='house',
        )

        self.client.force_authenticate(user=self.tenant)

        response = self.client.get(
            reverse('listing-search-history'),
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(
            response.data['results'][0]['query'],
            'apartment',
        )

    def test_search_history_is_ordered_newest_first(self):
        """Return search history from newest to oldest."""
        older_record = SearchHistory.objects.create(
            user=self.tenant,
            query='apartment',
        )
        newer_record = SearchHistory.objects.create(
            user=self.tenant,
            query='house',
        )

        SearchHistory.objects.filter(pk=older_record.pk).update(
            created_at=timezone.now() - timedelta(minutes=5),
        )
        SearchHistory.objects.filter(pk=newer_record.pk).update(
            created_at=timezone.now(),
        )

        self.client.force_authenticate(user=self.tenant)

        response = self.client.get(
            reverse('listing-search-history'),
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item['query'] for item in response.data['results']],
            ['house', 'apartment'],
        )

    def test_popular_searches_are_ordered_by_frequency(self):
        """Return the most frequent search queries first."""
        SearchHistory.objects.create(user=self.tenant, query='apartment')
        SearchHistory.objects.create(user=self.tenant, query='apartment')
        SearchHistory.objects.create(user=self.other_landlord, query='apartment')
        SearchHistory.objects.create(user=self.tenant, query='house')
        SearchHistory.objects.create(user=self.tenant, query='house')

        response = self.client.get(
            reverse('listing-popular-searches'),
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data['results'],
            [
                {'query': 'apartment', 'search_count': 3},
                {'query': 'house', 'search_count': 2},
            ],
        )

    def test_popular_searches_are_available_without_authentication(self):
        """Allow anonymous users to view popular search queries."""
        response = self.client.get(
            reverse('listing-popular-searches'),
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)


    def test_listing_list_uses_default_page_size(self):
        """Return ten listings per page when page_size is not specified."""
        for index in range(12):
            self.create_listing(title=f'Apartment {index}')

        response = self.client.get(reverse('listing-list'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 12)
        self.assertEqual(len(response.data['results']), 10)
        self.assertIsNotNone(response.data['next'])
        self.assertIsNone(response.data['previous'])

    def test_listing_list_accepts_custom_page_size(self):
        """Allow clients to select a page size using page_size."""
        for index in range(12):
            self.create_listing(title=f'Apartment {index}')

        response = self.client.get(
            reverse('listing-list'),
            {'page_size': 5},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 12)
        self.assertEqual(len(response.data['results']), 5)

    def test_listing_list_limits_maximum_page_size(self):
        """Limit the requested page size to one hundred listings."""
        for index in range(105):
            self.create_listing(title=f'Apartment {index}')

        response = self.client.get(
            reverse('listing-list'),
            {'page_size': 1000},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 105)
        self.assertEqual(len(response.data['results']), 100)

    def test_listing_list_supports_page_navigation(self):
        """Provide next and previous links when navigating between pages."""
        for index in range(12):
            self.create_listing(title=f'Apartment {index}')

        first_page = self.client.get(reverse('listing-list'))

        second_page = self.client.get(
            reverse('listing-list'),
            {'page': 2},
        )

        self.assertEqual(first_page.status_code, status.HTTP_200_OK)
        self.assertEqual(second_page.status_code, status.HTTP_200_OK)

        self.assertIsNotNone(first_page.data['next'])
        self.assertIsNone(first_page.data['previous'])

        self.assertIsNone(second_page.data['next'])
        self.assertIsNotNone(second_page.data['previous'])

        self.assertEqual(len(second_page.data['results']), 2)

    def test_listing_list_returns_404_for_nonexistent_page(self):
        """Return 404 when the requested page does not exist."""
        self.create_listing()

        response = self.client.get(
            reverse('listing-list'),
            {'page': 999},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_listing_search_accepts_255_characters(self):
        """Allow search queries containing exactly 255 characters."""
        response = self.client.get(
            reverse('listing-list'),
            {'search': 'm' * 255},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_listing_search_rejects_more_than_255_characters(self):
        """Reject search queries containing more than 255 characters."""
        response = self.client.get(
            reverse('listing-list'),
            {'search': 'm' * 256},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('search', response.data)

    def test_listing_ordering_by_views_descending(self):
        """Return listings from most viewed to least viewed."""
        popular_listing = self.create_listing(title='Popular apartment')
        less_popular_listing = self.create_listing(title='Less popular apartment')
        unviewed_listing = self.create_listing(title='Unviewed apartment')

        # Add views from authenticated and anonymous visitors.
        ListingView.objects.create(
            user=self.tenant,
            listing=popular_listing,
        )
        ListingView.objects.create(
            user=self.other_landlord,
            listing=popular_listing,
        )
        ListingView.objects.create(
            user=None,
            listing=popular_listing,
        )
        ListingView.objects.create(
            user=self.tenant,
            listing=less_popular_listing,
        )

        response = self.client.get(
            reverse('listing-list'),
            {'ordering': 'views'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item['id'] for item in response.data['results']],
            [
                popular_listing.pk,
                less_popular_listing.pk,
                unviewed_listing.pk,
            ],
        )


    def test_listing_ordering_by_views_with_reviews(self):
        """Count views correctly when listings also have reviews."""
        listing_with_review = self.create_listing(title='Apartment with review')
        listing_without_review = self.create_listing(title='Apartment without review')

        self.create_review_for_listing(listing_with_review, 5)

        ListingView.objects.create(
            user=self.tenant,
            listing=listing_with_review,
        )
        ListingView.objects.create(
            user=self.other_landlord,
            listing=listing_with_review,
        )
        ListingView.objects.create(
            user=self.tenant,
            listing=listing_without_review,
        )

        response = self.client.get(
            reverse('listing-list'),
            {'ordering': 'views'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item['id'] for item in response.data['results']],
            [
                listing_with_review.pk,
                listing_without_review.pk,
            ],
        )

    def test_listing_list_includes_views_count(self):
        """Include the number of views in the listing catalogue response."""
        listing = self.create_listing()

        ListingView.objects.create(
            user=self.tenant,
            listing=listing,
        )
        ListingView.objects.create(
            user=None,
            listing=listing,
        )

        response = self.client.get(reverse('listing-list'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data['results'][0]['views_count'],
            2,
        )