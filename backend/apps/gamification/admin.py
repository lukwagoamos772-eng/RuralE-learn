from django.contrib import admin

from .models import Badge, PointEvent, UserBadge

admin.site.register([Badge, UserBadge, PointEvent])
