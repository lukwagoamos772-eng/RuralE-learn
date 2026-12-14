from django.contrib import admin

from .models import Assignment, Question, Quiz, QuizAnswer, QuizAttempt, Submission

admin.site.register([Assignment, Submission, Quiz, Question, QuizAttempt, QuizAnswer])
