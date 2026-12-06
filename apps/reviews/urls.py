
from django.urls import path

from apps.reviews.views.views import (
    ReviewCreateView,
    ListingReviewListView,
)


urlpatterns = [
    path(
        'bookings/<int:booking_id>/',
        ReviewCreateView.as_view(),
        name='review-create',
    ),
    path(
        'listings/<int:listing_id>/',
        ListingReviewListView.as_view(),
        name='listing-review-list',
    ),
]
