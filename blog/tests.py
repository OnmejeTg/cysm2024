from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from registeration.models import Attendee

from .models import BlogCategory, BlogComment, BlogPost


class BlogAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="CYS27-M1", password="pw")
        cls.attendee = Attendee.objects.create(
            attendee_user=cls.user,
            cys_code="CYS27-M1",
            surname="GBER",
            other_name="Atom",
            sex="M",
            state="benue",
            lga_of_residence="makurdi",
            town_of_residence="wurukum",
            church="Mission House",
        )
        cls.cat_revival = BlogCategory.objects.create(name="Revival")
        cls.cat_leadership = BlogCategory.objects.create(name="Leadership")

        cls.pub_post = BlogPost.objects.create(
            title="Zealous for Good Works",
            content=" ".join(["revival"] * 220),
            category=cls.cat_revival,
            tags="revival, titus, 2027",
            author_name="CYSM Editorial",
            is_published=True,
            is_featured=True,
        )
        cls.other_post = BlogPost.objects.create(
            title="Campus Discipleship Guide",
            content="Practical guide for young leaders on campus.",
            category=cls.cat_leadership,
            tags="campus, leadership",
            author_name="Jane Doe",
            is_published=True,
            is_featured=False,
        )
        cls.draft_post = BlogPost.objects.create(
            title="Upcoming Draft Post",
            content="Draft content not publicly listed.",
            category=cls.cat_revival,
            is_published=False,
        )

    def setUp(self):
        self.client = APIClient()

    def test_list_posts_filters_published_and_supports_drafts(self):
        res = self.client.get("/blog/posts")
        self.assertEqual(res.status_code, 200)
        titles = [p["title"] for p in res.data]
        self.assertIn(self.pub_post.title, titles)
        self.assertIn(self.other_post.title, titles)
        self.assertNotIn(self.draft_post.title, titles)

        # Featured post appears first and read_time_minutes is computed
        self.assertEqual(res.data[0]["slug"], self.pub_post.slug)
        self.assertGreaterEqual(res.data[0]["read_time_minutes"], 1)
        self.assertEqual(res.data[0]["tags_list"], ["revival", "titus", "2027"])
        self.assertEqual(res.data[0]["category_name"], "Revival")

        # include_drafts=true returns draft as well
        res_all = self.client.get("/blog/posts?include_drafts=true")
        self.assertEqual(res_all.status_code, 200)
        self.assertEqual(len(res_all.data), 3)

    def test_filter_by_category_tag_featured_and_search(self):
        res_cat = self.client.get(f"/blog/posts?category={self.cat_leadership.slug}")
        self.assertEqual(res_cat.status_code, 200)
        self.assertEqual([p["title"] for p in res_cat.data], ["Campus Discipleship Guide"])

        res_tag = self.client.get("/blog/posts?tag=titus")
        self.assertEqual([p["title"] for p in res_tag.data], ["Zealous for Good Works"])

        res_feat = self.client.get("/blog/posts?featured=true")
        self.assertEqual([p["title"] for p in res_feat.data], ["Zealous for Good Works"])

        res_search = self.client.get("/blog/posts?search=Campus")
        self.assertEqual([p["title"] for p in res_search.data], ["Campus Discipleship Guide"])

    def test_create_update_delete_post_with_category_name(self):
        res = self.client.post(
            "/blog/posts",
            {
                "title": "Prayer Watch Highlights",
                "content": "Evening prayer session recap with powerful testimonies.",
                "category_name": "Testimonies",
                "tags": "prayer, testimonies",
                "author_name": "Media Team",
                "is_published": True,
            },
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        created_id = res.data["id"]
        self.assertEqual(res.data["category_name"], "Testimonies")
        self.assertTrue(BlogCategory.objects.filter(name="Testimonies").exists())

        # Retrieve by slug increments views_count
        slug = res.data["slug"]
        get_res = self.client.get(f"/blog/posts/{slug}")
        self.assertEqual(get_res.status_code, 200)
        self.assertEqual(get_res.data["views_count"], 1)

        # Retrieve by id increments again
        get_res_2 = self.client.get(f"/blog/posts/{created_id}")
        self.assertEqual(get_res_2.status_code, 200)
        self.assertEqual(get_res_2.data["views_count"], 2)

        # Patch update
        patch_res = self.client.patch(
            f"/blog/posts/{created_id}",
            {"title": "Prayer Watch Recap", "is_featured": True},
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.data["title"], "Prayer Watch Recap")
        self.assertTrue(patch_res.data["is_featured"])

        # Delete
        del_res = self.client.delete(f"/blog/posts/{created_id}")
        self.assertEqual(del_res.status_code, 204)
        self.assertFalse(BlogPost.objects.filter(pk=created_id).exists())

    def test_comments_guest_and_attendee_cys_code(self):
        guest_res = self.client.post(
            f"/blog/posts/{self.pub_post.slug}/comments",
            {"author_name": "Grace", "body": "So encouraged by this word!"},
            format="json",
        )
        self.assertEqual(guest_res.status_code, 201)
        self.assertEqual(guest_res.data["author_name"], "Grace")

        att_res = self.client.post(
            f"/blog/posts/{self.pub_post.id}/comments",
            {"cys_code": "CYS27-M1", "body": "Amen, ready for 2027!"},
            format="json",
        )
        self.assertEqual(att_res.status_code, 201)
        self.assertEqual(att_res.data["author_name"], "GBER Atom")
        self.assertEqual(att_res.data["attendee"], self.attendee.id)

        list_res = self.client.get(f"/blog/posts/{self.pub_post.slug}/comments")
        self.assertEqual(list_res.status_code, 200)
        self.assertEqual(len(list_res.data), 2)
        self.assertEqual(BlogComment.objects.filter(post=self.pub_post).count(), 2)

        # Empty body rejected
        bad_res = self.client.post(
            f"/blog/posts/{self.pub_post.slug}/comments",
            {"author_name": "Grace", "body": "   "},
            format="json",
        )
        self.assertEqual(bad_res.status_code, 400)

    def test_categories_list_with_published_counts(self):
        res = self.client.get("/blog/categories")
        self.assertEqual(res.status_code, 200)
        counts = {c["name"]: c["posts_count"] for c in res.data}
        # draft_post is excluded from published count
        self.assertEqual(counts["Revival"], 1)
        self.assertEqual(counts["Leadership"], 1)

    def test_media_file_served_when_debug_false(self):
        import tempfile
        from io import BytesIO
        from urllib.parse import urlparse

        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        from PIL import Image

        buf = BytesIO()
        Image.new("RGB", (10, 10), color=(106, 13, 110)).save(buf, format="PNG")
        img_bytes = buf.getvalue()
        uploaded = SimpleUploadedFile("cover.png", img_bytes, content_type="image/png")

        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(DEBUG=False, MEDIA_ROOT=tmp_media):
                create_res = self.client.post(
                    "/blog/posts",
                    {
                        "title": "Media Test Post",
                        "content": "Testing media serving in production mode.",
                        "cover_image": uploaded,
                        "is_published": "true",
                    },
                    format="multipart",
                )
                self.assertEqual(create_res.status_code, 201)
                cover_url = create_res.data["cover_image"]
                self.assertTrue(cover_url)
                media_path = urlparse(cover_url).path
                self.assertTrue(media_path.startswith("/media/blog_images/"))

                media_res = self.client.get(media_path)
                self.assertEqual(media_res.status_code, 200)
                body = b"".join(media_res.streaming_content)
                self.assertEqual(body, img_bytes)
