from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from bookings.models import Booking

from .models import User


class UserBookingInline(admin.TabularInline):
    model = Booking
    fields = ("room", "booking_date", "status")
    autocomplete_fields = ("room",)
    extra = 0
    can_delete = False

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("room", "user")


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = (
        "id",
        "username",
        "name",
        "email",
        "role",
        "access_level",
        "briefing_passed",
        "is_staff",
        "is_active",
    )
    list_display_links = ("id", "name")
    search_fields = ("username", "name", "email")
    list_filter = (
        "role",
        "access_level",
        "briefing_passed",
        "is_staff",
        "is_active",
    )
    ordering = ("name",)
    list_per_page = 20
    inlines = (UserBookingInline,)
    fieldsets = UserAdmin.fieldsets + (
        (
            "Дополнительная информация",
            {
                "fields": (
                    "name",
                    "role",
                    "access_level",
                    "briefing_passed",
                ),
            },
        ),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "Дополнительная информация",
            {
                "fields": (
                    "name",
                    "email",
                    "role",
                    "access_level",
                    "briefing_passed",
                ),
            },
        ),
    )
