
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone

from rest_framework import status
from rest_framework.test import APITestCase

from apps.bookings.choices.booking_status import BookingStatus
from apps.bookings.models import Booking
from apps.listings.choices.estate_type import EstateType
from apps.listings.models import City, District, Land, Listing, Street


User = get_user_model()


class BookingAPITests(APITestCase):
    """Integration tests for booking API endpoints and access permissions."""

    @classmethod
    def setUpTestData(cls):
        """Create users, roles and listing data shared by API tests."""

        cls.owner = User.objects.create_user(
            username='owner',
            email='owner@example.com',
            password='StrongPass123!xyz',
        )
        cls.renter = User.objects.create_user(
            username='renter',
            email='renter@example.com',
            password='StrongPass123!xyz',
        )
        cls.outsider = User.objects.create_user(
            username='outsider',
            email='outsider@example.com',
            password='StrongPass123!xyz',
        )

        tenant_group, _ = Group.objects.get_or_create(name='Tenant')
        cls.renter.groups.add(tenant_group)

        land = Land.objects.create(name='Germany')
        city = City.objects.create(name='Bonn', land=land)
        district = District.objects.create(
            name='Zentrum',
            city=city,
        )
        street = Street.objects.create(
            name='Hauptstrasse',
            district=district,
        )

        cls.listing = Listing.objects.create(
            title='Test apartment',
            description='Apartment for API testing',
            street=street,
            house_number='10',
            price_per_night=Decimal('120.00'),
            rooms=2,
            beds=2,
            bathrooms=1,
            estate_type=EstateType.APARTMENT,
            owner=cls.owner,
            max_guests=3,
        )

    def setUp(self):
        """Prepare common API URLs and valid booking dates."""

        self.list_url = '/api/bookings/'
        self.today = timezone.localdate()
        self.start_date = self.today + timedelta(days=10)
        self.end_date = self.start_date + timedelta(days=5)

    def valid_booking_data(self, **overrides):
        """Return valid data for creating a booking through the API."""

        data = {
            'listing': self.listing.pk,
            'start_date': self.start_date.isoformat(),
            'end_date': self.end_date.isoformat(),
            'guests_count': 2,
        }
        data.update(overrides)
        return data

    def create_booking(self, **overrides):
        """Create a booking directly for endpoint tests."""

        data = {
            'listing': self.listing,
            'renter': self.renter,
            'start_date': self.start_date,
            'end_date': self.end_date,
            'guests_count': 2,
            'price_per_night': Decimal('120.00'),
            'status': BookingStatus.PENDING,
        }
        data.update(overrides)
        return Booking.objects.create(**data)

    def status_url(self, booking):
        """Return the URL for updating a booking status."""

        return f'{self.list_url}{booking.pk}/status/'

    def detail_url(self, booking):
        """Return the URL for retrieving a booking."""

        return f'{self.list_url}{booking.pk}/'

    def test_unauthenticated_user_cannot_list_bookings(self):
        """Ensure unauthenticated users cannot access the booking list."""

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_unauthenticated_user_cannot_create_booking(self):
        """Ensure unauthenticated users cannot create bookings."""

        response = self.client.post(
            self.list_url,
            self.valid_booking_data(),
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_user_without_tenant_role_cannot_create_booking(self):
        """Ensure only users with the Tenant role can create bookings."""

        self.client.force_authenticate(user=self.outsider)

        response = self.client.post(
            self.list_url,
            self.valid_booking_data(),
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(Booking.objects.count(), 0)

    def test_tenant_can_create_booking(self):
        """Ensure a tenant can create a booking through the API."""

        self.client.force_authenticate(user=self.renter)

        response = self.client.post(
            self.list_url,
            self.valid_booking_data(),
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )
        self.assertEqual(Booking.objects.count(), 1)

        booking = Booking.objects.get()

        self.assertEqual(booking.renter, self.renter)
        self.assertEqual(booking.listing, self.listing)
        self.assertEqual(booking.status, BookingStatus.PENDING)
        self.assertEqual(
            booking.price_per_night,
            self.listing.price_per_night,
        )

    def test_tenant_cannot_set_another_renter_during_creation(self):
        """Ensure the renter is taken from the authenticated user."""

        self.client.force_authenticate(user=self.renter)

        response = self.client.post(
            self.list_url,
            self.valid_booking_data(renter=self.outsider.pk),
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        booking = Booking.objects.get()

        self.assertEqual(booking.renter, self.renter)

    def test_renter_can_list_own_bookings(self):
        """Ensure renters can retrieve their own bookings."""

        booking = self.create_booking()

        self.client.force_authenticate(user=self.renter)

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['id'], booking.pk)

    def test_owner_can_list_bookings_for_own_listings(self):
        """Ensure listing owners can see bookings for their listings."""

        booking = self.create_booking()

        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['id'], booking.pk)

    def test_user_cannot_see_unrelated_bookings_in_list(self):
        """Ensure unrelated users receive an empty booking list."""

        self.create_booking()

        self.client.force_authenticate(user=self.outsider)

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 0)

    def test_renter_can_retrieve_own_booking(self):
        """Ensure renters can retrieve details of their own bookings."""

        booking = self.create_booking()

        self.client.force_authenticate(user=self.renter)

        response = self.client.get(self.detail_url(booking))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], booking.pk)
        self.assertEqual(response.data['status'], BookingStatus.PENDING)

    def test_owner_can_retrieve_booking_for_own_listing(self):
        """Ensure listing owners can retrieve related booking details."""

        booking = self.create_booking()

        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.detail_url(booking))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], booking.pk)

    def test_outsider_cannot_retrieve_booking(self):
        """Ensure unrelated users cannot retrieve another user's booking."""

        booking = self.create_booking()

        self.client.force_authenticate(user=self.outsider)

        response = self.client.get(self.detail_url(booking))

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_owner_can_confirm_pending_booking(self):
        """Ensure listing owners can confirm pending bookings through the API."""

        booking = self.create_booking()

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.status_url(booking),
            {'status': BookingStatus.CONFIRMED},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], BookingStatus.CONFIRMED)

        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.CONFIRMED)

    def test_owner_cannot_confirm_booking_after_check_in_date(self):
        """Ensure owners cannot confirm a booking after the check-in date."""

        booking = self.create_booking(
            start_date=self.today - timedelta(days=1),
            end_date=self.today + timedelta(days=2),
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.status_url(booking),
            {'status': BookingStatus.CONFIRMED},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn('start_date', response.data)

        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.PENDING)

    def test_owner_can_reject_pending_booking_with_reason(self):
        """Ensure listing owners can reject bookings with a reason."""

        booking = self.create_booking()
        reason = 'The dates are unavailable.'

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.status_url(booking),
            {
                'status': BookingStatus.REJECTED,
                'rejection_reason': reason,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], BookingStatus.REJECTED)
        self.assertEqual(response.data['rejection_reason'], reason)

        booking.refresh_from_db()
        self.assertEqual(booking.rejection_reason, reason)

    def test_owner_cannot_reject_booking_without_reason(self):
        """Ensure rejection without a reason is rejected by the API."""

        booking = self.create_booking()

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.status_url(booking),
            {'status': BookingStatus.REJECTED},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.PENDING)

    def test_renter_can_cancel_own_pending_booking(self):
        """Ensure renters can cancel their own pending bookings."""

        booking = self.create_booking(
            start_date=self.today + timedelta(days=3),
            end_date=self.today + timedelta(days=8),
        )

        self.client.force_authenticate(user=self.renter)

        response = self.client.patch(
            self.status_url(booking),
            {'status': BookingStatus.CANCELLED},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], BookingStatus.CANCELLED)

        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.CANCELLED)
        self.assertEqual(booking.cancelled_by, self.renter)
        self.assertIsNotNone(booking.cancelled_at)

    def test_renter_can_cancel_confirmed_booking(self):
        """Ensure renters can cancel confirmed bookings before the deadline."""

        booking = self.create_booking(
            status=BookingStatus.CONFIRMED,
            start_date=self.today + timedelta(days=3),
            end_date=self.today + timedelta(days=8),
        )

        self.client.force_authenticate(user=self.renter)

        response = self.client.patch(
            self.status_url(booking),
            {'status': BookingStatus.CANCELLED},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], BookingStatus.CANCELLED)

    def test_owner_cannot_cancel_booking(self):
        """Ensure listing owners cannot cancel bookings through the API."""

        booking = self.create_booking()

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.status_url(booking),
            {'status': BookingStatus.CANCELLED},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn('status', response.data)

        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.PENDING)

    def test_owner_can_cancel_confirmed_booking(self):
        """Ensure listing owners can cancel confirmed bookings."""

        booking = self.create_booking(
            status=BookingStatus.CONFIRMED,
            start_date=self.today + timedelta(days=3),
            end_date=self.today + timedelta(days=8),
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.status_url(booking),
            {'status': BookingStatus.CANCELLED},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )
        self.assertEqual(response.data['status'], BookingStatus.CANCELLED)

        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.CANCELLED)
        self.assertEqual(booking.cancelled_by, self.owner)
        self.assertIsNotNone(booking.cancelled_at)

    def test_outsider_cannot_update_booking_status(self):
        """Ensure unrelated users cannot update booking status."""

        booking = self.create_booking()

        self.client.force_authenticate(user=self.outsider)

        response = self.client.patch(
            self.status_url(booking),
            {'status': BookingStatus.CONFIRMED},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_renter_cannot_confirm_booking(self):
        """Ensure renters cannot confirm their own bookings."""

        booking = self.create_booking()

        self.client.force_authenticate(user=self.renter)

        response = self.client.patch(
            self.status_url(booking),
            {'status': BookingStatus.CONFIRMED},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn('user', response.data)

    def test_cannot_cancel_booking_one_day_before_check_in(self):
        """Ensure cancellation is rejected one day before check-in."""

        booking = self.create_booking(
            start_date=self.today + timedelta(days=1),
            end_date=self.today + timedelta(days=5),
        )

        self.client.force_authenticate(user=self.renter)

        response = self.client.patch(
            self.status_url(booking),
            {'status': BookingStatus.CANCELLED},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn('status', response.data)

        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.PENDING)

    def test_cannot_confirm_already_cancelled_booking(self):
        """Ensure a cancelled booking cannot be confirmed afterwards."""

        booking = self.create_booking(
            status=BookingStatus.CANCELLED,
            cancelled_at=timezone.now(),
            cancelled_by=self.renter,
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.status_url(booking),
            {'status': BookingStatus.CONFIRMED},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.CANCELLED)

    def test_cannot_confirm_booking_twice(self):
        """Ensure an already confirmed booking cannot be confirmed again."""

        booking = self.create_booking(
            status=BookingStatus.CONFIRMED,
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.status_url(booking),
            {'status': BookingStatus.CONFIRMED},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_create_booking_rejects_overlapping_dates(self):
        """Ensure the API rejects a booking that overlaps an existing one."""

        self.create_booking()

        self.client.force_authenticate(user=self.renter)

        response = self.client.post(
            self.list_url,
            self.valid_booking_data(),
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn('dates', response.data)

    def test_create_booking_rejects_invalid_date_range(self):
        """Ensure the API rejects an end date earlier than the start date."""

        self.client.force_authenticate(user=self.renter)

        response = self.client.post(
            self.list_url,
            self.valid_booking_data(
                end_date=(self.start_date - timedelta(days=1)).isoformat(),
            ),
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn('end_date', response.data)

    def test_create_booking_rejects_excessive_guest_count(self):
        """Ensure the API rejects more guests than the listing allows."""

        self.client.force_authenticate(user=self.renter)

        response = self.client.post(
            self.list_url,
            self.valid_booking_data(guests_count=4),
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn('guests_count', response.data)

    def test_owner_can_complete_confirmed_booking_on_checkout_date(self):
        """Ensure owner can complete a confirmed booking on checkout date."""

        booking = self.create_booking(
            status=BookingStatus.CONFIRMED,
            start_date=self.today - timedelta(days=5),
            end_date=self.today,
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.status_url(booking),
            {'status': BookingStatus.COMPLETED},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )
        self.assertEqual(response.data['status'], BookingStatus.COMPLETED)

        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.COMPLETED)

    def test_owner_can_complete_booking_after_checkout_date(self):
        """Ensure owner can complete a booking after checkout date."""

        booking = self.create_booking(
            status=BookingStatus.CONFIRMED,
            start_date=self.today - timedelta(days=7),
            end_date=self.today - timedelta(days=2),
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.status_url(booking),
            {'status': BookingStatus.COMPLETED},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.COMPLETED)

    def test_owner_cannot_complete_booking_before_checkout_date(self):
        """Ensure owner cannot complete a booking before checkout date."""

        booking = self.create_booking(
            status=BookingStatus.CONFIRMED,
            start_date=self.today,
            end_date=self.today + timedelta(days=1),
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.status_url(booking),
            {'status': BookingStatus.COMPLETED},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn('status', response.data)

        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.CONFIRMED)

    def test_renter_cannot_complete_booking(self):
        """Ensure renter cannot complete a confirmed booking."""

        booking = self.create_booking(
            status=BookingStatus.CONFIRMED,
            start_date=self.today - timedelta(days=5),
            end_date=self.today,
        )

        self.client.force_authenticate(user=self.renter)

        response = self.client.patch(
            self.status_url(booking),
            {'status': BookingStatus.COMPLETED},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn('user', response.data)

        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.CONFIRMED)

    def test_owner_cannot_complete_pending_booking(self):
        """Ensure only confirmed bookings can be completed."""

        booking = self.create_booking(
            status=BookingStatus.PENDING,
            start_date=self.today - timedelta(days=5),
            end_date=self.today,
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.status_url(booking),
            {'status': BookingStatus.COMPLETED},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn('status', response.data)

        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.PENDING)
