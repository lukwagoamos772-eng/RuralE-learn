from django.contrib import admin

from .models import AIConversation, DailyQuizChallenge, Transcript

admin.site.register([AIConversation, DailyQuizChallenge, Transcript])
