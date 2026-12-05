from rest_framework.routers import DefaultRouter

from apps.listings.views.views import ListingViewSet


# DefaultRouter automatically generates URL patterns
# for all actions provided by the ViewSet:
# list, create, retrieve, update, partial_update and destroy.
router = DefaultRouter()

# Register ListingViewSet with an empty prefix.
# The main prefix /api/listings/ will be added in config/urls.py.
# basename is used to generate URL names, e.g. listing-list and listing-detail.
router.register(r'', ListingViewSet, basename='listing')


# Export generated URL patterns for Django.
urlpatterns = router.urls