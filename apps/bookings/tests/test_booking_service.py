from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.bookings.choices.booking_status import BookingStatus
from apps.bookings.models import Booking
from apps.bookings.services.booking import create_booking
from apps.listings.choices.estate_type import EstateType
from apps.listings.models import City, District, Land, Listing, Street


User = get_user_model()


class BookingServiceTests(TestCase):
    """Tests for booking creation service."""

    @classmethod
    def setUpTestData(cls):
        """Create users and listing data shared by service tests."""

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
        cls.second_renter = User.objects.create_user(
            username='second_renter',
            email='second@example.com',
            password='StrongPass123!xyz',
        )

        land = Land.objects.create(name='Germany')
        city = City.objects.create(name='Bonn', land=land)
        district = District.objects.create(name='Zentrum', city=city)
        street = Street.objects.create(
            name='Hauptstrasse',
            district=district,
        )

        cls.listing = Listing.objects.create(
            title='Test apartment',
            description='Apartment for testing',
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
        """Prepare valid booking dates for each test."""

        self.start_date = timezone.localdate() + timedelta(days=5)
        self.end_date = timezone.localdate() + timedelta(days=10)

    def create_booking(self, **overrides):
        """Create a booking using the service and default test data."""

        data = {
            'listing': self.listing,
            'renter': self.renter,
            'start_date': self.start_date,
            'end_date': self.end_date,
        }
        data.update(overrides)

        return create_booking(**data)

    def create_existing_booking(self, **overrides):
        """Create an existing booking directly for availability tests."""

        data = {
            'listing': self.listing,
            'renter': self.renter,
            'start_date': self.start_date,
            'end_date': self.end_date,
            'price_per_night': Decimal('100.00'),
            'status': BookingStatus.PENDING,
        }
        data.update(overrides)

        return Booking.objects.create(**data)

    def test_creates_booking_with_pending_status(self):
        """Ensure a new booking is created with pending status."""

        booking = self.create_booking()

        self.assertEqual(booking.status, BookingStatus.PENDING)
        self.assertEqual(booking.listing, self.listing)
        self.assertEqual(booking.renter, self.renter)

    def test_saves_current_listing_price(self):
        """Ensure the current listing price is saved in the booking."""

        booking = self.create_booking()

        self.assertEqual(
            booking.price_per_night,
            Decimal('120.00'),
        )

    def test_rejects_inactive_listing(self):
        """Ensure inactive listings cannot be booked."""

        self.listing.is_active = False
        self.listing.save()

        with self.assertRaises(ValidationError):
            self.create_booking()

    def test_rejects_owners_own_listing(self):
        """Ensure a listing owner cannot book their own listing."""

        with self.assertRaises(ValidationError):
            self.create_booking(renter=self.owner)

    def test_rejects_overlapping_pending_booking(self):
        """Ensure pending bookings block overlapping dates."""

        self.create_existing_booking()

        with self.assertRaises(ValidationError):
            self.create_booking(renter=self.second_renter)

    def test_rejects_overlapping_confirmed_booking(self):
        """Ensure confirmed bookings block overlapping dates."""

        self.create_existing_booking(status=BookingStatus.CONFIRMED)

        with self.assertRaises(ValidationError):
            self.create_booking(renter=self.second_renter)

    def test_allows_booking_on_checkout_date(self):
        """Ensure a new booking can start on the previous checkout date."""

        self.create_existing_booking(
            start_date=self.start_date - timedelta(days=5),
            end_date=self.start_date,
        )

        booking = self.create_booking(
            renter=self.second_renter,
            start_date=self.start_date,
            end_date=self.end_date,
        )

        self.assertIsNotNone(booking.pk)

    def test_allows_booking_after_previous_checkout(self):
        """Ensure a new booking can start after an existing booking ends."""

        self.create_existing_booking(
            start_date=self.start_date - timedelta(days=6),
            end_date=self.start_date - timedelta(days=1),
        )

        booking = self.create_booking(renter=self.second_renter)

        self.assertIsNotNone(booking.pk)

    def test_rejected_booking_does_not_block_dates(self):
        """Ensure rejected bookings do not block date availability."""

        self.create_existing_booking(
            status=BookingStatus.REJECTED,
            rejection_reason='Dates are unavailable.',
        )

        booking = self.create_booking(renter=self.second_renter)

        self.assertIsNotNone(booking.pk)

    def test_cancelled_booking_does_not_block_dates(self):
        """Ensure cancelled bookings do not block date availability."""

        self.create_existing_booking(
            status=BookingStatus.CANCELLED,
            cancelled_at=timezone.now(),
            cancelled_by=self.renter,
        )

        booking = self.create_booking(renter=self.second_renter)

        self.assertIsNotNone(booking.pk)

    def test_completed_booking_does_not_block_dates(self):
        """Ensure completed bookings do not block date availability."""

        self.create_existing_booking(status=BookingStatus.COMPLETED)

        booking = self.create_booking(renter=self.second_renter)

        self.assertIsNotNone(booking.pk)

    def test_allows_non_overlapping_booking_for_same_listing(self):
        """Ensure separate date ranges can be booked for one listing."""

        self.create_existing_booking(
            start_date=self.start_date - timedelta(days=5),
            end_date=self.start_date,
        )

        booking = self.create_booking(
            renter=self.second_renter,
            start_date=self.end_date,
            end_date=self.end_date + timedelta(days=5),
        )

        self.assertIsNotNone(booking.pk)