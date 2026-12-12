from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Category, Favorite, LessonRequest, Offer, Review, User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("SkillSwap", {"fields": ("avatar", "bio", "is_banned")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("SkillSwap", {"fields": ("avatar", "bio", "is_banned")}),)
    list_display = ("username", "email", "is_staff", "is_banned", "is_active")
    list_filter = ("is_staff", "is_banned", "is_active")


@admin.register(Offer)
class OfferAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "category", "status", "created_at")
    list_filter = ("status", "category", "level", "lesson_format")
    search_fields = ("title", "author__username")


admin.site.register(Category)
admin.site.register(LessonRequest)
admin.site.register(Review)
admin.site.register(Favorite)
