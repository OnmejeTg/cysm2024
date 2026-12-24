from django.db.models import Count, F, Q
from django.http import Http404
from rest_framework import generics
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser

from .models import BlogCategory, BlogComment, BlogPost
from .serializers import (
    BlogCategorySerializer,
    BlogCommentSerializer,
    BlogPostDetailSerializer,
    BlogPostListSerializer,
)


def _get_post_by_identifier(queryset, identifier):
    if str(identifier).isdigit():
        post = queryset.filter(pk=int(identifier)).first()
        if post:
            return post
    post = queryset.filter(slug=identifier).first()
    if not post:
        raise Http404("Blog post not found.")
    return post


class BlogPostListCreateView(generics.ListCreateAPIView):
    serializer_class = BlogPostListSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        queryset = (
            BlogPost.objects.select_related("category", "author")
            .annotate(comments_count_ann=Count("comments"))
            .order_by("-is_featured", "-created_at")
        )

        include_drafts = str(
            self.request.query_params.get("include_drafts", "")
        ).lower() in ("true", "1", "yes")
        if not include_drafts:
            queryset = queryset.filter(is_published=True)

        category_param = (self.request.query_params.get("category") or "").strip()
        if category_param:
            if category_param.isdigit():
                queryset = queryset.filter(category_id=int(category_param))
            else:
                queryset = queryset.filter(category__slug=category_param)

        tag_param = (self.request.query_params.get("tag") or "").strip()
        if tag_param:
            queryset = queryset.filter(tags__icontains=tag_param)

        featured_param = str(
            self.request.query_params.get("featured", "")
        ).lower()
        if featured_param in ("true", "1", "yes"):
            queryset = queryset.filter(is_featured=True)

        search_param = (self.request.query_params.get("search") or "").strip()
        if search_param:
            queryset = queryset.filter(
                Q(title__icontains=search_param)
                | Q(excerpt__icontains=search_param)
                | Q(content__icontains=search_param)
                | Q(tags__icontains=search_param)
                | Q(author_name__icontains=search_param)
            )

        return queryset


class BlogPostDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = BlogPostDetailSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    lookup_url_kwarg = "identifier"

    def get_queryset(self):
        return (
            BlogPost.objects.select_related("category", "author")
            .prefetch_related("comments")
            .annotate(comments_count_ann=Count("comments"))
        )

    def get_object(self):
        identifier = self.kwargs.get(self.lookup_url_kwarg)
        return _get_post_by_identifier(self.get_queryset(), identifier)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        BlogPost.objects.filter(pk=instance.pk).update(
            views_count=F("views_count") + 1
        )
        instance.refresh_from_db(fields=["views_count"])
        serializer = self.get_serializer(instance)
        from rest_framework.response import Response

        return Response(serializer.data)


class BlogCommentListCreateView(generics.ListCreateAPIView):
    serializer_class = BlogCommentSerializer

    def _get_post(self):
        return _get_post_by_identifier(
            BlogPost.objects.all(), self.kwargs.get("identifier")
        )

    def get_queryset(self):
        post = self._get_post()
        return BlogComment.objects.filter(post=post).select_related("attendee")

    def perform_create(self, serializer):
        post = self._get_post()
        serializer.save(post=post)


class BlogCategoryListCreateView(generics.ListCreateAPIView):
    serializer_class = BlogCategorySerializer

    def get_queryset(self):
        from django.db.models import Q

        return BlogCategory.objects.annotate(
            published_posts_count=Count(
                "posts", filter=Q(posts__is_published=True)
            )
        ).order_by("name")
