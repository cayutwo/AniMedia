import os, sys, subprocess
from pathlib import Path

FPS = "60"
RES = "720"
CRF = "24"
PRESET = "veryfast"
OUTPUT_DIR = "output"

VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v"}

def convert(input_path: Path):
    out_folder = Path(OUTPUT_DIR)
    out_folder.mkdir(exist_ok=True)
    out_path = out_folder / f"{input_path.stem}.mp4"

    if out_path.exists():
        print(f"Skipping (already exists): {out_path.name}")
        return

    filters = []
    if RES:
        filters.append(f"scale=-2:{RES}")
    if FPS:
        filters.append(f"fps={FPS}")

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-stats", "-i", str(input_path)]
    if filters:
        cmd += ["-vf", ",".join(filters)]

    cmd += [
        "-c:v", "libx264",
        "-profile:v", "main",
        "-pix_fmt", "yuv420p",
        "-crf", CRF,
        "-preset", PRESET,
        "-c:a", "aac",
        "-b:a", "96k",
        "-movflags", "+faststart",
        str(out_path)
    ]

    old_mb = input_path.stat().st_size / (1024 * 1024)
    print(f"\nProcessing: {input_path.name} ({old_mb:.1f} MB)...")
    subprocess.run(cmd, check=True)
    new_mb = out_path.stat().st_size / (1024 * 1024)
    print(f"Done -> {out_path} ({new_mb:.1f} MB | saved {old_mb - new_mb:.1f} MB)")


def main():
    if len(sys.argv) > 1:
        files = [Path(arg) for arg in sys.argv[1:] if Path(arg).is_file()]
    else:
        files = sorted([f for f in Path(".").iterdir() if f.is_file() and f.suffix.lower() in VIDEO_EXTS])

    if not files:
        print("No video files found!")
        sys.exit(0)
    
    print(f"Found {len(files)} video(s) to convert.")
    for f in files:
        convert(f)
    print(f"\nAll finished! Check the '{OUTPUT_DIR}' folder.")

if __name__ == "__main__":
    main()