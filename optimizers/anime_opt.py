import json
import re
import sys
import subprocess
from pathlib import Path

RES = "720"
CRF = "26"
PRESET = "veryfast"

VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v"}
IMAGE_SUB_CODECS = {"hdmv_pgs_subtitle", "dvd_subtitle", "dvb_subtitle"}


def parse_season(raw_season: str) -> tuple[str, str]:
    cleaned = raw_season.strip()
    if not cleaned:
        return "Season 01", "S01"

    match = re.fullmatch(r"(?:s(?:eason)?\s*)?(\d+)", cleaned, re.IGNORECASE)
    if match:
        num = match.group(1).zfill(2)
        return f"Season {num}", f"S{num}"

    return cleaned, f"{cleaned} "


def extract_episode(filename: str, fallback_num: int) -> str:
    cleaned = re.sub(r"\[.*?\]|\(.*?\)", " ", filename)

    patterns = [
        r"(?:s\d+\s*)?e(?:p(?:isode)?)?\s*(\d{1,3})",
        r"-\s*(\d{1,3})\b",
        r"\b(\d{1,3})\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, cleaned, re.IGNORECASE)
        if match:
            return match.group(1).zfill(2)

    return str(fallback_num).zfill(2)


def inspect_tracks(sample_file: Path):
    """Uses ffprobe to list audio and subtitle tracks and returns subtitle codec names."""
    cmd = [
        "ffprobe", "-v", "quiet",
        "-print_format", "json",
        "-show_streams",
        str(sample_file),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    streams = json.loads(result.stdout).get("streams", [])

    audio_tracks = [s for s in streams if s.get("codec_type") == "audio"]
    sub_tracks = [s for s in streams if s.get("codec_type") == "subtitle"]

    print(f"\n--- Track Rundown ({sample_file.name}) ---")

    print("Audio Tracks:")
    if not audio_tracks:
        print("  (None found)")
    for idx, track in enumerate(audio_tracks):
        tags = track.get("tags", {})
        lang = tags.get("language", "und")
        track_title = tags.get("title", "No title")
        codec = track.get("codec_name", "unknown")
        print(f"  [{idx}] {lang.upper()} - {track_title} ({codec})")

    print("\nSubtitle Tracks:")
    if not sub_tracks:
        print("  (None found)")
    sub_codecs = []
    for idx, track in enumerate(sub_tracks):
        tags = track.get("tags", {})
        lang = tags.get("language", "und")
        track_title = tags.get("title", "No title")
        codec = track.get("codec_name", "unknown")
        sub_codecs.append(codec)
        sub_type = "Image/BD" if codec in IMAGE_SUB_CODECS else "Text"
        print(f"  [{idx}] {lang.upper()} - {track_title} ({codec} | {sub_type})")

    print("------------------------------------------")
    return len(audio_tracks), sub_codecs


def escape_filter_path(path: Path) -> str:
    s = str(path).replace("\\", "/")
    return s.replace(":", "\\:").replace("'", "\\'")


def convert(
    input_path: Path,
    title: str,
    season_folder: str,
    season_prefix: str,
    index: int,
    audio_idx: int | None,
    sub_idx: int | None,
    sub_codec: str | None,
):
    out_folder = Path(title) / season_folder
    out_folder.mkdir(parents=True, exist_ok=True)

    ep_num = extract_episode(input_path.stem, index)
    out_path = out_folder / f"{season_prefix}E{ep_num} - {title}.mp4"

    if out_path.exists():
        print(f"Skipping (already exists): {out_path}")
        return

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-stats",
        "-i", str(input_path),
    ]

    is_image_sub = sub_idx is not None and sub_codec in IMAGE_SUB_CODECS

    if is_image_sub:
        # Image-based Blu-ray PGS subtitles must be overlaid via -filter_complex
        if RES:
            filter_graph = (
                f"[0:v:0]scale=-2:{RES}:flags=bilinear[vid];"
                f"[0:s:{sub_idx}][vid]scale2ref[sub][vid2];"
                f"[vid2][sub]overlay=eof_action=pass[v]"
            )
        else:
            filter_graph = f"[0:v:0][0:s:{sub_idx}]overlay=eof_action=pass[v]"

        cmd += ["-filter_complex", filter_graph, "-map", "[v]"]
    else:
        # Standard text-based subtitles (.ass, .srt)
        filters = []
        if RES:
            filters.append(f"scale=-2:{RES}:flags=bilinear")
        if sub_idx is not None:
            escaped_path = escape_filter_path(input_path)
            filters.append(f"subtitles='{escaped_path}':si={sub_idx}")

        if filters:
            cmd += ["-vf", ",".join(filters)]
        cmd += ["-map", "0:v:0"]

    cmd += [
        "-c:v", "libx264",
        "-profile:v", "main",
        "-tune", "animation",
        "-pix_fmt", "yuv420p",
        "-crf", CRF,
        "-preset", PRESET,
    ]

    if audio_idx is not None:
        cmd += [
            "-map", f"0:a:{audio_idx}",
            "-c:a", "aac",
            "-b:a", "96k",
        ]

    cmd += [
        "-movflags", "+faststart",
        str(out_path),
    ]

    old_mb = input_path.stat().st_size / (1024 * 1024)
    print(f"\nProcessing: {input_path.name} ({old_mb:.1f} MB) -> {out_path}")
    subprocess.run(cmd, check=True)
    new_mb = out_path.stat().st_size / (1024 * 1024)
    print(f"Done -> {out_path} ({new_mb:.1f} MB | saved {old_mb - new_mb:.1f} MB)")


def main():
    files = sorted([
        f for f in Path(".").iterdir()
        if f.is_file() and f.suffix.lower() in VIDEO_EXTS
    ])

    if not files:
        print("No video files found!")
        sys.exit(0)

    print(f"Found {len(files)} video(s) to convert.")
    title = input("Enter the anime name: ").strip()
    season_folder, season_prefix = parse_season(
        input("Enter the season (e.g., 1, 2, OVA): ")
    )

    num_audio, sub_codecs = inspect_tracks(files[0])
    num_subs = len(sub_codecs)

    audio_choice = None
    if num_audio > 0:
        raw_audio = input(f"Which audio track to keep? (0-{num_audio - 1}): ").strip()
        audio_choice = int(raw_audio) if raw_audio.isdigit() else 0

    sub_choice = None
    chosen_sub_codec = None
    if num_subs > 0:
        raw_sub = input(f"Which subtitle track to burn in? (0-{num_subs - 1}, or 'none'): ").strip().lower()
        if raw_sub != "none":
            sub_choice = int(raw_sub) if raw_sub.isdigit() else 0
            chosen_sub_codec = sub_codecs[sub_choice]

    for idx, f in enumerate(files, start=1):
        convert(f, title, season_folder, season_prefix, idx, audio_choice, sub_choice, chosen_sub_codec)
    print(f"\nAll finished! Check the '{title}/{season_folder}' folder.")


if __name__ == "__main__":
    main()