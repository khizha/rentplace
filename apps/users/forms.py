"""
Custom forms used in the Django Admin for managing users.
"""

from django import forms
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from apps.users.models import User


class UserAdminCreationForm(UserCreationForm):
    """
    Form for creating users in Django Admin.

    Adds the email field to the initial user creation step.
    """

    class Meta(UserCreationForm.Meta):
        """Define the model and fields displayed in the creation form."""

        model = User
        fields = ('username', 'email')

    def clean_email(self):
        """
        Normalize the email and check it against all existing users.

        The all_objects manager includes soft-deleted users, so an email
        cannot be reused while it remains stored in the database.
        """
        email = self.cleaned_data['email'].strip().lower()

        if User.all_objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                'A user with this email already exists.'
            )

        return email

    def clean_username(self):
        """
        Check username uniqueness across active and soft-deleted users.

        Soft-deleted users remain in the database and retain their usernames,
        so their usernames cannot be reused.
        """
        username = self.cleaned_data['username'].strip()

        if User.all_objects.filter(username__iexact=username).exists():
            raise forms.ValidationError(
                'A user with this username already exists.'
            )

        return username


class UserAdminChangeForm(UserChangeForm):
    """Validate role assignments when editing users in Django Admin."""

    def clean_groups(self):
        groups = self.cleaned_data['groups']
        is_active = self.cleaned_data.get('is_active', self.instance.is_active)

        if is_active and not groups.filter(name='Tenant').exists():
            raise forms.ValidationError(
                'Active users must have the Tenant role.'
            )

        return groups