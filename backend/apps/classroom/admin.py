from django.contrib import admin

from .models import Classroom, ClassroomParticipant

admin.site.register([Classroom, ClassroomParticipant])
