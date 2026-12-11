"""Read finished HLS files from their private storage."""

import re

from django.conf import settings
from django.http import Http404
from django.shortcuts import get_object_or_404

from .encoding import RESOLUTIONS
from .media_files import stream_directory
from .models import Video

SEGMENT_NAME = re.compile(r"segment_[0-9]{5,}\.ts")


def rendition_directory(movie_id, resolution):
    """Select the current published generation and a supported resolution."""
    if resolution not in RESOLUTIONS:
        raise Http404("Video stream not found.")
    video = get_object_or_404(
        Video, pk=movie_id, state=Video.State.READY,
        processing_revision__isnull=False,
    )
    return stream_directory(video.pk, video.processing_revision) / resolution


def open_stream_file(directory, name):
    """Open a file from the selected rendition in private storage."""
    root = settings.PRIVATE_MEDIA_ROOT.resolve()
    relative = directory.relative_to(settings.PRIVATE_MEDIA_ROOT)
    path = root / relative / name
    resolved = path.resolve()
    if resolved != path or not resolved.is_relative_to(root):
        raise Http404("Video stream not found.")
    try:
        return resolved.open("rb")
    except (FileNotFoundError, IsADirectoryError, NotADirectoryError) as error:
        raise Http404("Video stream not found.") from error


def segment_url(line):
    """Append the route's slash to a generated relative segment name."""
    if not line or line.startswith("#"):
        return line
    if not SEGMENT_NAME.fullmatch(line):
        raise Http404("Video stream not found.")
    return f"{line}/"


def read_playlist(directory):
    """Return a VOD playlist pointing to the protected segment route."""
    with open_stream_file(directory, "index.m3u8") as file:
        lines = file.read().decode("utf-8").splitlines()
    return "\n".join(segment_url(line) for line in lines) + "\n"


def open_segment(directory, segment):
    """Accept only filenames produced by the video encoder."""
    if not SEGMENT_NAME.fullmatch(segment):
        raise Http404("Video stream not found.")
    return open_stream_file(directory, segment)
