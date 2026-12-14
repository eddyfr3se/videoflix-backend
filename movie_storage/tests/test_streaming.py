"""Verify the documented HLS routes and their cookie access policy."""

from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urljoin

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase

from ..encoding import RESOLUTIONS
from ..media_files import stream_directory
from ..models import Video

SEGMENT = "segment_00000.ts"
PLAYLIST = f"#EXTM3U\n#EXTINF:4.000000,\n{SEGMENT}\n#EXT-X-ENDLIST\n"


class HLSAccessTests(APITestCase):
    """Read fixture streams from a private temporary directory."""

    def setUp(self):
        """Create a catalog entry with one generation and a local viewer."""
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(self.settings(PRIVATE_MEDIA_ROOT=root))
        self.video = Video.objects.create(
            title="HLS sample", description="Local test", category="Drama",
            source_file="originals/local.mp4",
        )
        self.set_state(Video.State.READY)
        revision = self.video.processing_revision
        self.directory = stream_directory(self.video.pk, revision)
        for resolution in RESOLUTIONS:
            self.write_rendition(resolution)
        self.create_viewer()

    def create_viewer(self):
        """Create an active account for genuine cookie authentication."""
        get_user_model().objects.create_user(
            "viewer@example.com", "Cinema-Local-View-925!", is_active=True,
        )

    def write_rendition(self, resolution):
        """Write one manifest and its corresponding fixture bytes."""
        folder = self.directory / resolution
        folder.mkdir(parents=True)
        (folder / "index.m3u8").write_text(PLAYLIST)
        (folder / SEGMENT).write_bytes(b"test transport stream")

    def set_state(self, state):
        """Set the state as a real processing worker would."""
        Video.objects.filter(pk=self.video.pk).update(state=state)

    def login(self):
        """Acquire the genuine access cookie for the fixture viewer."""
        response = self.client.post(reverse("login"), {
            "email": "viewer@example.com",
            "password": "Cinema-Local-View-925!",
        })
        self.assertEqual(response.status_code, 200)
        return response

    def playlist_url(self, resolution="480p", movie_id=None):
        """Build the documented manifest URL."""
        return reverse("video-playlist", args=[
            self.video.pk if movie_id is None else movie_id, resolution,
        ])

    def segment_url(self, resolution="480p", name=SEGMENT):
        """Build the documented segment URL."""
        args = [self.video.pk, resolution, name]
        return reverse("video-segment", args=args)

    def test_both_files_require_a_cookie(self):
        """Reject anonymous and bearer-only requests for either file."""
        for url in (self.playlist_url(), self.segment_url()):
            self.assertEqual(self.client.get(url).status_code, 401)
        token = self.login().cookies["access_token"].value
        self.client.cookies.clear()
        for url in (self.playlist_url(), self.segment_url()):
            result = self.client.get(url, HTTP_AUTHORIZATION=f"Bearer {token}")
            self.assertEqual(result.status_code, 401)

    def test_manifest_points_to_protected_segments_for_all_resolutions(self):
        """Return valid media types and relative URLs for each rendition."""
        self.login()
        for resolution in RESOLUTIONS:
            url = self.playlist_url(resolution)
            result = self.client.get(url)
            self.assertEqual(result.status_code, 200)
            mime_type = "application/vnd.apple.mpegurl"
            self.assertEqual(result["Content-Type"], mime_type)
            self.assertIn("no-store", result["Cache-Control"])
            line = result.content.decode().splitlines()[2]
            self.assertEqual(urljoin(url, line), self.segment_url(resolution))
            self.assert_segment_response(urljoin(url, line))

    def assert_segment_response(self, url):
        """Verify binary streaming, CORS and private cache behavior."""
        origin = "http://127.0.0.1:5500"
        result = self.client.get(url, HTTP_ORIGIN=origin)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result["Content-Type"], "video/MP2T")
        self.assertEqual(result["Access-Control-Allow-Origin"], origin)
        self.assertEqual(result["Access-Control-Allow-Credentials"], "true")
        self.assertIn("no-store", result["Cache-Control"])
        content = b"".join(result.streaming_content)
        self.assertEqual(content, b"test transport stream")

    def test_missing_and_unpublished_media_returns_404(self):
        """Hide pending or missing resources even with a valid cookie."""
        self.login()
        missing = self.playlist_url(movie_id=0)
        self.assertEqual(self.client.get(missing).status_code, 404)
        self.set_state(Video.State.PENDING)
        for url in (self.playlist_url(), self.segment_url()):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.set_state(Video.State.READY)
        for file in ("index.m3u8", SEGMENT):
            (self.directory / "480p" / file).unlink()
        for url in (self.playlist_url(), self.segment_url()):
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_only_supported_resolutions_and_segment_names(self):
        """Reject names outside the encoder's file and resolution contract."""
        self.login()
        urls = [
            self.playlist_url("360p"), self.segment_url("360p"),
            self.segment_url(name="index.m3u8"),
            self.segment_url(name="other.ts"),
        ]
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_streams_are_denied_after_logout(self):
        """Revoke both endpoints when the viewer logs out."""
        self.login()
        result = self.client.post(reverse("logout"))
        self.assertEqual(result.status_code, 200)
        for url in (self.playlist_url(), self.segment_url()):
            self.assertEqual(self.client.get(url).status_code, 401)
