from rest_framework import serializers

from registeration.models import Attendee

from .models import BlogCategory, BlogComment, BlogPost


class BlogCategorySerializer(serializers.ModelSerializer):
    posts_count = serializers.SerializerMethodField()

    class Meta:
        model = BlogCategory
        fields = ["id", "name", "slug", "posts_count", "created_at"]
        read_only_fields = ["id", "slug", "posts_count", "created_at"]

    def get_posts_count(self, obj):
        annotated = getattr(obj, "published_posts_count", None)
        if annotated is not None:
            return annotated
        return obj.posts.filter(is_published=True).count()


class BlogCommentSerializer(serializers.ModelSerializer):
    cys_code = serializers.CharField(write_only=True, required=False, allow_blank=True)
    author_name = serializers.CharField(required=False, allow_blank=True, max_length=150)

    class Meta:
        model = BlogComment
        fields = ["id", "post", "attendee", "cys_code", "author_name", "body", "created_at"]
        read_only_fields = ["id", "post", "created_at"]

    def validate(self, attrs):
        body = (attrs.get("body") or "").strip()
        if not body:
            raise serializers.ValidationError({"body": "Comment body cannot be empty."})
        attrs["body"] = body

        cys_code = (attrs.pop("cys_code", "") or "").strip()
        attendee = attrs.get("attendee")
        if cys_code and not attendee:
            attendee = Attendee.objects.filter(cys_code__iexact=cys_code).first()
            if attendee:
                attrs["attendee"] = attendee

        author_name = (attrs.get("author_name") or "").strip()
        if not author_name and attendee:
            author_name = f"{attendee.surname} {attendee.other_name}".strip()
        if not author_name:
            raise serializers.ValidationError(
                {"author_name": "Please provide your name."}
            )
        attrs["author_name"] = author_name
        return attrs


class _BlogPostComputedMixin(serializers.ModelSerializer):
    category_name = serializers.CharField(
        write_only=True, required=False, allow_blank=True, allow_null=True
    )
    category_label = serializers.SerializerMethodField()
    category_slug = serializers.SerializerMethodField()
    tags_list = serializers.SerializerMethodField()
    comments_count = serializers.SerializerMethodField()
    read_time_minutes = serializers.SerializerMethodField()
    excerpt_display = serializers.SerializerMethodField()
    cover_image = serializers.FileField(required=False, allow_null=True)

    def get_category_label(self, obj):
        return obj.category.name if obj.category else None

    def get_category_slug(self, obj):
        return obj.category.slug if obj.category else None

    def get_tags_list(self, obj):
        if not obj.tags:
            return []
        return [tag.strip() for tag in obj.tags.split(",") if tag.strip()]

    def get_comments_count(self, obj):
        annotated = getattr(obj, "comments_count_ann", None)
        if annotated is not None:
            return annotated
        return obj.comments.count()

    def get_read_time_minutes(self, obj):
        words = len((obj.content or "").split())
        return max(1, round(words / 200))

    def get_excerpt_display(self, obj):
        if obj.excerpt and obj.excerpt.strip():
            return obj.excerpt.strip()
        text = " ".join((obj.content or "").split())
        if len(text) <= 180:
            return text
        return text[:177].rstrip() + "..."

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Expose category_name on read while also accepting it on write
        data["category_name"] = self.get_category_label(instance)
        data.pop("category_label", None)
        if not data.get("excerpt"):
            data["excerpt"] = self.get_excerpt_display(instance)
        data.pop("excerpt_display", None)
        return data

    def _resolve_category(self, validated_data):
        raw_cat_name = validated_data.pop("category_name", None)
        if raw_cat_name is not None:
            cat_name = raw_cat_name.strip()
            if cat_name and not validated_data.get("category"):
                category, _ = BlogCategory.objects.get_or_create(name=cat_name)
                validated_data["category"] = category
        return validated_data

    def create(self, validated_data):
        validated_data = self._resolve_category(validated_data)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        validated_data = self._resolve_category(validated_data)
        return super().update(instance, validated_data)


class BlogPostListSerializer(_BlogPostComputedMixin):
    class Meta:
        model = BlogPost
        fields = [
            "id",
            "title",
            "slug",
            "excerpt",
            "excerpt_display",
            "content",
            "cover_image",
            "category",
            "category_name",
            "category_label",
            "category_slug",
            "tags",
            "tags_list",
            "author_name",
            "author",
            "is_published",
            "is_featured",
            "views_count",
            "comments_count",
            "read_time_minutes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "slug", "views_count", "created_at", "updated_at"]


class BlogPostDetailSerializer(_BlogPostComputedMixin):
    comments = BlogCommentSerializer(many=True, read_only=True)

    class Meta:
        model = BlogPost
        fields = [
            "id",
            "title",
            "slug",
            "excerpt",
            "excerpt_display",
            "content",
            "cover_image",
            "category",
            "category_name",
            "category_label",
            "category_slug",
            "tags",
            "tags_list",
            "author_name",
            "author",
            "is_published",
            "is_featured",
            "views_count",
            "comments_count",
            "read_time_minutes",
            "comments",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "slug", "views_count", "created_at", "updated_at"]
