
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.bookings.choices.booking_status import BookingStatus
from apps.bookings.models import Booking
from apps.listings.choices.estate_type import EstateType
from apps.listings.models import City, District, Land, Listing, Street
from apps.reviews.models import Review


User = get_user_model()


class ReviewCreateAPITests(TestCase):
    """Tests for review creation API."""

    def setUp(self):
        self.client = APIClient()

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

        self.url = reverse(
            'review-create',
            kwargs={'booking_id': self.booking.pk},
        )

        self.valid_data = {
            'rating': 5,
            'comment': 'Excellent apartment.',
        }

    def test_unauthenticated_user_cannot_create_review(self):
        """Ensure unauthenticated users cannot create reviews."""
        response = self.client.post(
            self.url,
            self.valid_data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(Review.objects.count(), 0)

    def test_renter_can_create_review_for_completed_booking(self):
        """Ensure a renter can review their completed booking."""
        self.client.force_authenticate(user=self.renter)

        response = self.client.post(
            self.url,
            self.valid_data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(Review.objects.count(), 1)
        self.assertEqual(response.data['rating'], 5)
        self.assertEqual(
            response.data['comment'],
            'Excellent apartment.',
        )
        self.assertEqual(
            response.data['author'],
            str(self.renter),
        )

    def test_another_user_cannot_create_review(self):
        """Ensure users cannot review bookings they do not own."""
        self.client.force_authenticate(user=self.other_user)

        response = self.client.post(
            self.url,
            self.valid_data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(Review.objects.count(), 0)

    def test_cannot_create_review_for_uncompleted_booking(self):
        """Ensure reviews cannot be created for uncompleted bookings."""
        self.booking.status = BookingStatus.CONFIRMED
        self.booking.save()

        self.client.force_authenticate(user=self.renter)

        response = self.client.post(
            self.url,
            self.valid_data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(Review.objects.count(), 0)

    def test_cannot_create_second_review_for_same_booking(self):
        """Ensure only one review can be created for each booking."""
        Review.objects.create(
            booking=self.booking,
            rating=4,
            comment='Already reviewed.',
        )

        self.client.force_authenticate(user=self.renter)

        response = self.client.post(
            self.url,
            self.valid_data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(Review.objects.count(), 1)

    def test_nonexistent_booking_returns_404(self):
        """Ensure a request for a nonexistent booking returns 404."""
        self.client.force_authenticate(user=self.renter)

        url = reverse(
            'review-create',
            kwargs={'booking_id': 999999},
        )

        response = self.client.post(
            url,
            self.valid_data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(Review.objects.count(), 0)


    def test_list_reviews_for_listing(self):
        """Ensure all reviews for a listing are returned."""
        today = timezone.localdate()

        second_booking = Booking.objects.create(
            listing=self.listing,
            renter=self.other_user,
            start_date=today - timedelta(days=20),
            end_date=today - timedelta(days=15),
            price_per_night=Decimal('120.00'),
            guests_count=1,
            status=BookingStatus.COMPLETED,
        )

        Review.objects.create(
            booking=self.booking,
            rating=5,
            comment='Excellent apartment.',
        )
        Review.objects.create(
            booking=second_booking,
            rating=4,
            comment='Very good apartment.',
        )

        url = reverse(
            'listing-review-list',
            kwargs={'listing_id': self.listing.pk},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(len(response.data['results']), 2)
        self.assertEqual(
            {item['rating'] for item in response.data['results']},
            {4, 5},
        )

    def test_list_reviews_returns_empty_list(self):
        """Ensure an empty list is returned when listing has no reviews."""
        url = reverse(
            'listing-review-list',
            kwargs={'listing_id': self.listing.pk},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(response.data['results'], [])

    def test_list_reviews_for_nonexistent_listing_returns_404(self):
        """Ensure a nonexistent listing returns 404."""
        url = reverse(
            'listing-review-list',
            kwargs={'listing_id': 999999},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

