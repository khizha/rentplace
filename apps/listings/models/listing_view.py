from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.base.models import TimeStampModel
from apps.listings.models.listing import Listing


class ListingView(TimeStampModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_('User'),
        on_delete=models.CASCADE,
        related_name='listing_views',
        null=True,  # allow to save anonymous views without linking them to the user
        blank=True,
    )
    listing = models.ForeignKey(
        Listing,
        verbose_name=_('Listing'),
        on_delete=models.CASCADE,
        related_name='views',
    )

    class Meta:
        db_table = 'listing_views'
        verbose_name = _('Listing view')
        verbose_name_plural = _('Listing views')
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user} viewed {self.listing}'