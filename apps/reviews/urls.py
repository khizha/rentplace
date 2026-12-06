
from django.urls import path

from apps.reviews.views.views import ReviewCreateView


urlpatterns = [
    path(
        'bookings/<int:booking_id>/',
        ReviewCreateView.as_view(),
        name='review-create',
    ),
]
