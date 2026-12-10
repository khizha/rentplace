from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError

from apps.users.serializers.login import LoginSerializer
from apps.users.serializers.profile import UserProfileSerializer
from apps.users.serializers.registration import UserRegistrationSerializer

from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers

class RegisterView(APIView):
    """Handle new user registration."""

    permission_classes = [AllowAny]

    @extend_schema(
        request=UserRegistrationSerializer,
        responses={201: UserProfileSerializer},
    )
    def post(self, request):
        """Validate registration data and create a new user."""
        serializer = UserRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        return Response(
            UserProfileSerializer(user).data,
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    """Authenticate users and issue JWT tokens."""

    permission_classes = [AllowAny]

    @extend_schema(
        request=LoginSerializer,
        responses={
            200: inline_serializer(
                name='LoginResponse',
                fields={
                    'refresh': serializers.CharField(),
                    'access': serializers.CharField(),
                },
            )
        },
    )
    def post(self, request):
        """Validate user credentials and return access and refresh tokens."""
        serializer = LoginSerializer(
            data=request.data,
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)

        user = serializer.validated_data['user']
        refresh = RefreshToken.for_user(user)

        return Response({
            'refresh': str(refresh),
            'access': str(refresh.access_token),
        })


class UserProfileView(APIView):
    """Provide access to the authenticated user's profile."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses={200: UserProfileSerializer},
    )
    def get(self, request):
        """Return the profile data of the currently authenticated user."""
        serializer = UserProfileSerializer(request.user)
        return Response(serializer.data)



class LogoutView(APIView):
    """Handle user logout by revoking a refresh token."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=inline_serializer(
            name='LogoutRequest',
            fields={
                'refresh': serializers.CharField(),
            },
        ),
        responses={
            205: None,
            400: inline_serializer(
                name='LogoutError',
                fields={
                    'detail': serializers.CharField(),
                },
            ),
        },
    )
    def post(self, request):
        """Blacklist the refresh token belonging to the authenticated user."""

        refresh_token = request.data.get('refresh')

        if not refresh_token:
            return Response(
                {'detail': 'Refresh token is required.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            token = RefreshToken(refresh_token)

            if str(token['user_id']) != str(request.user.pk):
                return Response(
                    {'detail': 'Token does not belong to the authenticated user.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            token.blacklist()

        except TokenError:
            return Response(
                {'detail': 'Invalid or expired refresh token.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(status=status.HTTP_205_RESET_CONTENT)
