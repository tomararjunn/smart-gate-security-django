from django.contrib import admin
from .models import AuthorizedUser, AccessLog


@admin.register(AuthorizedUser)
class AuthorizedUserAdmin(admin.ModelAdmin):
    list_display = ['name', 'label', 'registered_at']
    search_fields = ['name']
    ordering = ['label']


@admin.register(AccessLog)
class AccessLogAdmin(admin.ModelAdmin):
    list_display = ['user_name', 'status', 'confidence', 'timestamp']
    list_filter = ['status']
    ordering = ['-timestamp']
    readonly_fields = ['timestamp']
