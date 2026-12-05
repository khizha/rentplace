
"""URL routes for user authentication and profile endpoints."""

from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from apps.users.views.views import (
    LoginView,
    LogoutView,
    RegisterView,
    UserProfileView,
)

urlpatterns = [
    path('register/', RegisterView.as_view(), name='register'),
    path('token/', LoginView.as_view(), name='token_obtain'),
    path(
        'token/refresh/',
        TokenRefreshView.as_view(),
        name='token_refresh',
    ),
    path('profile/', UserProfileView.as_view(), name='profile'),
    path('logout/', LogoutView.as_view(), name='logout'),
]
