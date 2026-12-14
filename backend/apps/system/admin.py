from django.contrib import admin

from .models import BackupRecord, SystemSetting

admin.site.register(SystemSetting)
admin.site.register(BackupRecord)
