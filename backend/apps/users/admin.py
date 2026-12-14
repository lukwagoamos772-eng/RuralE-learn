from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import ParentStudentLink, User


@admin.register(User)
class RuralUserAdmin(UserAdmin):
    list_display = ("username", "email", "role", "is_active", "date_joined")
    list_filter = ("role", "is_active")
    fieldsets = UserAdmin.fieldsets + (("RuralLearn", {"fields": ("role", "phone", "bio", "email_verified", "failed_logins", "locked_until", "preferences")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("RuralLearn", {"fields": ("email", "role")}),)


admin.site.register(ParentStudentLink)
