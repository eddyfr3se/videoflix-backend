"""Generate the thumbnail and private HLS renditions with FFmpeg."""

import subprocess

RESOLUTIONS = {"480p": (854, 480), "720p": (1280, 720), "1080p": (1920, 1080)}
INPUT_FORMATS = "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm"
SEGMENT_SECONDS = 4


def run_ffmpeg(source, *arguments):
    """Run FFmpeg on a bounded local input without invoking a shell."""
    command = [
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
        "-protocol_whitelist", "file", "-format_whitelist", INPUT_FORMATS,
        "-filter_threads", "1", "-threads", "2", "-i", str(source),
        *map(str, arguments),
    ]
    subprocess.run(command, check=True, capture_output=True, timeout=200)


def encode_thumbnail(source, output):
    """Extract a representative frame as a JPEG cover."""
    run_ffmpeg(
        source, "-map", "0:V:0", "-vf", "thumbnail=24,scale=640:-2",
        "-frames:v", "1", "-q:v", "3", "-update", "1", output,
    )


def fit_to_frame(width, height):
    """Fit the video in the target frame without stretching it."""
    return (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease:"
        f"force_divisible_by=2,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
        "setsar=1"
    )


def encode_rendition(source, output, size):
    """Write one finished video-on-demand playlist with relative segments."""
    output.mkdir()
    run_ffmpeg(
        source, "-map", "0:V:0", "-map", "0:a:0?", "-map_metadata", "-1",
        "-vf", fit_to_frame(*size), "-c:v", "libx264", "-preset", "veryfast",
        "-threads", "2", "-pix_fmt", "yuv420p", "-sc_threshold", "0",
        "-flags", "+cgop", "-force_key_frames",
        f"expr:gte(t,n_forced*{SEGMENT_SECONDS})", "-c:a", "aac",
        "-f", "hls", "-hls_time", SEGMENT_SECONDS, "-hls_playlist_type",
        "vod", "-hls_segment_filename", output / "segment_%05d.ts",
        output / "index.m3u8",
    )


def check_rendition(output):
    """Reject playlists without a complete set of segments."""
    playlist = (output / "index.m3u8").read_text().splitlines()
    segments = [line for line in playlist if line.endswith(".ts")]
    if not segments or "#EXT-X-ENDLIST" not in playlist:
        raise ValueError(f"Incomplete playlist in {output.name}")
    if any(not (output / name).stat().st_size for name in segments):
        raise ValueError(f"Empty segment in {output.name}")


def encode_video(source, work):
    """Write all products into the job's isolated staging directory."""
    encode_thumbnail(source, work / "cover.jpg")
    streams = work / "streams"
    streams.mkdir()
    for name, size in RESOLUTIONS.items():
        output = streams / name
        encode_rendition(source, output, size)
        check_rendition(output)
