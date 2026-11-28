from django.db import models
from django.utils.translation import gettext_lazy as _


class City(models.Model):  # City - unique
    name = models.CharField(
        verbose_name=_('City'),
        max_length=100,
        unique=True,
    )

    def __str__(self):
        return self.name

    class Meta:
        db_table = 'cities'
        verbose_name = _('City')
        verbose_name_plural = _('Cities')


class District(models.Model):
    # A district is associated with a city. The name of a district may appear in different cities.
    city = models.ForeignKey(
        City,
        verbose_name=_('City'),
        on_delete=models.CASCADE,
        related_name='districts',
    )
    name = models.CharField(
        verbose_name=_('District'),
        max_length=100,
    )

    def __str__(self):
        return f'{self.name}, {self.city}'

    class Meta:
        db_table = 'districts'
        verbose_name = _('District')
        verbose_name_plural = _('Districts')
        constraints = [
            models.UniqueConstraint(
                fields=['city', 'name'],
                name='unique_district_per_city',
            ),
        ]


class Street(models.Model):
    # A street is associated with a district. A street may appear in different districts.
    district = models.ForeignKey(
        District,
        verbose_name=_('District'),
        on_delete=models.CASCADE,
        related_name='streets',
    )
    name = models.CharField(
        verbose_name=_('Street'),
        max_length=255,
    )

    def __str__(self):
        return f'{self.name}, {self.district}'

    class Meta:
        db_table = 'streets'
        verbose_name = _('Street')
        verbose_name_plural = _('Streets')
        constraints = [
            models.UniqueConstraint(
                fields=['district', 'name'],
                name='unique_street_per_district',
            ),
        ]