from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.models import Group

from apps.users.forms import (
    UserAdminChangeForm,
    UserAdminCreationForm,
)
from apps.users.models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    """Configure the Django Admin interface for the custom User model."""

    add_form = UserAdminCreationForm
    form = UserAdminChangeForm

    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'email', 'password1', 'password2'),
        }),
    )

    filter_horizontal = ('groups', 'user_permissions')

    def save_model(self, request, obj, form, change):
        """
        Save the user and assign the Tenant group to newly created users.

        Existing users retain their current group assignments.
        """
        super().save_model(request, obj, form, change)

        if not change:
            tenant_group = Group.objects.get(name='Tenant')
            obj.groups.add(tenant_group)