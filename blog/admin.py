from django.contrib import admin

from .models import BlogCategory, BlogComment, BlogPost


@admin.register(BlogCategory)
class BlogCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "created_at")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "category",
        "author_name",
        "is_published",
        "is_featured",
        "views_count",
        "created_at",
    )
    list_filter = ("is_published", "is_featured", "category", "created_at")
    search_fields = ("title", "excerpt", "content", "tags", "author_name")
    prepopulated_fields = {"slug": ("title",)}
    list_select_related = ("category", "author")


@admin.register(BlogComment)
class BlogCommentAdmin(admin.ModelAdmin):
    list_display = ("author_name", "post", "created_at")
    list_filter = ("created_at",)
    search_fields = ("author_name", "body", "post__title")
    list_select_related = ("post", "attendee")
