
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIRequestFactory

from apps.bookings.choices.booking_status import BookingStatus
from apps.bookings.models import Booking
from apps.listings.choices.estate_type import EstateType
from apps.listings.models import (
    City,
    District,
    Land,
    Listing,
    Street,
)
from apps.reviews.models import Review
from apps.reviews.serializers.review import (
    ReviewCreateSerializer,
    ReviewListSerializer,
)


User = get_user_model()


class ReviewCreateSerializerTests(TestCase):
    """Tests for review creation serializer validation and creation."""

    def setUp(self):
        """Create users, listing, completed booking and request."""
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
        self.other_user = User.objects.create_user(
            username='other',
            email='other@example.com',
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

        today = timezone.localdate()

        self.booking = Booking.objects.create(
            listing=self.listing,
            renter=self.renter,
            start_date=today - timedelta(days=10),
            end_date=today - timedelta(days=5),
            price_per_night=Decimal('120.00'),
            guests_count=1,
            status=BookingStatus.COMPLETED,
        )

        self.request = APIRequestFactory().post('/')
        self.request.user = self.renter

        self.valid_data = {
            'rating': 5,
            'comment': 'Excellent apartment.',
        }

    def get_serializer(self, data=None, booking=None):
        """Return a review serializer with booking and request context."""
        return ReviewCreateSerializer(
            data=data or self.valid_data,
            context={
                'booking': booking or self.booking,
                'request': self.request,
            },
        )

    def test_create_review_for_completed_booking(self):
        """Ensure a renter can review a completed booking."""
        serializer = self.get_serializer()

        self.assertTrue(serializer.is_valid(), serializer.errors)
        review = serializer.save()

        self.assertEqual(review.booking, self.booking)
        self.assertEqual(review.rating, 5)
        self.assertEqual(review.comment, 'Excellent apartment.')

    def test_create_review_assigns_booking_from_context(self):
        """Ensure the booking is assigned from serializer context."""
        serializer = self.get_serializer()

        self.assertTrue(serializer.is_valid(), serializer.errors)
        review = serializer.save()

        self.assertEqual(review.booking_id, self.booking.pk)

    def test_reject_review_for_another_users_booking(self):
        """Ensure a user cannot review another renter's booking."""
        self.request.user = self.other_user
        serializer = self.get_serializer()

        self.assertFalse(serializer.is_valid())
        self.assertIn('non_field_errors', serializer.errors)

    def test_reject_review_for_confirmed_booking(self):
        """Ensure a confirmed booking cannot be reviewed."""
        self.booking.status = BookingStatus.CONFIRMED
        self.booking.save()

        serializer = self.get_serializer()

        self.assertFalse(serializer.is_valid())
        self.assertIn('non_field_errors', serializer.errors)

    def test_reject_review_before_booking_end_date(self):
        """Ensure a booking with a future end date cannot be reviewed."""
        self.booking.end_date = timezone.localdate() + timedelta(days=2)
        self.booking.save()

        serializer = self.get_serializer()

        self.assertFalse(serializer.is_valid())
        self.assertIn('non_field_errors', serializer.errors)

    def test_reject_second_review_for_same_booking(self):
        """Ensure only one review can exist for a booking."""
        Review.objects.create(
            booking=self.booking,
            rating=4,
            comment='Already reviewed.',
        )

        serializer = self.get_serializer()

        self.assertFalse(serializer.is_valid())
        self.assertIn('non_field_errors', serializer.errors)

    def test_reject_rating_below_minimum(self):
        """Ensure ratings below one are rejected."""
        serializer = self.get_serializer({
            'rating': 0,
            'comment': 'Invalid rating.',
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn('rating', serializer.errors)

    def test_reject_rating_above_maximum(self):
        """Ensure ratings above five are rejected."""
        serializer = self.get_serializer({
            'rating': 6,
            'comment': 'Invalid rating.',
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn('rating', serializer.errors)

    def test_accept_review_without_comment(self):
        """Ensure a review can be created without a comment."""
        serializer = self.get_serializer({
            'rating': 4,
            'comment': '',
        })

        self.assertTrue(serializer.is_valid(), serializer.errors)
        review = serializer.save()

        self.assertEqual(review.comment, '')


class ReviewListSerializerTests(TestCase):
    """Tests for review list serializer representation."""

    def setUp(self):
        """Create a review with its booking and related users."""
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

        booking = Booking.objects.create(
            listing=listing,
            renter=self.renter,
            start_date=timezone.localdate() - timedelta(days=10),
            end_date=timezone.localdate() - timedelta(days=5),
            price_per_night=Decimal('120.00'),
            guests_count=1,
            status=BookingStatus.COMPLETED,
        )

        self.review = Review.objects.create(
            booking=booking,
            rating=5,
            comment='Excellent apartment.',
        )

    def test_serializer_returns_expected_fields(self):
        """Ensure the serializer returns all expected review fields."""
        data = ReviewListSerializer(self.review).data

        self.assertEqual(
            set(data.keys()),
            {'id', 'rating', 'comment', 'author', 'created_at'},
        )

    def test_serializer_returns_review_author(self):
        """Ensure the author is taken from the booking renter."""
        data = ReviewListSerializer(self.review).data

        self.assertEqual(data['author'], str(self.renter))

    def test_serializer_returns_review_content(self):
        """Ensure the serializer returns the rating and comment."""
        data = ReviewListSerializer(self.review).data

        self.assertEqual(data['rating'], 5)
        self.assertEqual(data['comment'], 'Excellent apartment.')
