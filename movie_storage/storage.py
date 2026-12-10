"""Store uploaded originals outside the public media tree."""

from django.core.files.storage import FileSystemStorage, storages


class PrivateVideoStorage(FileSystemStorage):
    """Provide filesystem access without making a public URL available."""

    def url(self, name):
        """Refuse public URLs for the private storage."""
        raise NotImplementedError("Private video files have no public URL.")


def get_private_video_storage():
    """Resolve the configured storage for the original video files."""
    return storages["private_videos"]
