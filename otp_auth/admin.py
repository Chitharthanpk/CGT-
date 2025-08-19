from django.contrib import admin
from .models import User, EmailOTP

@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("email", "name", "created_at", "is_staff", "is_superuser")

@admin.register(EmailOTP)
class EmailOTPAdmin(admin.ModelAdmin):
    list_display = ("email","code","used","expires_at","attempts","locked_until","sent_count","created_at")
    list_filter = ("used",)
    search_fields = ("email","code")
