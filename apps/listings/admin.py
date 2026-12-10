from django.contrib import admin
from apps.listings.models import Listing, ListingView, SearchHistory

admin.site.register([Listing, ListingView, SearchHistory])