from django.urls import path

from .views import (
    BlogCategoryListCreateView,
    BlogCommentListCreateView,
    BlogPostDetailView,
    BlogPostListCreateView,
)

urlpatterns = [
    path("posts", BlogPostListCreateView.as_view(), name="blog-post-list"),
    path(
        "posts/<str:identifier>",
        BlogPostDetailView.as_view(),
        name="blog-post-detail",
    ),
    path(
        "posts/<str:identifier>/comments",
        BlogCommentListCreateView.as_view(),
        name="blog-comment-list",
    ),
    path("categories", BlogCategoryListCreateView.as_view(), name="blog-category-list"),
]
