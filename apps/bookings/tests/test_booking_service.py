from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.bookings.choices.booking_status import BookingStatus
from apps.bookings.models import Booking
from apps.bookings.services.booking import (
    create_booking,
    update_booking_status,
)
from apps.listings.choices.estate_type import EstateType
from apps.listings.models import City, District, Land, Listing, Street

from apps.bookings.constants import (
    MAX_BOOKING_ADVANCE_DAYS,
    MAX_BOOKING_DURATION_NIGHTS,
)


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
            'guests_count': 1,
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
            'guests_count': 1,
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

    def test_creates_booking_with_guests_below_maximum(self):
        """Ensure a booking can be created with fewer guests than allowed."""

        booking = self.create_booking(guests_count=2)

        self.assertEqual(booking.guests_count, 2)

    def test_creates_booking_with_guests_at_maximum(self):
        """Ensure a booking can be created with the maximum allowed guests."""

        booking = self.create_booking(guests_count=3)

        self.assertEqual(booking.guests_count, 3)

    def test_rejects_booking_with_guests_above_maximum(self):
        """Ensure a booking cannot exceed the listing guest capacity."""

        with self.assertRaises(ValidationError) as context:
            self.create_booking(guests_count=4)

        self.assertIn('guests_count', context.exception.message_dict)

    def test_saves_guests_count(self):
        """Ensure the requested number of guests is saved in the booking."""

        booking = self.create_booking(guests_count=2)

        saved_booking = Booking.objects.get(pk=booking.pk)

        self.assertEqual(saved_booking.guests_count, 2)

    def test_allows_booking_at_max_advance_limit(self):
        """Allow booking exactly 365 days in advance."""

        start_date = timezone.localdate() + timedelta(
            days=MAX_BOOKING_ADVANCE_DAYS
        )

        booking = self.create_booking(
            start_date=start_date,
            end_date=start_date + timedelta(days=1),
        )

        self.assertIsNotNone(booking.pk)

    def test_rejects_booking_beyond_max_advance_limit(self):
        """Reject booking more than 365 days in advance."""

        start_date = timezone.localdate() + timedelta(
            days=MAX_BOOKING_ADVANCE_DAYS + 1
        )

        with self.assertRaises(ValidationError) as context:
            self.create_booking(
                start_date=start_date,
                end_date=start_date + timedelta(days=1),
            )

        self.assertIn('start_date', context.exception.message_dict)

    def test_allows_booking_at_max_duration(self):
        """Allow booking for exactly 30 nights."""

        start_date = timezone.localdate() + timedelta(days=5)

        booking = self.create_booking(
            start_date=start_date,
            end_date=start_date + timedelta(
                days=MAX_BOOKING_DURATION_NIGHTS
            ),
        )

        self.assertIsNotNone(booking.pk)

    def test_rejects_booking_beyond_max_duration(self):
        """Reject booking for more than 30 nights."""

        start_date = timezone.localdate() + timedelta(days=5)

        with self.assertRaises(ValidationError) as context:
            self.create_booking(
                start_date=start_date,
                end_date=start_date + timedelta(
                    days=MAX_BOOKING_DURATION_NIGHTS + 1
                ),
            )

        self.assertIn('end_date', context.exception.message_dict)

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

    def test_owner_can_confirm_pending_booking(self):
        """Ensure the listing owner can confirm a pending booking."""

        booking = self.create_existing_booking()

        updated_booking = update_booking_status(
            booking=booking,
            user=self.owner,
            status=BookingStatus.CONFIRMED,
        )

        self.assertEqual(updated_booking.status, BookingStatus.CONFIRMED)

    def test_owner_can_reject_pending_booking_with_reason(self):
        """Ensure the listing owner can reject a booking with a reason."""

        booking = self.create_existing_booking()
        reason = 'The dates are unavailable.'

        updated_booking = update_booking_status(
            booking=booking,
            user=self.owner,
            status=BookingStatus.REJECTED,
            rejection_reason=reason,
        )

        self.assertEqual(updated_booking.status, BookingStatus.REJECTED)
        self.assertEqual(updated_booking.rejection_reason, reason)

    def test_owner_cannot_reject_booking_without_reason(self):
        """Ensure rejection requires a reason."""

        booking = self.create_existing_booking()

        with self.assertRaises(ValidationError):
            update_booking_status(
                booking=booking,
                user=self.owner,
                status=BookingStatus.REJECTED,
            )

    def test_renter_cannot_confirm_booking(self):
        """Ensure the renter cannot confirm their own booking."""

        booking = self.create_existing_booking()

        with self.assertRaises(ValidationError):
            update_booking_status(
                booking=booking,
                user=self.renter,
                status=BookingStatus.CONFIRMED,
            )

    def test_unrelated_user_cannot_confirm_booking(self):
        """Ensure an unrelated user cannot confirm a booking."""

        booking = self.create_existing_booking()

        with self.assertRaises(ValidationError):
            update_booking_status(
                booking=booking,
                user=self.second_renter,
                status=BookingStatus.CONFIRMED,
            )

    def test_renter_can_cancel_pending_booking(self):
        """Ensure the renter can cancel a pending booking."""

        booking = self.create_existing_booking()

        updated_booking = update_booking_status(
            booking=booking,
            user=self.renter,
            status=BookingStatus.CANCELLED,
        )

        self.assertEqual(updated_booking.status, BookingStatus.CANCELLED)
        self.assertIsNotNone(updated_booking.cancelled_at)
        self.assertEqual(updated_booking.cancelled_by, self.renter)

    def test_renter_can_cancel_booking_exactly_two_days_before_check_in(self):
        """Ensure cancellation is allowed exactly two days before check-in."""

        start_date = timezone.localdate() + timedelta(days=2)

        booking = self.create_existing_booking(
            start_date=start_date,
            end_date=start_date + timedelta(days=5),
        )

        updated_booking = update_booking_status(
            booking=booking,
            user=self.renter,
            status=BookingStatus.CANCELLED,
        )

        self.assertEqual(updated_booking.status, BookingStatus.CANCELLED)
        self.assertEqual(updated_booking.cancelled_by, self.renter)

    def test_renter_cannot_cancel_booking_one_day_before_check_in(self):
        """Ensure cancellation is rejected one day before check-in."""

        start_date = timezone.localdate() + timedelta(days=1)

        booking = self.create_existing_booking(
            start_date=start_date,
            end_date=start_date + timedelta(days=5),
        )

        with self.assertRaises(ValidationError):
            update_booking_status(
                booking=booking,
                user=self.renter,
                status=BookingStatus.CANCELLED,
            )

    def test_owner_can_cancel_confirmed_booking(self):
        """Ensure the listing owner can cancel a confirmed booking."""

        booking = self.create_existing_booking(
            status=BookingStatus.CONFIRMED,
        )

        updated_booking = update_booking_status(
            booking=booking,
            user=self.owner,
            status=BookingStatus.CANCELLED,
        )

        self.assertEqual(updated_booking.status, BookingStatus.CANCELLED)
        self.assertIsNotNone(updated_booking.cancelled_at)
        self.assertEqual(updated_booking.cancelled_by, self.owner)

    def test_unrelated_user_cannot_cancel_booking(self):
        """Ensure an unrelated user cannot cancel a booking."""

        booking = self.create_existing_booking()

        with self.assertRaises(ValidationError):
            update_booking_status(
                booking=booking,
                user=self.second_renter,
                status=BookingStatus.CANCELLED,
            )

    def test_confirmed_booking_cannot_be_rejected(self):
        """Ensure a confirmed booking cannot be rejected."""

        booking = self.create_existing_booking(
            status=BookingStatus.CONFIRMED,
        )

        with self.assertRaises(ValidationError):
            update_booking_status(
                booking=booking,
                user=self.owner,
                status=BookingStatus.REJECTED,
                rejection_reason='Not available.',
            )

    def test_cancelled_booking_cannot_be_confirmed(self):
        """Ensure a cancelled booking cannot be confirmed."""

        booking = self.create_existing_booking(
            status=BookingStatus.CANCELLED,
            cancelled_at=timezone.now(),
            cancelled_by=self.renter,
        )

        with self.assertRaises(ValidationError):
            update_booking_status(
                booking=booking,
                user=self.owner,
                status=BookingStatus.CONFIRMED,
            )

    def test_confirmed_booking_cannot_be_cancelled_on_start_date(self):
        """Ensure a confirmed booking cannot be cancelled on its start date."""

        booking = self.create_existing_booking(
            status=BookingStatus.CONFIRMED,
            start_date=timezone.localdate(),
            end_date=timezone.localdate() + timedelta(days=5),
        )

        with self.assertRaises(ValidationError):
            update_booking_status(
                booking=booking,
                user=self.renter,
                status=BookingStatus.CANCELLED,
            )

    def test_confirmed_booking_cannot_be_cancelled_after_start_date(self):
        """Ensure a confirmed booking cannot be cancelled after its start date."""

        booking = self.create_existing_booking(
            status=BookingStatus.CONFIRMED,
            start_date=timezone.localdate() - timedelta(days=1),
            end_date=timezone.localdate() + timedelta(days=4),
        )

        with self.assertRaises(ValidationError):
            update_booking_status(
                booking=booking,
                user=self.renter,
                status=BookingStatus.CANCELLED,
            )

    def test_rejects_partial_overlap_at_start(self):
        """Reject a booking that starts before an existing booking ends."""
        self.create_existing_booking()

        with self.assertRaises(ValidationError):
            self.create_booking(
                renter=self.second_renter,
                start_date=self.start_date - timedelta(days=2),
                end_date=self.start_date + timedelta(days=2),
            )

    def test_rejects_partial_overlap_at_end(self):
        """Reject a booking that starts during an existing booking."""
        self.create_existing_booking()

        with self.assertRaises(ValidationError):
            self.create_booking(
                renter=self.second_renter,
                start_date=self.end_date - timedelta(days=2),
                end_date=self.end_date + timedelta(days=2),
            )

    def test_rejects_booking_inside_existing_booking(self):
        """Reject a booking whose dates are fully inside an existing booking."""
        self.create_existing_booking()

        with self.assertRaises(ValidationError):
            self.create_booking(
                renter=self.second_renter,
                start_date=self.start_date + timedelta(days=1),
                end_date=self.end_date - timedelta(days=1),
            )

    def test_rejects_booking_covering_existing_booking(self):
        """Reject a booking that fully covers an existing booking."""
        self.create_existing_booking()

        with self.assertRaises(ValidationError):
            self.create_booking(
                renter=self.second_renter,
                start_date=self.start_date - timedelta(days=2),
                end_date=self.end_date + timedelta(days=2),
            )