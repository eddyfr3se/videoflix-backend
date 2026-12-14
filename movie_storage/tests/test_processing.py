"""Verify video scheduling, publication and file cleanup."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.test import TestCase

from ..media_files import stream_directory
from ..models import Video
from ..storage import PrivateVideoStorage
from ..tasks import process_video, publish_video
from ..workflow import enqueue_video, queue_existing_video


class VideoProcessingTests(TestCase):
    """Exercise video state transitions without an external queue."""

    def setUp(self):
        """Keep uploaded and generated fixtures in isolated storage."""
        root = Path(self.enterContext(TemporaryDirectory()))
        self.private = root / "private"
        self.public = root / "public"
        self.enterContext(self.settings(
            PRIVATE_MEDIA_ROOT=self.private, MEDIA_ROOT=self.public,
        ))
        self.override_source_storage()

    def override_source_storage(self):
        """Route source writes and deletion to the same test directory."""
        field = Video._meta.get_field("source_file")
        storage = PrivateVideoStorage(location=self.private)
        self.enterContext(patch.object(field, "storage", storage))
        self.enterContext(patch(
            "movie_storage.media_files.get_private_video_storage",
            return_value=storage,
        ))
        self.queue = self.enterContext(
            patch("movie_storage.workflow.enqueue_video"),
        )

    def create_video(self):
        """Save a small upload using the normal model signals."""
        return Video.objects.create(
            title="Demo", category="Drama", description="Local test video",
            source_file=SimpleUploadedFile("clip.mp4", b"sample"),
        )

    def encode_fixture(self, source, work):
        """Write finished fixture products for the publication test."""
        (work / "cover.jpg").write_bytes(b"cover")
        (work / "streams").mkdir()
        (work / "streams" / "sample.ts").write_bytes(b"segment")

    def finish_video(self, video):
        """Publish the current generation with a stub encoder."""
        with patch("movie_storage.tasks.encode_video", self.encode_fixture):
            process_video(video.pk, video.processing_revision)
        video.refresh_from_db()

    def test_submit_only_after_commit_and_skip_metadata_updates(self):
        """Schedule one job for a source and none for changing its title."""
        with self.captureOnCommitCallbacks(execute=True):
            video = self.create_video()
            self.queue.assert_not_called()
        self.queue.assert_called_once_with(video.pk, video.processing_revision)
        with self.captureOnCommitCallbacks(execute=True):
            video.title = "Renamed"
            video.save()
        self.assertEqual(self.queue.call_count, 1)

    def test_rolled_back_upload_never_reaches_queue(self):
        """Discard the job callback when the database rolls back."""
        with self.captureOnCommitCallbacks(execute=True):
            with transaction.atomic():
                self.create_video()
                transaction.set_rollback(True)
        self.queue.assert_not_called()
        self.assertFalse(Video.objects.exists())

    def test_duplicate_job_cannot_publish_twice(self):
        """Keep ready files when a duplicate generation is delivered."""
        video = self.create_video()
        self.finish_video(video)
        with patch("movie_storage.tasks.encode_video") as encode:
            process_video(video.pk, video.processing_revision)
        encode.assert_not_called()
        self.assertEqual(video.state, Video.State.READY)
        directory = stream_directory(video.pk, video.processing_revision)
        self.assertTrue((directory / "sample.ts").exists())
        self.assertTrue((self.public / video.thumbnail.name).exists())

    def test_failure_removes_staging_and_can_be_retried(self):
        """Avoid publishing partial files and allow a fresh job later."""
        video = self.create_video()
        old_revision = video.processing_revision
        with patch("movie_storage.tasks.encode_video", side_effect=ValueError):
            with self.assertRaises(ValueError):
                process_video(video.pk, old_revision)
        video.refresh_from_db()
        self.assertEqual(video.state, Video.State.FAILED)
        self.assertFalse(video.thumbnail)
        self.assertEqual(list((self.private / "work").iterdir()), [])
        self.assertTrue(queue_existing_video(video.pk))
        video.refresh_from_db()
        self.assertNotEqual(video.processing_revision, old_revision)

    def test_replacement_drops_detached_media(self):
        """Delete the old source, cover and renditions after replacement."""
        video = self.create_video()
        self.finish_video(video)
        original = Path(video.source_file.path)
        cover = self.public / video.thumbnail.name
        directory = stream_directory(video.pk, video.processing_revision)
        with self.captureOnCommitCallbacks(execute=True):
            video.source_file = SimpleUploadedFile("clip.mp4", b"replacement")
            video.save(update_fields=["source_file"])
        self.assertTrue(Path(video.source_file.path).exists())
        self.assert_media_absent(original, cover, directory)
        self.assertEqual(video.state, Video.State.PENDING)
        self.assertFalse(video.thumbnail)

    def assert_media_absent(self, *paths):
        """Check that the detached source and derivatives are gone."""
        self.assertFalse(any(path.exists() for path in paths))

    def test_obsolete_generation_cannot_publish_after_replacement(self):
        """Ignore an old worker result after a new upload."""
        video = self.create_video()
        revision = video.processing_revision
        video.source_file = SimpleUploadedFile("clip.mp4", b"replacement")
        video.save()
        publish_video(video.pk, revision, self.private / "unused")
        video.refresh_from_db()
        self.assertEqual(video.state, Video.State.PENDING)
        self.assertFalse(video.thumbnail)
        self.assertFalse(stream_directory(video.pk, revision).exists())

    def test_stale_metadata_save_keeps_new_source(self):
        """Preserve another request's replacement when an old form saves."""
        video = self.create_video()
        stale = Video.objects.get(pk=video.pk)
        video.source_file = SimpleUploadedFile("clip.mp4", b"replacement")
        video.save()
        stale.title = "Renamed"
        stale.save()
        stale.refresh_from_db()
        self.assertEqual(stale.title, "Renamed")
        self.assertEqual(stale.source_file.name, video.source_file.name)
        self.assertEqual(stale.processing_revision, video.processing_revision)

    def test_delete_discards_files_and_stale_jobs(self):
        """Drop all files and ignore a queued generation after deletion."""
        video = self.create_video()
        self.finish_video(video)
        video_id, revision = video.pk, video.processing_revision
        original = Path(video.source_file.path)
        with self.captureOnCommitCallbacks(execute=True):
            Video.objects.filter(pk=video_id).delete()
        self.assertFalse(stream_directory(video_id, revision).exists())
        self.assertFalse(original.exists())
        self.assertFalse((self.public / video.thumbnail.name).exists())
        with patch("movie_storage.tasks.encode_video") as encode:
            process_video(video_id, revision)
        encode.assert_not_called()

    def test_failure_to_queue_sets_failed_state(self):
        """Keep the saved upload available for retry when Redis is down."""
        video = self.create_video()
        with patch("movie_storage.workflow.django_rq.get_queue",
                   side_effect=ConnectionError):
            with self.assertLogs("movie_storage.workflow"):
                enqueue_video(video.pk, video.processing_revision)
        video.refresh_from_db()
        self.assertEqual(video.state, Video.State.FAILED)
