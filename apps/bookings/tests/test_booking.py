from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.bookings.choices.booking_status import BookingStatus
from apps.bookings.models import Booking
from apps.listings.choices.estate_type import EstateType
from apps.listings.models import City, District, Land, Listing, Street


User = get_user_model()


class BookingModelTests(TestCase):
    """Tests for Booking model validation and business rules."""

    @classmethod
    def setUpTestData(cls):
        """Create shared users and listing-related objects."""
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

        cls.land = Land.objects.create(name='Germany')
        cls.city = City.objects.create(name='Bonn', land=cls.land)
        cls.district = District.objects.create(
            name='Zentrum',
            city=cls.city,
        )
        cls.street = Street.objects.create(
            name='Hauptstrasse',
            district=cls.district,
        )

        cls.listing = Listing.objects.create(
            title='Test apartment',
            description='Apartment for testing',
            street=cls.street,
            house_number='10',
            price_per_night=Decimal('100.00'),
            rooms=2,
            beds=2,
            bathrooms=1,
            estate_type=EstateType.APARTMENT,
            owner=cls.owner,
            max_guests=3,
        )

    def get_valid_booking_data(self, **overrides):
        """Return valid data for creating a booking."""
        data = {
            'start_date': timezone.localdate() + timedelta(days=5),
            'end_date': timezone.localdate() + timedelta(days=10),
            'guests_count': 2,
            'price_per_night': Decimal('100.00'),
            'status': BookingStatus.PENDING,
            'listing': self.listing,
            'renter': self.renter,
        }
        data.update(overrides)
        return data

    def test_valid_pending_booking_passes_validation(self):
        """Ensure a valid pending booking passes model validation."""
        booking = Booking(**self.get_valid_booking_data())

        booking.full_clean()

    def test_booking_cannot_start_in_the_past(self):
        """Ensure a booking cannot have a start date in the past."""
        booking = Booking(
            **self.get_valid_booking_data(
                start_date=timezone.localdate() - timedelta(days=1),
            )
        )

        with self.assertRaises(ValidationError) as context:
            booking.full_clean()

        self.assertIn('start_date', context.exception.message_dict)

    def test_booking_end_date_must_be_after_start_date(self):
        """Ensure the end date must be later than the start date."""
        start_date = timezone.localdate() + timedelta(days=5)
        booking = Booking(
            **self.get_valid_booking_data(
                start_date=start_date,
                end_date=start_date,
            )
        )

        with self.assertRaises(ValidationError) as context:
            booking.full_clean()

        self.assertIn('end_date', context.exception.message_dict)

    def test_user_cannot_book_own_listing(self):
        """Ensure a listing owner cannot book their own listing."""
        booking = Booking(
            **self.get_valid_booking_data(renter=self.owner)
        )

        with self.assertRaises(ValidationError) as context:
            booking.full_clean()

        self.assertIn('renter', context.exception.message_dict)

    def test_rejected_booking_requires_rejection_reason(self):
        """Ensure a rejected booking must have a rejection reason."""
        booking = Booking(
            **self.get_valid_booking_data(
                status=BookingStatus.REJECTED,
            )
        )

        with self.assertRaises(ValidationError) as context:
            booking.full_clean()

        self.assertIn('rejection_reason', context.exception.message_dict)

    def test_rejection_reason_is_not_allowed_for_other_statuses(self):
        """Ensure a rejection reason is only allowed for rejected bookings."""
        booking = Booking(
            **self.get_valid_booking_data(
                rejection_reason='Not available',
            )
        )

        with self.assertRaises(ValidationError) as context:
            booking.full_clean()

        self.assertIn('rejection_reason', context.exception.message_dict)

    def test_cancelled_booking_requires_cancellation_date(self):
        """Ensure a cancelled booking must have a cancellation date."""
        booking = Booking(
            **self.get_valid_booking_data(
                status=BookingStatus.CANCELLED,
                cancelled_by=self.renter,
            )
        )

        with self.assertRaises(ValidationError) as context:
            booking.full_clean()

        self.assertIn('cancelled_at', context.exception.message_dict)

    def test_cancelled_booking_requires_cancellation_user(self):
        """Ensure a cancelled booking must identify who cancelled it."""
        booking = Booking(
            **self.get_valid_booking_data(
                status=BookingStatus.CANCELLED,
                cancelled_at=timezone.now(),
            )
        )

        with self.assertRaises(ValidationError) as context:
            booking.full_clean()

        self.assertIn('cancelled_by', context.exception.message_dict)

    def test_valid_cancelled_booking_passes_validation(self):
        """Ensure a cancelled booking with complete cancellation data is valid."""
        booking = Booking(
            **self.get_valid_booking_data(
                status=BookingStatus.CANCELLED,
                cancelled_at=timezone.now(),
                cancelled_by=self.renter,
            )
        )

        booking.full_clean()

    def test_cancellation_data_is_not_allowed_for_other_statuses(self):
        """Ensure cancellation data is only allowed for cancelled bookings."""
        booking = Booking(
            **self.get_valid_booking_data(
                cancelled_at=timezone.now(),
                cancelled_by=self.renter,
            )
        )

        with self.assertRaises(ValidationError) as context:
            booking.full_clean()

        self.assertIn('cancelled_at', context.exception.message_dict)

    def test_booking_price_must_be_positive(self):
        """Ensure the booking price must be greater than zero."""
        booking = Booking(
            **self.get_valid_booking_data(
                price_per_night=Decimal('0.00'),
            )
        )

        with self.assertRaises(ValidationError) as context:
            booking.full_clean()

        self.assertIn('price_per_night', context.exception.message_dict)

    def test_completed_booking_passes_validation(self):
        """Ensure a completed booking without cancellation data is valid."""
        booking = Booking(
            **self.get_valid_booking_data(
                status=BookingStatus.COMPLETED,
            )
        )

        booking.full_clean()
