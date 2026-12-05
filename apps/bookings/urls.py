
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.bookings.views.views import BookingViewSet


router = DefaultRouter()
router.register(r'', BookingViewSet, basename='booking')

urlpatterns = [
    path('', include(router.urls)),
]
