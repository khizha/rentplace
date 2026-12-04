
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIRequestFactory

from apps.bookings.choices.booking_status import BookingStatus
from apps.bookings.models import Booking
from apps.bookings.serializers.booking import (
    BookingCreateSerializer,
    BookingDetailSerializer,
    BookingListSerializer,
    BookingStatusUpdateSerializer,
)
from apps.listings.choices.estate_type import EstateType
from apps.listings.models import (
    City,
    District,
    Land,
    Listing,
    Street,
)

from apps.bookings.constants import (
    MAX_BOOKING_ADVANCE_DAYS,
    MAX_BOOKING_DURATION_NIGHTS,
)


User = get_user_model()


class BookingCreateSerializerTests(TestCase):
    """Tests for booking creation serializer validation and creation."""

    def setUp(self):
        """Create users, a listing and an authenticated request."""
        self.owner = User.objects.create_user(
            username='owner',
            email='owner@example.com',
            password='StrongPass123!xyz',
        )
        self.renter = User.objects.create_user(
            username='renter',
            email='renter@example.com',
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
            title='Test apartment',
            description='Apartment for testing',
            street=street,
            house_number='10',
            price_per_night=Decimal('120.00'),
            rooms=2,
            beds=2,
            bathrooms=1,
            estate_type=EstateType.APARTMENT,
            owner=self.owner,
            max_guests=3,
        )

        self.request = APIRequestFactory().post('/')
        self.request.user = self.renter

        self.valid_data = {
            'listing': self.listing.pk,
            'start_date': timezone.localdate() + timedelta(days=5),
            'end_date': timezone.localdate() + timedelta(days=10),
            'guests_count': 1,
        }

    def get_serializer(self, data=None):
        """Return a booking creation serializer with the current user context."""
        return BookingCreateSerializer(
            data=data or self.valid_data,
            context={'request': self.request},
        )

    def test_create_booking_assigns_current_user_as_renter(self):
        """Ensure the current authenticated user is assigned as renter."""
        serializer = self.get_serializer()

        self.assertTrue(serializer.is_valid(), serializer.errors)
        booking = serializer.save()

        self.assertEqual(booking.renter, self.renter)

    def test_create_booking_uses_current_listing_price(self):
        """Ensure the booking stores the listing price at creation time."""
        serializer = self.get_serializer()

        self.assertTrue(serializer.is_valid(), serializer.errors)
        booking = serializer.save()

        self.assertEqual(
            booking.price_per_night,
            Decimal('120.00'),
        )

    def test_create_booking_rejects_start_date_in_the_past(self):
        """Ensure a booking cannot start in the past."""
        data = {
            **self.valid_data,
            'start_date': timezone.localdate() - timedelta(days=1),
        }
        serializer = self.get_serializer(data)

        self.assertFalse(serializer.is_valid())
        self.assertIn('start_date', serializer.errors)

    def test_create_booking_rejects_end_date_not_after_start_date(self):
        """Ensure the end date must be later than the start date."""
        start_date = timezone.localdate() + timedelta(days=5)
        data = {
            **self.valid_data,
            'start_date': start_date,
            'end_date': start_date,
        }
        serializer = self.get_serializer(data)

        self.assertFalse(serializer.is_valid())
        self.assertIn('end_date', serializer.errors)

    def test_create_booking_rejects_inactive_listing(self):
        """Ensure a booking cannot be created for an inactive listing."""
        self.listing.is_active = False
        self.listing.save()

        serializer = self.get_serializer()

        self.assertFalse(serializer.is_valid())
        self.assertIn('listing', serializer.errors)

    def test_create_booking_rejects_owners_own_listing(self):
        """Ensure a listing owner cannot book their own listing."""
        self.request.user = self.owner
        serializer = self.get_serializer()

        self.assertFalse(serializer.is_valid())
        self.assertIn('listing', serializer.errors)

    def test_create_booking_accepts_guests_at_listing_maximum(self):
        """Ensure the serializer accepts the maximum guest capacity."""

        data = {
            **self.valid_data,
            'guests_count': self.listing.max_guests,
        }
        serializer = self.get_serializer(data)

        self.assertTrue(serializer.is_valid(), serializer.errors)
        booking = serializer.save()

        self.assertEqual(booking.guests_count, self.listing.max_guests)

    def test_create_booking_rejects_guests_above_listing_maximum(self):
        """Ensure the serializer rejects more guests than the listing allows."""

        data = {
            **self.valid_data,
            'guests_count': self.listing.max_guests + 1,
        }
        serializer = self.get_serializer(data)

        self.assertFalse(serializer.is_valid())
        self.assertIn('guests_count', serializer.errors)

    def test_create_booking_saves_guests_count(self):
        """Ensure the serializer saves the requested number of guests."""

        data = {
            **self.valid_data,
            'guests_count': 2,
        }
        serializer = self.get_serializer(data)

        self.assertTrue(serializer.is_valid(), serializer.errors)
        booking = serializer.save()

        self.assertEqual(booking.guests_count, 2)

    def test_create_booking_accepts_max_advance_limit(self):
        """Ensure booking is allowed exactly 365 days in advance."""

        start_date = timezone.localdate() + timedelta(
            days=MAX_BOOKING_ADVANCE_DAYS
        )
        data = {
            **self.valid_data,
            'start_date': start_date,
            'end_date': start_date + timedelta(days=1),
        }
        serializer = self.get_serializer(data)

        self.assertTrue(serializer.is_valid(), serializer.errors)
        booking = serializer.save()

        self.assertEqual(booking.start_date, start_date)

    def test_create_booking_rejects_exceeding_max_advance_limit(self):
        """Ensure booking is rejected more than 365 days in advance."""

        start_date = timezone.localdate() + timedelta(
            days=MAX_BOOKING_ADVANCE_DAYS + 1
        )
        data = {
            **self.valid_data,
            'start_date': start_date,
            'end_date': start_date + timedelta(days=1),
        }
        serializer = self.get_serializer(data)

        self.assertFalse(serializer.is_valid())
        self.assertIn('start_date', serializer.errors)

    def test_create_booking_accepts_max_duration(self):
        """Ensure booking is allowed for exactly 30 nights."""

        start_date = timezone.localdate() + timedelta(days=5)
        data = {
            **self.valid_data,
            'start_date': start_date,
            'end_date': start_date + timedelta(
                days=MAX_BOOKING_DURATION_NIGHTS
            ),
        }
        serializer = self.get_serializer(data)

        self.assertTrue(serializer.is_valid(), serializer.errors)
        booking = serializer.save()

        self.assertEqual(
            (booking.end_date - booking.start_date).days,
            MAX_BOOKING_DURATION_NIGHTS,
        )

    def test_create_booking_rejects_exceeding_max_duration(self):
        """Ensure booking is rejected for more than 30 nights."""

        start_date = timezone.localdate() + timedelta(days=5)
        data = {
            **self.valid_data,
            'start_date': start_date,
            'end_date': start_date + timedelta(
                days=MAX_BOOKING_DURATION_NIGHTS + 1
            ),
        }
        serializer = self.get_serializer(data)

        self.assertFalse(serializer.is_valid())
        self.assertIn('end_date', serializer.errors)

    def test_renter_field_is_not_available_for_client_input(self):
        """Ensure the renter is assigned by the serializer, not client input."""
        data = {
            **self.valid_data,
            'renter': self.owner.pk,
        }
        serializer = self.get_serializer(data)

        self.assertTrue(serializer.is_valid(), serializer.errors)
        booking = serializer.save()

        self.assertEqual(booking.renter, self.renter)


class BookingListSerializerTests(TestCase):
    """Tests for booking list serializer representation."""

    def setUp(self):
        """Create a booking for list serializer tests."""
        self.owner = User.objects.create_user(
            username='owner',
            email='owner@example.com',
            password='StrongPass123!xyz',
        )
        self.renter = User.objects.create_user(
            username='renter',
            email='renter@example.com',
            password='StrongPass123!xyz',
        )

        land = Land.objects.create(name='Germany')
        city = City.objects.create(name='Bonn', land=land)
        district = District.objects.create(name='Center', city=city)
        street = Street.objects.create(
            name='Main Street',
            district=district,
        )

        listing = Listing.objects.create(
            title='Test apartment',
            description='Apartment for testing',
            street=street,
            house_number='10',
            price_per_night=Decimal('120.00'),
            rooms=2,
            beds=2,
            bathrooms=1,
            estate_type=EstateType.APARTMENT,
            owner=self.owner,
            max_guests=3,
        )

        self.booking = Booking.objects.create(
            listing=listing,
            renter=self.renter,
            start_date=timezone.localdate() + timedelta(days=5),
            end_date=timezone.localdate() + timedelta(days=10),
            price_per_night=Decimal('100.00'),
            guests_count=1,
        )

    def test_serializer_returns_expected_booking_fields(self):
        """Ensure the list serializer returns all expected fields."""
        data = BookingListSerializer(self.booking).data

        self.assertEqual(
            set(data.keys()),
            {
                'id',
                'listing',
                'renter',
                'start_date',
                'end_date',
                'price_per_night',
                'guests_count',
                'status',
            },
        )

    def test_serializer_returns_booking_price_snapshot(self):
        """Ensure the list serializer returns the stored booking price."""
        data = BookingListSerializer(self.booking).data

        self.assertEqual(
            data['price_per_night'],
            '100.00',
        )

    def test_all_list_serializer_fields_are_read_only(self):
        """Ensure every booking list field is read-only."""
        serializer = BookingListSerializer()

        for field in serializer.fields.values():
            self.assertTrue(field.read_only)


class BookingDetailSerializerTests(TestCase):
    """Tests for booking detail serializer representation."""

    def setUp(self):
        """Create a booking with cancellation-related fields available."""
        self.owner = User.objects.create_user(
            username='owner',
            email='owner@example.com',
            password='StrongPass123!xyz',
        )
        self.renter = User.objects.create_user(
            username='renter',
            email='renter@example.com',
            password='StrongPass123!xyz',
        )

        land = Land.objects.create(name='Germany')
        city = City.objects.create(name='Bonn', land=land)
        district = District.objects.create(name='Center', city=city)
        street = Street.objects.create(
            name='Main Street',
            district=district,
        )

        listing = Listing.objects.create(
            title='Test apartment',
            description='Apartment for testing',
            street=street,
            house_number='10',
            price_per_night=Decimal('120.00'),
            rooms=2,
            beds=2,
            bathrooms=1,
            estate_type=EstateType.APARTMENT,
            owner=self.owner,
            max_guests=3,
        )

        self.booking = Booking.objects.create(
            listing=listing,
            renter=self.renter,
            start_date=timezone.localdate() + timedelta(days=5),
            end_date=timezone.localdate() + timedelta(days=10),
            price_per_night=Decimal('100.00'),
            guests_count=1,
        )

    def test_serializer_returns_all_booking_model_fields(self):
        """Ensure the detail serializer includes every booking model field."""
        data = BookingDetailSerializer(self.booking).data

        expected_fields = {
            field.name
            for field in Booking._meta.fields
        }

        self.assertEqual(set(data.keys()), expected_fields)

    def test_serializer_includes_cancellation_and_rejection_fields(self):
        """Ensure the detail serializer includes the new booking model fields."""
        data = BookingDetailSerializer(self.booking).data

        self.assertIn('cancelled_at', data)
        self.assertIn('cancelled_by', data)
        self.assertIn('rejection_reason', data)

    def test_all_detail_serializer_fields_are_read_only(self):
        """Ensure every booking detail field is read-only."""
        serializer = BookingDetailSerializer()

        for field in serializer.fields.values():
            self.assertTrue(field.read_only)


class BookingStatusUpdateSerializerTests(TestCase):
    """Tests for booking confirmation and rejection serializer."""

    def setUp(self):
        """Create users, listing, booking and request for status update tests."""

        self.owner = User.objects.create_user(
            username='owner',
            email='owner@example.com',
            password='StrongPass123!xyz',
        )
        self.renter = User.objects.create_user(
            username='renter',
            email='renter@example.com',
            password='StrongPass123!xyz',
        )

        land = Land.objects.create(name='Germany')
        city = City.objects.create(name='Bonn', land=land)
        district = District.objects.create(name='Center', city=city)
        street = Street.objects.create(
            name='Main Street',
            district=district,
        )

        listing = Listing.objects.create(
            title='Test apartment',
            description='Apartment for testing',
            street=street,
            house_number='10',
            price_per_night=Decimal('120.00'),
            rooms=2,
            beds=2,
            bathrooms=1,
            estate_type=EstateType.APARTMENT,
            owner=self.owner,
            max_guests=3,
        )

        self.booking = Booking.objects.create(
            listing=listing,
            renter=self.renter,
            start_date=timezone.localdate() + timedelta(days=5),
            end_date=timezone.localdate() + timedelta(days=10),
            price_per_night=Decimal('100.00'),
            guests_count=1,
        )

        self.request = APIRequestFactory().patch('/')
        self.request.user = self.owner

    def get_serializer(self, data):
        """Return a status update serializer with the current request context."""

        return BookingStatusUpdateSerializer(
            instance=self.booking,
            data=data,
            context={'request': self.request},
        )


    def test_serializer_accepts_confirmation(self):
        """Ensure a pending booking can be submitted for confirmation."""
        serializer = BookingStatusUpdateSerializer(
            data={'status': BookingStatus.CONFIRMED},
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_serializer_accepts_rejection_with_reason(self):
        """Ensure rejection is accepted when a reason is provided."""
        serializer = BookingStatusUpdateSerializer(
            data={
                'status': BookingStatus.REJECTED,
                'rejection_reason': 'The dates are unavailable.',
            },
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_serializer_rejects_rejection_without_reason(self):
        """Ensure rejection requires a non-empty reason."""
        serializer = BookingStatusUpdateSerializer(
            data={'status': BookingStatus.REJECTED},
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn('rejection_reason', serializer.errors)

    def test_serializer_rejects_blank_rejection_reason(self):
        """Ensure a whitespace-only rejection reason is rejected."""
        serializer = BookingStatusUpdateSerializer(
            data={
                'status': BookingStatus.REJECTED,
                'rejection_reason': '   ',
            },
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn('rejection_reason', serializer.errors)

    def test_serializer_strips_rejection_reason_whitespace(self):
        """Ensure surrounding whitespace is removed from a rejection reason."""
        serializer = BookingStatusUpdateSerializer(
            data={
                'status': BookingStatus.REJECTED,
                'rejection_reason': '  Dates unavailable.  ',
            },
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(
            serializer.validated_data['rejection_reason'],
            'Dates unavailable.',
        )

    def test_serializer_rejects_reason_for_confirmation(self):
        """Ensure a rejection reason cannot be supplied for confirmation."""
        serializer = BookingStatusUpdateSerializer(
            data={
                'status': BookingStatus.CONFIRMED,
                'rejection_reason': 'Dates unavailable.',
            },
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn('rejection_reason', serializer.errors)

    def test_serializer_rejects_cancelled_status(self):
        """Ensure cancellation cannot be performed through the status serializer."""
        serializer = BookingStatusUpdateSerializer(
            data={'status': BookingStatus.CANCELLED},
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn('status', serializer.errors)

    def test_serializer_rejects_completed_status(self):
        """Ensure completion cannot be performed through the status serializer."""
        serializer = BookingStatusUpdateSerializer(
            data={'status': BookingStatus.COMPLETED},
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn('status', serializer.errors)

    def test_serializer_confirms_booking_through_service(self):
        """Ensure the serializer confirms a booking through the service."""

        serializer = self.get_serializer({
            'status': BookingStatus.CONFIRMED,
        })

        self.assertTrue(serializer.is_valid(), serializer.errors)
        booking = serializer.save()

        self.assertEqual(booking.status, BookingStatus.CONFIRMED)

    def test_serializer_rejects_booking_through_service(self):
        """Ensure the serializer rejects a booking through the service."""

        reason = 'The dates are unavailable.'

        serializer = self.get_serializer({
            'status': BookingStatus.REJECTED,
            'rejection_reason': reason,
        })

        self.assertTrue(serializer.is_valid(), serializer.errors)
        booking = serializer.save()

        self.assertEqual(booking.status, BookingStatus.REJECTED)
        self.assertEqual(booking.rejection_reason, reason)
