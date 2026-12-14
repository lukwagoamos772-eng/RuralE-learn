from django.contrib import admin

from .models import Chapter, Course, Enrollment, Lesson, LessonProgress, LessonResource, Module

admin.site.register([Course, Module, Chapter, Lesson, LessonResource, Enrollment, LessonProgress])
