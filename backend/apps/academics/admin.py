from django.contrib import admin

from .models import SchoolClass, Subject, TimetableEntry

admin.site.register([Subject, SchoolClass, TimetableEntry])
