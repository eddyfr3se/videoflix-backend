"""Verify the admin upload and the authenticated video list."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image
from rest_framework.test import APITestCase

from ..models import Video
from ..storage import PrivateVideoStorage


def make_thumbnail():
    """Create a small valid PNG for the upload test."""
    image = BytesIO()
    Image.new("RGB", (4, 4), "blue").save(image, format="PNG")
    return SimpleUploadedFile("cover.png", image.getvalue(), "image/png")


class VideoCatalogTests(APITestCase):
    """Check the contract with genuine login cookies."""

    def setUp(self):
        """Create a viewer and set the endpoint URL."""
        self.viewer = get_user_model().objects.create_user(
            "viewer@example.com", "Catalog-Test-685!", is_active=True,
        )
        self.url = reverse("video-list")

    def login(self):
        """Get a valid cookie session through the public login route."""
        return self.client.post(reverse("login"), {
            "email": self.viewer.email, "password": "Catalog-Test-685!",
        })

    def test_api_requires_access_cookie(self):
        """Reject an anonymous request and bearer-only authentication."""
        self.assertEqual(self.client.get(self.url).status_code, 401)
        token = self.login().cookies["access_token"].value
        self.client.cookies.clear()
        headers = {"HTTP_AUTHORIZATION": f"Bearer {token}"}
        response = self.client.get(self.url, **headers)
        self.assertEqual(response.status_code, 401)

    def test_empty_list_and_read_only_methods(self):
        """Return a JSON array and reject writes through the catalog."""
        self.login()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])
        self.assertEqual(self.client.post(self.url).status_code, 405)

    def test_only_entries_with_thumbnails_are_listed_newest_first(self):
        """Exclude pending covers and keep the response fields exact."""
        first = self.create_video("First", "thumbnail/first.png")
        newest = self.create_video("Newest", "thumbnail/newest.png")
        self.create_video("Awaiting a cover", "")
        self.login()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        first_row, second_row = response.json()
        identifiers = [first_row["id"], second_row["id"]]
        self.assertEqual(identifiers, [newest.pk, first.pk])
        self.assert_catalog_row(first_row, newest)
        self.assertIn("no-store", response["Cache-Control"])

    def create_video(self, title, thumbnail):
        """Create a catalog record without needing fixture binaries."""
        video = Video.objects.create(
            title=title, description="A local sample", category="Drama",
            source_file="originals/local.mp4", thumbnail=thumbnail,
        )
        if thumbnail:
            Video.objects.filter(pk=video.pk).update(state=Video.State.READY)
        return video

    def assert_catalog_row(self, row, video):
        """Check exact fields, ISO date and absolute thumbnail location."""
        self.assertEqual(set(row), {
            "id", "created_at", "title", "description", "thumbnail_url",
            "category",
        })
        self.assertEqual(row["title"], video.title)
        self.assertEqual(row["description"], video.description)
        self.assertEqual(row["category"], video.category)
        self.assertTrue(row["created_at"].endswith("Z"))
        url = "http://testserver/media/thumbnail/newest.png"
        self.assertEqual(row["thumbnail_url"], url)


class VideoAdminTests(APITestCase):
    """Check staff upload boundaries and isolated storage destinations."""

    def setUp(self):
        """Use temporary directories for both upload destinations."""
        root = Path(self.enterContext(TemporaryDirectory()))
        self.public = root / "public"
        self.private = root / "private"
        self.enterContext(self.settings(MEDIA_ROOT=self.public))
        field = Video._meta.get_field("source_file")
        storage = PrivateVideoStorage(location=self.private)
        self.enterContext(patch.object(field, "storage", storage))
        self.url = reverse("admin:movie_storage_video_add")
        admin = get_user_model().objects.create_superuser("admin@example.com")
        self.client.force_login(admin)

    def payload(self, source, thumbnail):
        """Build a multipart admin form with the provided files."""
        return {
            "title": "Local sample", "description": "Catalog test",
            "category": "Drama", "source_file": source, "thumbnail": thumbnail,
        }

    def test_upload_and_edit_store_the_original_privately(self):
        """Write both files and load the edit page without a private URL."""
        source = SimpleUploadedFile("test.mp4", b"private sample")
        payload = self.payload(source, make_thumbnail())
        response = self.client.post(self.url, payload)
        self.assertEqual(response.status_code, 302)
        video = Video.objects.get()
        self.assertTrue((self.private / video.source_file.name).is_file())
        self.assertTrue((self.public / video.thumbnail.name).is_file())
        self.assertFalse((self.public / video.source_file.name).exists())
        with self.assertRaises(NotImplementedError):
            _ = video.source_file.url
        change = reverse("admin:movie_storage_video_change", args=[video.pk])
        self.assertEqual(self.client.get(change).status_code, 200)

    def test_bad_extensions_and_fake_images_are_rejected(self):
        """Reject bogus thumbnail content and unsupported video extensions."""
        source = SimpleUploadedFile("test.txt", b"invalid")
        thumbnail = SimpleUploadedFile("cover.png", b"invalid")
        response = self.client.post(self.url, self.payload(source, thumbnail))
        self.assertEqual(response.status_code, 200)
        errors = response.context["adminform"].form.errors
        self.assertEqual(set(errors), {"source_file", "thumbnail"})
        self.assertFalse(Video.objects.exists())

    def test_viewer_cannot_open_upload_form(self):
        """Require admin access for uploads."""
        viewer = get_user_model().objects.create_user(
            "viewer@example.com", is_active=True,
        )
        self.client.force_login(viewer)
        self.assertEqual(self.client.get(self.url).status_code, 302)
