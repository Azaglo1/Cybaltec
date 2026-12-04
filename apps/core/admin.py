from django.contrib import admin
from .models import BlogPost, Testimonial, Inquiry, FAQ, Trophy


@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    list_display = ["title", "is_published", "published_at", "created_at"]
    list_filter = ["is_published", "published_at"]
    prepopulated_fields = {"slug": ("title",)}
    search_fields = ["title", "content"]


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = ["name", "role", "company", "is_published", "created_at"]
    list_filter = ["is_published", "created_at"]
    search_fields = ["name", "company", "quote"]


@admin.register(Trophy)
class TrophyAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "year", "is_published", "order"]
    list_filter = ["is_published", "year", "category"]
    list_editable = ["is_published", "order"]
    search_fields = ["name", "description"]


@admin.register(Inquiry)
class InquiryAdmin(admin.ModelAdmin):
    list_display = ["product_slug", "name", "email", "company", "is_replied", "created_at"]
    list_filter = ["is_replied", "created_at"]
    search_fields = ["name", "email", "company", "message"]
    readonly_fields = ["created_at"]


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ["question", "category", "is_published", "order"]
    list_filter = ["is_published", "category"]
    list_editable = ["is_published", "order"]
    search_fields = ["question", "answer"]
