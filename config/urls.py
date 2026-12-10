
"""URL configuration for the RentPlace project."""

from config.views import home
from django.contrib import admin
from django.urls import include, path

# Swagger documentation
from drf_spectacular.views import (
     SpectacularAPIView,
     SpectacularSwaggerView,
 )



urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/users/', include('apps.users.urls')),
    path('api/listings/', include('apps.listings.urls')),
    path('api/bookings/', include('apps.bookings.urls')),
    path('api/reviews/', include('apps.reviews.urls')),

    # Swagger documentation
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path(
        'api/docs/',
        SpectacularSwaggerView.as_view(url_name='schema'),
        name='swagger-ui',
    ),

    path('', home, name='home'),

]
