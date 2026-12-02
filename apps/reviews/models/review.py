from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils.translation import gettext_lazy as _

from apps.base.models import SoftDeleteModel, TimeStampModel
from apps.bookings.models import Booking


class Review(TimeStampModel, SoftDeleteModel):
    booking = models.OneToOneField(
        Booking,
        verbose_name=_('Booking'),
        on_delete=models.PROTECT,
        related_name='review',
    )

    rating = models.PositiveSmallIntegerField(
        verbose_name=_('Rating'),
        validators=[
            MinValueValidator(1),
            MaxValueValidator(5),
        ],
    )

    comment = models.TextField(
        verbose_name=_('Comment'),
        blank=True,
    )

    class Meta:
        db_table = 'reviews'
        verbose_name = _('Review')
        verbose_name_plural = _('Reviews')
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(rating__gte=1, rating__lte=5),
                name='review_rating_between_1_and_5',
            ),
        ]

    def __str__(self):
        return f'Review for booking {self.booking_id}'