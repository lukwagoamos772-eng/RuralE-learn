from django.contrib import admin

from .models import Announcement, ForumCategory, ForumPost, ForumThread, Message, Notification, PostReport, SystemFeedback

admin.site.register([Announcement, Message, Notification, ForumCategory, ForumThread, ForumPost, PostReport, SystemFeedback])
